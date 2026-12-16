"""Record the game framebuffer and stereo SPU output on the Linux development machine."""
import fcntl
import os
from pathlib import Path
import re
import subprocess as sp
import sys

from gears import blank_slot, payload_size, session_image, TILE_BYTES, MARCUS_BYTES, HANDOFF_TICK, STEPS_TICKS

base=Path.cwd()
clock=1 if '--cpu100' in sys.argv else 8
steps='--steps' in sys.argv
ticks=HANDOFF_TICK+STEPS_TICKS if steps else 600
name=('blocksteps32' if steps else 'block32')+f'-{clock*100}'
lock=os.open(base,os.O_RDONLY)
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
flags=dict(menu=False,marcus=True,obs=True,steps=True)
template=Path('dev32.exe').read_bytes()
stream=blank_slot(**flags,hall=True,stream=True) in template
flags['hall']=stream or blank_slot(**flags,hall=True) in template
scene_cd=not flags['hall'] and blank_slot(**flags,compact=True,packed=True,stream=True) in template
if scene_cd or (not flags['hall'] and blank_slot(**flags,compact=True,packed=True) in template):
    if not steps:
        raise ValueError('Compact poses require the campaign replay')
    flags.update(compact=True,packed=True)
    name=f'blocksteps32-compact-{clock*100}'
if steps and flags['hall']:
    raise ValueError('Build the full -Dev32 -Steps profile for the opening')
layers=sys.stdin.buffer.read(payload_size(**flags)+1)
disc=None
if scene_cd:
    import hall_stream
    import steps_stream
    name=f'blocksteps32-compact-stream-{clock*100}'
    image,sectors=steps_stream.build(template,layers)
    disc=hall_stream.mount(sectors)
elif stream:
    import hall_stream
    name=f'block32-stream-{clock*100}'
    image,sectors=hall_stream.build(template,layers)
    disc=hall_stream.mount(sectors)
else:
    image=session_image(template,layers,**flags)
room_offset=TILE_BYTES+(0 if flags['hall'] else MARCUS_BYTES)
# session_image already validated the packed rooms before the first upload.
if not flags.get('packed') and layers[room_offset+16]!=(6 if steps else 7):
    raise ValueError('Expected cell block tour')
# No EXE or source audio from the game is cached. Both streams are in memory.
pcm=os.memfd_create('engrenagens-pcm')
with open('emulator.log','wb') as log,sp.Popen(
    ['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr555le',
     '-video_size','320x240','-framerate','60','-i','pipe:0','-vf','scale=640:480:flags=neighbor',
     '-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-crf','12','test.mp4'],stdin=sp.PIPE) as encoder:
    fd=encoder.stdin.fileno()
    env=dict(os.environ,ENG_CLOCK=str(clock),ENG_TICKS=str(ticks),ENG_FRAME_FD=str(fd),ENG_PCM_FD=str(pcm))
    env.pop('ENG_DISC_FD',None)
    fds=(fd,pcm)
    if disc:
        env['ENG_DISC_FD']=str(disc.fileno())
        fds+=(disc.fileno(),)
    try:
        run=sp.run(['./oxide32'],input=image,stdout=log,stderr=log,pass_fds=fds,env=env,timeout=850)
    finally:
        if disc:disc.close()
    encoder.stdin.close()
    encoder.wait()
runtime=Path('emulator.log').read_text(errors='replace')
print(runtime[-900:],flush=True)
run.check_returncode()
if stream and ('ENG_STREAM ok=1 pages=31' not in runtime or 'ENG_CD dropped=0' not in runtime):
    raise RuntimeError('Incomplete CD transfer')
if scene_cd and ('ENG_SCENE_ERROR' in runtime or 'ENG_CD dropped=0' not in runtime or
                 tuple(map(int,re.findall(r'^ENG_SCENE_READY part=(\d+)',runtime,re.M)))!=steps_stream.gears.STEPS_CD_ORDER):
    raise RuntimeError('Incomplete scene transfer')
if encoder.returncode or 'ENG_BUS banks=16 dma_mib=8 cpu_only_mib=24 otc=ok' not in runtime:
    raise RuntimeError('No 32 MiB scanout')
frames=int(re.search(r'ENG_VIDEO frames=(\d+)',runtime)[1])
samples=os.lseek(pcm,0,os.SEEK_END)//4
if f'ENG_CLOCK multiplier={clock}' not in runtime:
    raise RuntimeError('Unverified CPU multiplier')
finished=(r'ENG_OBS end hud=1 ticks=840 hash=2216468728 dropped=0' if steps else
          r'ENG_TOUR end hud=1 peak=\d+ dropped=0')
if 'ENG_DEV32 ram_banks=16' not in runtime or not re.search(finished,runtime):
    raise RuntimeError('Missing bank probe or dropped geometry')
if abs(frames-ticks*2)>ticks*.10 or abs(samples/44100-frames/60)>ticks*.001:
    raise ValueError((frames,samples))
if steps and ('ENG_AUDIO drained' not in runtime or 'underruns=0' not in runtime or 'mode=8' not in runtime):
    raise ValueError((frames,samples))
os.lseek(pcm,0,os.SEEK_SET)
# Use one constant conversion for the emulated clock, including the last
# partial AAC packet. A variable tempo filter can move syllables in time.
common=['ffmpeg','-v','error','-y','-i','test.mp4','-f','s16le','-ar','44100','-ac','2',
        '-i','pipe:0','-af',f'asetrate={round(samples*60/frames)},aresample=44100,'
        f'apad=whole_len={frames*735},atrim=end_sample={frames*735}',
        '-c:a','aac','-b:a','160k','-movflags','+faststart']
sp.run(common+['-c:v','copy',name+'-raw.mp4'],stdin=pcm,check=True)
from review_profile import profile
hardware=profile('psoxide',clock*100,32)
stamp=hardware.filter()
print('ENG_BUILD', hardware.emulator, hardware.label, flush=True)
# The 100% CPU can finish a tick a few scanouts late. Keep the raw take
# intact and match the review copy and its audio to the 60 Hz OBS clock.
target=ticks*2
audio=['-c:a','copy']
if steps and (frames!=target or clock==1):
    stamp=(f'settb=AVTB,setpts=PTS*{target}/{frames},fps=60,trim=end_frame={target},'+stamp)
    # Adjust the source clock before resampling. Avoid an unbounded pad
    # after the tempo filter when it stalls on rates very close to 1.
    hz=round(44100*frames/target)
    length=target*735
    # In the stock profile the SPU trails the matching visible subtitle
    # by a median 17 ms. Remove one 60 Hz field only in the review mux.
    skip=735 if clock==1 else 0
    audio=['-af',f'asetrate={hz},aresample=44100,atrim=start_sample={skip},asetpts=PTS-STARTPTS,'
           f'apad=whole_len={length},atrim=end_sample={length}',
           '-c:a','aac','-b:a','160k']
sp.run(['ffmpeg','-nostdin','-filter_threads','2','-v','error','-y','-i',name+'-raw.mp4',
        '-vf',stamp,'-c:v','libx264','-preset','veryfast','-crf','13',*audio,
        '-movflags','+faststart','-threads','3',name+'.mp4'],check=True,timeout=150)
if steps:
    count=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
                           'stream=nb_frames','-of','csv=p=0',name+'.mp4'])
    if int(count)!=target:
        raise ValueError('Incorrect number of PS1 frames for the OBS cut')
print('ENG_CAPTURE frames',frames,'stereo samples',samples)
