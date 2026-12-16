"""Run only inside our private xvfb-run display."""
import ctypes as ct, time, os, subprocess as sp, sys, re
from gears import payload_size, session_image, OBS_TICKS, OBS_BYTES, INTRO_BYTES, HANDOFF_TICK, STEPS_TICKS, STEPS_AUDIO_BYTES, DOOR_TICKS
if "xvfb-run." not in os.environ.get("XAUTHORITY",""):
    raise RuntimeError("Use a private xvfb-run display for game capture")
dev8="--dev8" in sys.argv
menu="--menu" in sys.argv
marcus="--marcus" in sys.argv
walk="--walk" in sys.argv
sprint="--run" in sys.argv
aim="--aim" in sys.argv
play="--play" in sys.argv
match_inputs="--match" in sys.argv
obs="--obs" in sys.argv
room="--room" in sys.argv
dom="--dom" in sys.argv
s02="--s02" in sys.argv
cpu100="--cpu100" in sys.argv
fast="--fast" in sys.argv
wretch="--wretch" in sys.argv
intro="--intro" in sys.argv
steps="--steps" in sys.argv
door="--door" in sys.argv
internal=fast or steps
if fast and (play or not (intro or wretch or (walk and (obs or room))) or not dev8 or '--video' not in sys.argv):
    raise RuntimeError('Unlimited capture requires an autonomous replay or tour')
if cpu100 and not (obs and marcus and walk and dev8):
    raise RuntimeError('CPU comparison requires the OBS scene')
overclock=dev8 and not cpu100
clock=8 if overclock else 1

from review_profile import profile
hardware=profile('duckstation',clock*100,8 if dev8 else 2)
stamp=hardware.filter
print('ENG_BUILD', hardware.emulator, hardware.label, flush=True)

obs_names=('clean',) if '--clean-only' in sys.argv else ('replay',) if steps else ('replay','clean')
if play and not (walk and marcus and dev8 and '--video' in sys.argv):
    raise RuntimeError('Play requires the PS1 walking profile')
game="dev8" if dev8 else "bastiao"
from pathlib import Path
from tempfile import TemporaryDirectory
base=Path.cwd()
import fcntl
capture_lock=os.open(base,os.O_RDONLY)
fcntl.flock(capture_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
home=Path.home()
emu=home/'dev/helworks/emus'
import shutil
if not (base/'app').exists():
    shutil.copytree(emu/'duckstation/app',base/'app',symlinks=True)
cfg=base/'app/usr/bin'
(cfg/'portable.txt').touch()
for folder in ['config','data','cache']: (base/folder).mkdir(exist_ok=True)
cfg.mkdir(parents=True,exist_ok=True)
(cfg/'settings.ini').write_text(f"""[Main]
SettingsVersion = 3
SetupWizardIncomplete = false
ConfirmPowerOff = false
PauseOnFocusLoss = false
SaveStateOnExit = false
EnableDiscordPresence = false
EmulationSpeed = {0.0 if fast else 1.0}

[AutoUpdater]
CheckAtStartup = false

[BIOS]
SearchDirectory = {emu}/firmware/ps1
PathNTSCU = openbios.bin
PathNTSCJ = openbios.bin
PathPAL = openbios.bin
TTYLogging = true

[Console]
Enable8MBRAM = {str(dev8).lower()}

[CPU]
OverclockEnable = {str(overclock).lower()}
OverclockNumerator = {clock}
OverclockDenominator = 1

[GPU]
Renderer = Software

[Display]
ShowOSDMessages = false
ShowFPS = false
ShowSpeed = false
ShowResolution = false
AspectRatio = 4:3
CropMode = Overscan

[Audio]
Backend = {'SDL' if '--video' in sys.argv and not fast else 'Null'}

[Logging]
LogToConsole = true
LogLevel = Info

[ControllerPorts]
ControllerSettingsInitialized = true

[Pad1]
Type = AnalogController
ForceAnalogOnReset = false
Analog = Keyboard/G
LUp = Keyboard/W
LDown = Keyboard/S
LLeft = Keyboard/A
LRight = Keyboard/D
RLeft = Keyboard/Q
RRight = Keyboard/E
RUp = Keyboard/U
RDown = Keyboard/I
L3 = Keyboard/V
R3 = Keyboard/F
Start = Keyboard/Return
Up = Keyboard/Up
Down = Keyboard/Down
Left = Keyboard/Left
Right = Keyboard/Right
Select = Keyboard/Tab
Cross = Keyboard/X
Circle = Keyboard/C
Triangle = Keyboard/T
Square = Keyboard/Z
L1 = Keyboard/H
R1 = Keyboard/R
L2 = Keyboard/J
R2 = Keyboard/K
""")
if internal:
    with (cfg/'settings.ini').open('a') as bindings:
        bindings.write(f"""
[MediaCapture]
Backend = FFmpeg
VideoContainer = mp4
VideoCodec = libopenh264
VideoBitrate = 16000
VideoAutoSize = false
VideoWidth = 640
VideoHeight = 480
AudioCodec = aac
AudioBitrate = 192
[Folders]
Videos = {base}
[Hotkeys]
{'ToggleMediaCapture' if steps else 'ToggleVideoCapture'} = Keyboard/F8
""")
if play:
    # DuckStation supports multiple bindings for each half-axis.
    with (cfg/'settings.ini').open('a') as bindings:
        if internal:bindings.write("\n[Pad1]\n")
        bindings.write("""LLeft = SDL-0/-LeftX
LRight = SDL-0/+LeftX
LUp = SDL-0/-LeftY
LDown = SDL-0/+LeftY
RLeft = SDL-0/-RightX
RRight = SDL-0/+RightX
RUp = SDL-0/-RightY
RDown = SDL-0/+RightY
Cross = SDL-0/A
L1 = SDL-0/LeftShoulder
L2 = SDL-0/+LeftTrigger
R2 = SDL-0/+RightTrigger
Square = SDL-0/X
Circle = SDL-0/B
L3 = SDL-0/LeftStick
R3 = SDL-0/RightStick
Select = SDL-0/Back
Start = SDL-0/Start
""")
env=dict(os.environ,SDL_AUDIO_DRIVER='disk',SDL_DISKAUDIOFILE=str(base/'game.raw'),SDL_AUDIO_DISK_OUTPUT_FILE=str(base/'game.raw'),PULSE_SERVER='unix:'+str(base/'no-sound'),ALSA_CONFIG_PATH=str(base/'asound.conf'),XDG_DATA_HOME=str(base/'data'),XDG_CONFIG_HOME=str(base/'config'),XDG_CACHE_HOME=str(base/'cache'),QT_QPA_PLATFORM='xcb',LIBGL_ALWAYS_SOFTWARE='1')
(base/'asound.conf').write_text('pcm.!default { type null }')
if steps:
    # MediaCapture reads the emulated SPU before the host playback backend.
    # No desktop device or separate wall-clock recording participates.
    env['SDL_AUDIO_DRIVER']='dummy'
lvp=Path('/usr/share/vulkan/icd.d/lvp_icd.json')
if lvp.exists():
    env.update(VK_DRIVER_FILES=str(lvp),VK_ICD_FILENAMES=str(lvp))
x=ct.CDLL('libX11.so.6')
xt=ct.CDLL('libXtst.so.6')
x.XOpenDisplay.restype=ct.c_void_p
display=ct.c_void_p(x.XOpenDisplay(None))
def key(name,state):
    code=x.XKeysymToKeycode(display,x.XStringToKeysym(name.encode()))
    xt.XTestFakeKeyEvent(display,code,state,0)
    x.XFlush(display)
def snap(name):
    sp.run(['ffmpeg','-loglevel','error','-y','-f','x11grab','-draw_mouse','0','-window_id',str(window),'-video_size','640x480','-i',os.environ['DISPLAY'],'-vf',stamp(),'-frames:v','1',name+'.png'],check=True)

def internal_video(proc,hold):
    # Record the emulated display directly. Sampling X11 at 60 Hz here
    # would permanently lose frames as soon as emulation runs ahead.
    previous=set(base.glob('*.mp4'))
    hold(['F8'],.04)
    for _ in range(100):
        clips=set(base.glob('*.mp4'))-previous
        if clips or proc.poll() is not None:break
        if 'Failed to create media capture' in Path('emulator.log').read_text(errors='replace'):
            raise RuntimeError('DuckStation could not start the video encoder, see emulator.log')
        time.sleep(.04)
    if len(clips)!=1:
        raise RuntimeError('DuckStation did not start internal MP4 capture')
    return clips.pop(),time.monotonic()

def finish_internal(clip,start,hold):
    hold(['F8'],.04)
    elapsed=time.monotonic()-start
    for _ in range(80):
        result=sp.run(['ffprobe','-v','quiet','-select_streams','v:0','-show_entries',
                       'stream=width,height,duration,nb_frames','-of','csv=p=0',str(clip)],
                      capture_output=True,text=True)
        if result.returncode==0 and result.stdout.strip():break
        time.sleep(.08)
    else:
        raise RuntimeError('DuckStation did not finalize its MP4')
    width,height,duration,frames=result.stdout.strip().split(',')
    clip.replace(base/'test.mp4')
    print(f'ENG_CAPTURE {"unlimited" if fast else "realtime"} wall={elapsed:.3f}s video={duration}s frames={frames} '
          f'speed={float(duration)/elapsed:.2f}x size={width}x{height}',flush=True)
    if (width,height)!=('640','480') or not 58<float(frames)/float(duration)<61:
        raise RuntimeError('Unexpected internal video format')
    if steps:
        audio=sp.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries',
                               'stream=duration','-of','csv=p=0','test.mp4'],text=True).strip()
        if not audio or abs(float(audio)-float(duration))>.15:
            raise RuntimeError(f'Missing or truncated SPU capture: {audio!r} vs {duration}s')

def check_steps_sound(path,frames):
    # Check what the muxer actually wrote, including AAC priming and the tail.
    duration=sp.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries',
                              'stream=duration','-of','csv=p=0',path],text=True).strip()
    if not duration or abs(float(duration)-frames/60)>.01:
        raise RuntimeError(f'Audio length mismatch in {path}: {duration!r}')
    report=sp.run(['ffmpeg','-hide_banner','-nostdin','-i',path,'-vn','-af',
                   'silencedetect=noise=-55dB:d=0.08,volumedetect','-f','null','-'],
                  check=True,stderr=sp.PIPE,text=True).stderr
    peak=re.search(r'max_volume: ([-.\d]+) dB',report)
    if 'silence_start:' in report or not peak or float(peak[1]) < -35:
        raise RuntimeError(f'Quiet or interrupted game sound in {path}')
    print(f'ENG_CAPTURE audio={duration}s peak={peak[1]}dBFS',flush=True)

with TemporaryDirectory(dir='/dev/shm',prefix='engrenagens-') as session, open('emulator.log','w') as log:
    # Assemble only in tmpfs. Never launch the template or reuse a previous session.
    exe=Path(session)/(game+'.exe')
    layers=sys.stdin.buffer.read(payload_size(menu,marcus,obs or room,intro,steps)+1)
    exe.write_bytes(session_image((base/exe.name).read_bytes(),layers,menu,marcus,obs or room,intro,steps))
    proc=sp.Popen([str(base/'app/AppRun'),'-batch','-nogui','-fullscreen','-fastboot',str(exe)],env=env,stdout=log,stderr=log)
    try:
        if dev8:
            for _ in range(100):
                runtime=Path('emulator.log').read_text(errors='replace')
                if proc.poll() is not None or 'ENG_DEV8 ram_banks=0' in runtime:
                    raise RuntimeError('PS1 exited or expanded memory is mirrored')
                if cpu100 and 'CPU clock speed is set to' in runtime:
                    raise RuntimeError('Unexpected clock override in the 100% replay')
                verified=('ENG_DEV8 ram_banks=4 bank_mib=2' in runtime and '8MB RAM is enabled' in runtime
                          and (cpu100 or f'CPU clock speed is set to {clock*100}% ({clock} / 1)' in runtime))
                if (verified
                        and 'ENG_GEARS ready=1' in runtime
                        and (not marcus or ('ENG_INTRO ready=1' if intro or steps else 'ENG_MARCUS ready=1') in runtime)
                        and (not menu or 'ENG_MENU ready=1' in runtime)):
                    break
                time.sleep(.2)
            else:
                raise RuntimeError('Missing CPU or RAM confirmation from DuckStation')
        else:
            time.sleep(4)
            if 'ENG_GEARS ready=1' not in Path('emulator.log').read_text(errors='replace'):
                raise RuntimeError('Gears of War PC data not loaded')
        sp.run(['xwininfo','-root','-tree'],stdout=open('windows.txt','w'))
        import re
        match=re.search(r'(0x[0-9a-f]+) "'+game+r'"',Path('windows.txt').read_text())
        if not match: raise RuntimeError('Game window not found')
        window=int(match[1],16)
        x.XRaiseWindow(display,window)
        x.XSetInputFocus(display,window,1,0)
        x.XWarpPointer(display,0,window,0,0,0,0,639,479)
        x.XSync(display,0)
        time.sleep(.3)
        def hold(buttons,seconds):
            for b in buttons:key(b,1)
            time.sleep(seconds)
            for b in buttons:key(b,0)
        hold('g',.17)
        time.sleep(1.45 if dev8 else .35)
        # Warnings can outlive normal OSD messages. Wait outside the recording.
        log_text=Path('emulator.log').read_text(errors='replace')
        if not fast and 'OSD [UnsafeCfgWarn]' in log_text:
            time.sleep(11)
        if walk and not steps and 'ENG_WALK ready=1' not in log_text:
            raise RuntimeError('Rebuild the PS1 template with -Walk')
        if match_inputs and 'ENG_MATCH ready=1' not in log_text:
            raise RuntimeError('Missing analog reference. Rebuild with -Walk.')
        if obs and not steps and 'ENG_OBS ready=1' not in log_text:
            raise RuntimeError('Rebuild with -Obs')
        if room and not steps and 'ENG_ROOM source=' not in log_text:
            raise RuntimeError('Rebuild the S01 room with -Obs')
        if s02 and not steps and 'ENG_S02 first=' not in log_text:
            raise RuntimeError('Missing second prison room')
        if wretch and 'ENG_WRETCH ready=1 clips=5' not in log_text:
            raise RuntimeError('Rebuild the character viewer with -Marcus')
        if marcus and not walk and not intro and not wretch:
            snap('model')
        if '--video' in sys.argv:
            if internal:
                if obs and 'replay_tick=' not in log_text:raise RuntimeError('Rebuild -Obs for unlimited capture')
                log.write('ENG_CAPTURE unlimited\n' if fast else 'ENG_CAPTURE realtime\n')
                log.flush()
                clip,record_start=internal_video(proc,hold)
            else:
                offset=(base/'game.raw').stat().st_size/(44100*4)
                video=sp.Popen(['ffmpeg','-loglevel','error','-y','-f','x11grab','-framerate','60' if dev8 else '30',
                    '-draw_mouse','0','-window_id',str(window),'-video_size','640x480','-i',os.environ['DISPLAY'],
                    '-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-preset','ultrafast','-crf','15',
                    '-movflags','+faststart','test.mp4'],stdin=sp.PIPE)
            try:
                if play:
                    from walk_window import show
                    if steps:hold('t',.18)
                    show(window,key,proc)
                elif intro:
                    time.sleep(.2)
                    hold('zt' if '--clean-only' in sys.argv else 't',.18)
                    start=time.monotonic()
                    while True:
                        status=Path('emulator.log').read_text(errors='replace')
                        if 'ENG_INTRO end hud=' in status:break
                        if proc.poll() is not None or time.monotonic()-start>110 or 'Abort at ' in status:
                            raise RuntimeError('Incomplete opening')
                        time.sleep(.05)
                    time.sleep(.36)
                elif room or wretch:
                    begins=[]
                    ending='ENG_WRETCH end ' if wretch else 'ENG_TOUR end '
                    start=time.monotonic()
                    time.sleep(.15 if fast else .7)
                    for i,buttons in enumerate(('t','zt')):
                        begins.append(time.monotonic()-start)
                        hold(buttons,.18)
                        while Path('emulator.log').read_text(errors='replace').count(ending)<=i:
                            if proc.poll() is not None or time.monotonic()-start-begins[-1]>26:
                                raise RuntimeError('Incomplete character or prison tour')
                            time.sleep(.03 if fast else .15)
                        time.sleep(.34 if fast else .7)
                elif obs:
                    time.sleep(.15 if fast else .65)
                    for index,name in enumerate(obs_names):
                        hold('zt' if name=='clean' else 't',.18)
                        start=time.monotonic()
                        while True:
                            status=Path('emulator.log').read_text(errors='replace')
                            if status.count('ENG_OBS end hud=')>index:break
                            if proc.poll() is not None or time.monotonic()-start>140 or 'Abort at ' in status:
                                raise RuntimeError('Incomplete OBS playback')
                            if time.monotonic()-start>7 and status.count('ENG_STEPS start' if steps else 'ENG_OBS tick=0 ')<=index:
                                raise RuntimeError('OBS session did not start')
                            time.sleep(.03 if fast else .3)
                        time.sleep(.34 if fast else .9)
                elif match_inputs:
                    time.sleep(.6)
                    for button in ('t','x','zt','x'):
                        hold(button,.15)
                        time.sleep(21.75)
                elif walk:
                    start=time.monotonic()
                    def at(seconds):
                        time.sleep(max(0,start+seconds-time.monotonic()))
                    # Only the emulated pad drives the game. Include continuous
                    # changes of direction, diagonal input and a complete stop.
                    route=[(.85,'w'),(3.25,''),(3.95,'s'),(5.9,''),(6.45,'a'),
                           (8.15,'d'),(11.55,'a'),(13.25,'aw'),(14.8,'wd'),
                           (16.35,'ds'),(17.9,'as'),(19.45,'')]
                    if sprint:
                        # Same heading, three gaits. Release Cross at full stick,
                        # then turn and test the side and backward run cycles.
                        route=[(.18,'x'),(.75,'wh'),(2,'w'),(3.15,'wx'),
                               (4.15,'w'),(4.65,'e'),(5.5,''),(5.8,'w'),
                               (6.7,'wx'),(7.75,'wh'),(8.65,'d'),(9.6,'a'),
                               (10.55,'s'),(11.35,'wax'),(12.45,'x'),(13.35,'')]
                    period=14.5 if sprint else 21.6
                    if aim:
                        # J is L2. Orbit from idle, strafe and turn with both
                        # sticks, then hold Cross across a second aim transition.
                        route=[(.8,'j'),(1.65,'jek'),(2.25,'j'),(2.6,'jd'),
                               (3.65,'jwdq'),(4.25,'jw'),(4.95,'w'),
                               (5.75,'wx'),(6.65,'wxj'),(7.65,'wx'),
                               (8.45,'j'),(9.1,'jai'),(9.35,'jak'),(10.1,'js'),
                               (11.05,'ju'),(11.3,'j'),(11.95,''),(12.18,'k'),(12.48,'')]
                        period=14.0
                    for base_time in (0,period):
                        held=set()
                        for when,buttons in route:
                            at(base_time+when)
                            for k in held-set(buttons):key(k,0)
                            for k in set(buttons)-held:key(k,1)
                            held=set(buttons)
                        if not base_time:
                            at(period-.6)
                            hold('zv',.14)
                    at(period*2-.6)
                elif marcus:
                    start=time.monotonic()
                    def until(seconds):
                        time.sleep(max(0,start+seconds-time.monotonic()))
                    # First pass includes counters, second pass is clean for editing.
                    until(.6)
                    hold('t',.15)
                    for k in range(1,7):
                        until(k*3.2)
                        hold('x',.15)
                    until(22.4)
                    hold('zv',.16)
                    until(22.8)
                    hold('x',.16)
                    until(23.4)
                    hold('t',.16)
                    for k in range(1,7):
                        until(22.8+k*4.0)
                        hold('x',.16)
                    until(51.1)
                elif menu:
                    start=time.monotonic()
                    # Reference starts at frame 931. Time the confirmations to
                    # the first flare, not to the following change of heading.
                    events=[
                        (2.65,'Return'),(4.47,'Down'),(4.86,'Up'),(5.39,'x'),(7.32,'x'),(8.99,'x'),
                        (10.59,'Down'),(11.22,'s'),(11.56,'s'),(11.80,'s'),(12.10,'x'),
                        # Let loading finish, walk and return to main.
                        (21.95,'w'),(23.1,'Return'),(23.7,'c'),
                        # Exercise the disabled save entries, back, cancel
                        # loading with Circle and skip the retry with Start.
                        (24.32,'x'),(24.88,'x'),(25.43,'s'),(25.74,'x'),(26.05,'Up'),
                        (26.42,'x'),(26.95,'c'),(27.40,'x'),(27.97,'Up'),
                        (28.36,'x'),(29.02,'c'),(29.5,'x'),(30.05,'Return'),
                        (30.64,'Return'),(31.16,'c'),
                        # Check all four settings pages as well.
                        (31.7,'Up'),(32.35,'x'),(33.9,'x'),(34.5,'d'),(35.05,'c'),
                        (35.55,'s'),(36,'x'),(36.65,'d'),(37.3,'c'),
                        (37.75,'s'),(38.15,'x'),(38.80,'a'),(39.45,'c'),
                        (39.9,'s'),(40.35,'s'),(40.8,'x'),(41.5,'d'),
                        (42,'s'),(42.5,'x'),(43.4,'c'),(44,'c')]
                    for when,button in events:
                        time.sleep(max(0,start+when-time.monotonic()))
                        hold([button],.75 if button=='w' else .14)
                    time.sleep(1.2)
                elif dev8:
                    time.sleep(1)
                    hold('w',.85)
                    hold('x',.18)
                    time.sleep(.55)
                    hold('d',.35)
                    hold('j',.95)
                    hold('f',.18)
                    hold('jq',.24)
                    hold('j',.62)
                    hold('e',.13)
                    time.sleep(.65)
                    hold('c',.16)
                    hold('a',1.23)
                    hold('wv',.74)
                    hold('w',.35)
                    hold('e',.29)
                    hold('ju',.23)
                    hold('ji',.39)
                    hold('h',.14)
                    time.sleep(.65)
                    hold(['Return'],.2)
                    time.sleep(.75)
                    hold(['Return'],.2)
                    time.sleep(1.1)
                else:
                    time.sleep(1.4)
                    hold(['Return'],.14);time.sleep(.42)
                    hold('w',.77);hold('x',.14);time.sleep(.58)
                    hold('e',.16);hold('jk',1.06);time.sleep(.4)
                    hold('q',.39);hold('jk',1.28);time.sleep(.55)
                    hold('e',.23);hold('c',.14)
                    hold('d',.81);hold('w',.96);hold('a',.76)
                    hold('x',.14);time.sleep(1)
                    snap('dente')
                    time.sleep(3.7)
                    snap('giro')
                    hold('f',.18);hold('ju',.19);hold('ji',.34);hold('h',.1);hold('c',.15)
                    hold('de',.32);hold('wv',.78);hold('ji',.15);hold('h',.09)
                    time.sleep(.55)
                    hold(['Return'],.15);time.sleep(.55)
                    snap('pausa')
                    time.sleep(.6)
            finally:
                if internal:finish_internal(clip,record_start,hold)
                else:video.communicate(input=b'q',timeout=10)
        elif '--preview' in sys.argv:
            # Wait for DuckStation's development RAM and clock warning to expire.
            time.sleep(12)
            snap('preview')
            hold(['Return'],.2)
            time.sleep(.65)
            snap('entrada')
        elif dev8:
            hold('w',.86)
            hold('x',.17)
            time.sleep(.65)
            snap('cobertura')
            hold('j',.55)
            hold('f',.15)
            hold('c',.15)
            hold('d',.85)
            hold('wv',.6)
            time.sleep(.55)
            snap('movimento')
        else:
            snap('titulo')
            hold(['Return'],.16);time.sleep(.65)
            snap('jogo')
            hold('w',.79);hold('x',.16);time.sleep(.35)
            snap('abrigo')
            key('j',1);key('k',1);time.sleep(.5)
            snap('mira')
            key('j',0);key('k',0)
            hold('c',.14);hold('eu',.14)
            key('j',1);key('k',1);time.sleep(.55)
            snap('flanco')
            key('Tab',1);time.sleep(3)
            snap('metricas')
            for b in 'wdei':key(b,1)
            time.sleep(.12)
            snap('eixos')
            for b in 'wdei':key(b,0)
            key('Tab',0);key('j',0);key('k',0)
            hold('g',.18);time.sleep(.28);snap('digital')
            hold('g',.18);time.sleep(.35);snap('reconexao')
    finally:
        proc.terminate()
        try:proc.wait(timeout=4)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()

if marcus:
    runtime=Path('emulator.log').read_text(errors='replace')
    clips=[int(n) for n in re.findall(r'ENG_MARCUS clip=(\d+)',runtime)]
    metrics=re.findall(r'ENG_MARCUS seq=(\d+) frame=(\d+) fps10=(\d+) drawn=(\d+) peak=(\d+) dropped=(\d+)',runtime)
    if not walk and not intro and not wretch and (clips!=list(range(1,7))+list(range(7)) or not metrics):
        raise RuntimeError('Unexpected Marcus playback, inspect emulator.log')
    def extract(name,start,duration):
        sp.run(['ffmpeg','-loglevel','error','-y','-ss',str(start),'-i','test.mp4','-t',str(duration),
                '-an','-vf',stamp('setsar=1'),'-c:v','libx264','-preset','veryfast','-crf','12','-threads','3',
                '-pix_fmt','yuv420p','-movflags','+faststart',name+'.mp4'],check=True)
    if aim or (obs and not s02):
        # Both recorded paths exercise R2 with and without L2. L3 or the
        # replay boundary resets the counter before the clean pass.
        passes=[]
        for rounds,weight in re.findall(r'ENG_SHOT rounds=(\d+) aim=(\d+)',runtime):
            remaining=int(rounds)
            if remaining==305:passes.append([])
            if not passes or remaining!=305-len(passes[-1]):
                raise RuntimeError('Unexpected R2 counter in game log')
            passes[-1].append(int(weight))
        if len(passes)!=(len(obs_names) if obs else 2) or any(not {0,256}.issubset(p) for p in passes):
            raise RuntimeError('Missing R2 with or without L2 in a capture pass')
        print('R2 events per pass',list(map(len,passes)),flush=True)
    shots=[]
    if play:
        audio=['-map','0:v:0','-map','0:a:0','-c:a','copy'] if steps else []
        sp.run(['ffmpeg','-v','error','-y','-i','test.mp4',*audio,'-vf',stamp('setsar=1'),
                '-c:v','libx264','-crf','12','-preset','veryfast','-threads','3','-movflags','+faststart','session.mp4'],check=True)
    elif intro:
        clean='--clean-only' in sys.argv
        records=re.findall(r'ENG_INTRO end hud=(\d) ticks=(\d+) peak=(\d+) dropped=(\d+)',runtime)
        if (len(records)!=1 or records[0][:2]!=(str(int(not clean)),'1724') or
                int(records[0][2])<100 or records[0][3]!='0' or
                'ENG_RELEASE model=Marcus_NoArmor tick=1076 ' not in runtime or
                'ENG_REUSE page=1 model=Marcus ' not in runtime or
                'ENG_RELEASE model=Jack tick=829 ' not in runtime or
                'ENG_INTRO closed available=3145728 captions=2047' not in runtime):
            raise RuntimeError('Incomplete opening, memory handoff or dropped geometry')
        names=('opening-clean' if clean else 'opening',)
        target_frames=3448
    elif wretch:
        records=re.findall(r'ENG_WRETCH end hud=(\d) ticks=(\d+) peak=(\d+) dropped=(\d+)',runtime)
        print('Wretch preview',records,flush=True)
        if ([r[0] for r in records]!=['1','0'] or
                any(ticks!='648' or int(peak)<100 or drops!='0' for _,ticks,peak,drops in records)):
            raise RuntimeError('Incomplete Wretch preview or dropped geometry')
        names=('wretch','clean')
        target_frames=1296
    elif room:
        results=re.findall(r'ENG_TOUR end hud=(\d) peak=(\d+) dropped=(\d+)',runtime)
        print('S02 tour' if s02 else 'S01 tour',results)
        if [v[0] for v in results]!=['1','0'] or any(v[2]!='0' for v in results):
            raise RuntimeError('Incomplete S01 tour or dropped geometry')
        if dom and 'ENG_DOM tick=' not in runtime:
            raise RuntimeError('Dom did not render in the doorway')
        names=('dom','dom-clean') if dom else ('prison','prison-clean')
        if s02:
            names=('passage','passage-clean')
        if not fast:
            for name,start in zip(names,begins):
                extract(name,start,20.05)
        target_frames=1200
    elif obs:
        if 'ENG_DOM tick=' not in runtime:
            raise RuntimeError('No visible Dom animation in S01')
        if steps and ('ENG_INTRO closed available=3145728 captions=2047' not in runtime or
                      f'ENG_STEPS handoff tick={HANDOFF_TICK} available=3145728 dropped=0' not in runtime or
                      'ENG_S02 first=' not in runtime):
            raise RuntimeError('Missing handoff from the opening to gameplay')
        if steps and ('ENG_AUDIO handoff lines=11 ' not in runtime or
                      not re.search(r'ENG_AUDIO drained samples=\d+ underruns=0 ',runtime) or
                      not re.search(r'ENG_AUDIO end contacts=[1-9]',runtime) or
                      'ENG_AUDIO route=0 ' not in runtime):
            raise RuntimeError('Missing game audio or SPU underrun. Rebuild -Steps and inspect emulator.log')
        if door:
            for marker in ('ENG_PATH begin=220 ', 'ENG_PATH prompt=514', 'ENG_PATH selected=522 route=1',
                           'ENG_PATH return=725 route=1 lines=63', 'ENG_DOOR tick=1110 look=12',
                           'ENG_DOOR tick=1800 look=0 objectives=1 task=1',
                           'ENG_DOOR tick=1990 look=0 objectives=0 task=1 open=1'):
                if marker not in runtime:
                    raise RuntimeError('Incomplete door replay: '+marker)
        elif steps and not all(marker in runtime for marker in (
                'ENG_PATH begin=202 ', 'ENG_PATH prompt=496', 'ENG_PATH selected=542 route=1',
                'ENG_PATH return=745 route=1 lines=63')):
            raise RuntimeError('Incomplete Dom dialogue, choice or control return')
        ticks=DOOR_TICKS if door else STEPS_TICKS if steps else 900 if s02 else OBS_TICKS
        target_frames=2*(HANDOFF_TICK+ticks) if steps else 1800 if s02 else 7203
        h=2166136261
        track_end=len(layers)-(INTRO_BYTES+STEPS_AUDIO_BYTES if steps else 0)
        controls=layers[track_end-OBS_BYTES:track_end]
        if door:
            if controls[:4]!=b'DOR1' or int.from_bytes(controls[4:8],'little')!=ticks:
                raise RuntimeError('Missing packed door track')
            controls=b''.join(controls[i:i+5]+bytes(3) for i in range(8,8+ticks*5,5))
        for byte in controls[:ticks*8]:
            h=((h^byte)*16777619)&0xffffffff
        rows=[tuple(map(int,row)) for row in re.findall(
            r'ENG_OBS end hud=(\d) ticks=(\d+) hash=(\d+) dropped=(\d+)',runtime)]
        print('OBS replay',rows,flush=True)
        if rows!=[(int(name=='replay'),ticks,h,0) for name in obs_names]:
            raise RuntimeError('Incomplete OBS input or dropped geometry')
        if s02:
            checkpoint=750 if door else 780 if steps else 360
            stops=re.findall(rf'ENG_OBS tick={checkpoint} .*? x=(-?\d+) z=(-?\d+)',runtime)
            if len(stops)!=len(rows) or any(not (512*64<int(x)<844*64 and 36*64<=int(z)<=188*64)
                                            for x,z in stops):
                raise RuntimeError('Marcus did not enter S02')
        names=obs_names
        if s02:
            stem=('door' if door else 'steps' if steps else 'passage')+str(clock*100)
            names=[stem+('-clean' if name=='clean' else '') for name in obs_names]
        elif cpu100:
            names=['cpu100' if name=='replay' else 'cpu100-clean' for name in obs_names]
    if obs or intro or wretch or (fast and room):
        pixels=sp.check_output(['ffmpeg','-v','error','-i','test.mp4','-vf','fps=60,crop=12:12:48:48,scale=1:1',
            '-pix_fmt','rgb24','-f','rawvideo','-'])
        pulses=[]
        for i,(r,g,b) in enumerate(zip(pixels[::3],pixels[1::3],pixels[2::3])):
            if r<65 and g>200 and b>200:
                if not pulses or i>pulses[-1][1]+3:pulses.append([i,i+1])
                else:pulses[-1][1]=i+1
        pulses=[v for v in pulses if v[1]-v[0]>=6]
        print('Capture time ranges',pulses,flush=True)
        if len(pulses)!=2*len(names):raise RuntimeError('Missing replay time boundaries')
        for i,name in enumerate(names):
            first,last=pulses[2*i][1],pulses[2*i+1][0]
            if abs(last-first-target_frames)>(max(15,target_frames//80) if fast else 180):
                raise RuntimeError('Unexpected PS1 duration')
            if steps:
                # The end marker waits for the GPU, while the SPU runs continuously.
                # Drop late marker latency instead of speeding up the entire take.
                # This is the same NTSC conversion as the 22,050 Hz music stream.
                nominal=round(target_frames*657/655)
                last=min(last,first+nominal)
            # Count from frame zero on the same 60 Hz grid as the detector.
            # Seeking first can round across the final marker at 59.817 Hz.
            filters=(f'fps=60,trim=start_frame={first}:end_frame={last},setpts=(PTS-STARTPTS)*{target_frames}/{last-first},'
                     'fps=60,tpad=stop_mode=clone:stop_duration=0.12,setsar=1')
            output=['-an','-frames:v',str(target_frames)]
            if steps:
                # One time transform for both tracks. Limiting the video with
                # -frames:v can terminate AAC early, so trim inside each filter.
                samples=735*target_frames
                rate=round(44100*(last-first)/target_frames)
                audio=(f'aresample=44100,atrim=start_sample={735*first}:end_sample={735*last},'
                       f'asetpts=PTS-STARTPTS,asetrate={rate},aresample=44100,atrim=end_sample={samples},'
                       f'volume=-2dB,afade=t=in:ns=220,afade=t=out:ss={samples-1323}:ns=1323')
                output=['-map','0:v:0','-map','0:a:0','-af',audio,'-c:a','aac','-b:a','192k']
                filters+=f',trim=end_frame={target_frames}'
            sp.run(['ffmpeg','-v','error','-y','-i','test.mp4',*output,'-vf',stamp(filters),
                    '-c:v','libx264','-preset','veryfast','-crf','12',
                    '-threads','3','-pix_fmt','yuv420p','-movflags','+faststart',name+'.mp4'],check=True)
            if steps:check_steps_sound(name+'.mp4',target_frames)
    elif room or play:
        pass
    elif match_inputs:
        expected=[]
        for route in range(2):
            h=2166136261
            start=len(layers)-2*621*4+route*621*4
            for byte in layers[start:start+621*4]:
                h=((h^byte)*16777619)&0xffffffff
            expected.append(h)
        rows=[tuple(map(int,v)) for v in re.findall(
            r'ENG_MATCH route=(\d) hud=(\d) hash=(\d+) yaw=\d+ pitch=-?\d+ dropped=(\d+)',runtime)]
        print('Analog input checks from PS1',rows,flush=True)
        if rows!=[(i,hud,expected[i],0) for hud in (1,0) for i in range(2)]:
            raise RuntimeError('PS1 input sequence mismatch or dropped geometry')
        # Use the displayed frame boundaries, not the host keystroke time.
        pixels=sp.check_output(['ffmpeg','-v','error','-i','test.mp4','-vf','crop=12:12:48:48,scale=1:1',
            '-pix_fmt','rgb24','-f','rawvideo','-'])
        pulses=[]
        for i,(r,g,b) in enumerate(zip(pixels[::3],pixels[1::3],pixels[2::3])):
            if r<70 and g>185 and b>185:
                if not pulses or i>pulses[-1][1]+2:pulses.append([i,i+1])
                else:pulses[-1][1]=i+1
        pulses=[v for v in pulses if v[1]-v[0]>=5]
        print('Timing boundaries',pulses,flush=True)
        if len(pulses)!=8:raise RuntimeError('Expected four bracketed input passes')
        for i,name in enumerate(('passarela','portao','passarela-clean','portao-clean')):
            first,last=pulses[2*i][1],pulses[2*i+1][0]
            if abs((last-first)-1242)>45:raise RuntimeError('Unstable emulation clock')
            filters=(f'trim=end_frame={last-first},setpts=(PTS-STARTPTS)*1242/{last-first},'
                     'fps=60,tpad=stop_mode=clone:stop_duration=0.1,setsar=1')
            sp.run(['ffmpeg','-v','error','-y','-ss',str(first/60),'-i','test.mp4','-vf',stamp(filters),
                    '-frames:v','1242','-an','-c:v','libx264','-preset','veryfast','-crf','12','-threads','3',
                    '-pix_fmt','yuv420p','-movflags','+faststart',name+'.mp4'],check=True)
    elif aim:
        rows=[tuple(map(int,row)) for row in re.findall(
            r'ENG_WALK seq=\d+ .*?speed=(\d+) paused=0 hud=(\d+) dropped=(\d+) roadie=(\d+) cross=(\d+) jog=(\d+) aim=(\d+) yaw=(-?\d+) pitch=(-?\d+)',runtime)]
        if any(v[2] for v in rows):raise RuntimeError('Dropped geometry during L2')
        for hud in (1,0):
            samples=[v for v in rows if v[1]==hud]
            aimed=[v for v in samples if v[6]==256]
            if not any(v[0]==0 for v in aimed) or not any(v[0]>0 for v in aimed):
                raise RuntimeError('Expected stationary and moving L2')
            if len({v[7] for v in aimed})<2 or len({v[8] for v in aimed})<2:
                raise RuntimeError('Expected both camera axes with L2')
            if any(v[3] or v[5] for v in aimed) or samples[-1][6]:
                raise RuntimeError('Expected walking during L2 and release at the end')
            stages=[(256,1,256,0),(0,1,0,256),(256,1,256,0)]
            for v in samples:
                if stages and v[3:7]==stages[0]:stages.pop(0)
            if stages:raise RuntimeError('L2 did not interrupt and resume Cross')
            print('L2 HUD',hud,'verified idle, strafe, camera, Cross, release')
        extract('aim',0,13.2)
        extract('aim-clean',14,13.2)
    elif sprint:
        rows=[tuple(map(int,row)) for row in re.findall(
            r'ENG_WALK seq=\d+ x=(-?\d+) z=(-?\d+) blend=\d+ phase=\d+ speed=(\d+) paused=0 hud=(\d+) dropped=(\d+) roadie=(\d+) cross=(\d+) jog=(\d+)',runtime)]
        if any(v[4] for v in rows):raise RuntimeError('Dropped geometry during sprint')
        for hud in (1,0):
            samples=[v for v in rows if v[3]==hud]
            if not any(speed==0 and weight==0 and held for _,_,speed,_,_,weight,held,_ in samples):
                raise RuntimeError('Expected idle while holding X')
            stages=[(0,0,0),(0,0,256),(256,1,256),(0,0,256)]
            for v in samples:
                if stages and v[2]==127 and v[5:]==stages[0]:
                    stages.pop(0)
            if stages:raise RuntimeError('Expected walk, run, roadie and return to run')
            print('HUD',hud,'verified walk, upright run, roadie, upright run')
        extract('gaits',0,13.8)
        extract('gaits-clean',14.5,13.8)
    elif walk:
        samples=[tuple(map(int,row)) for row in re.findall(
            r'ENG_WALK seq=\d+ x=(-?\d+) z=(-?\d+) blend=(\d+) phase=\d+ speed=(\d+) paused=0 hud=(\d+) dropped=(\d+)',runtime)]
        stats=re.findall(r'ENG_STATS fps10=(\d+) ram_kib=(\d+)',runtime)
        if not samples or not stats or any(s[-1] for s in samples):
            raise RuntimeError('Missing telemetry or dropped triangles in the walking test')
        for hud in (0,1):
            values=[s for s in samples if s[4]==hud]
            steps={(int(x1>x0)-int(x1<x0),int(z1>z0)-int(z1<z0))
                   for (x0,z0,*_),(x1,z1,*_) in zip(values,values[1:])}
            if len(steps)!=9 or not any(s[2]==256 for s in values) or not values or values[-1][2]!=0:
                raise RuntimeError(f'Incomplete pad route for HUD {hud}: {steps}')
        print('Walk',len(samples),'samples, all directions + idle, last FPS x10 / KiB',stats[-1])
        extract('walk',0,20.7)
        extract('clean',21.6,20.7)
        shots=[('forward',2.2),('back',4.8),('left',7.4),('right',10.4),('diagonal',15.4),('idle',20.3)]
    else:
        print('Clips',clips,'metrics',metrics[-1:])
        extract('marcus',0,22.2)
        extract('clean',23.05,27.5)
        for i,name in enumerate(('idle','walk','run','roadie','kick','rise','headset')):
            extract(name,23.05+i*4,3.5)
            shots.append((name,i*3.2+.75))
    for name,when in shots:
        sp.run(['ffmpeg','-v','error','-y','-ss',str(when),'-i','test.mp4',
                '-vf',stamp(),'-frames:v','1',name+'.png'],check=True)
elif '--video' in sys.argv:
    codec=['-c:v','copy']
    if menu:
        runtime=Path('emulator.log').read_text(errors='replace')
        pages=[int(n) for n in re.findall(r'ENG_MENU page=(\d+)',runtime)]
        changes=re.findall(r'ENG_MENU option=(\d+) value=(\d+)',runtime)
        print('Pages',pages,'settings',changes)
        cards=re.findall(r'ENG_MENU card=(\d+)',runtime)
        loads=re.findall(r'ENG_MENU loading difficulty=(\d+)',runtime)
        print('Cards',cards,'loading',loads)
        if cards!=list('12012') or loads!=list('122'):
            raise RuntimeError('Unexpected difficulty or retry')
        if pages != [1,2,11,12,13,10,1,2,11,12,11,12,13,12,13,10,1,4,5,4,6,4,7,4,8,4,1] or changes!=[
                ('1','0'),('3','6'),('5','7'),('7','6'),('8','1')]:
            raise RuntimeError('Unexpected menu traversal, inspect emulator.log')
        codec=['-vf',stamp('setsar=1'),'-c:v','libx264','-preset','veryfast','-crf','13','-threads','3','-pix_fmt','yuv420p']
        game='menu'
    elif dev8:
        runtime=Path('emulator.log').read_text(errors='replace')
        rows=re.findall(r'ENG_DEV8 seq=(\d+) vb=(\d+) fps10=(\d+) cover=(\d+) peek=(\d+) swap=(\d+) sprint=(\d+) mode=(\d+) tick=(\d+) analog=(\d+)',runtime)
        if not rows or not any(all(int(value)>0 for value in row[3:7]) and row[9]=='1' for row in rows):
            raise RuntimeError('Movement test did not reach all controller checkpoints')
        codec=['-vf',stamp('scale=1280:960:flags=neighbor,setsar=1'),'-c:v','libx264','-preset','veryfast','-crf','14','-threads','3','-pix_fmt','yuv420p']
    sp.run(['ffmpeg','-loglevel','error','-y','-i','test.mp4','-f','s16le','-ar','44100','-ac','2',
            '-ss',str(offset),'-i','game.raw','-map','0:v','-map','1:a',*codec,
            '-c:a','aac','-b:a','160k','-shortest','-movflags','+faststart',game+'.mp4'],check=True)
    if menu:
        for name,at in [('title',1.3),('main',3.9),('campaign',6.4),('newgame',8.26),
                        ('casual',10.05),('hardcore',11.02),('insane',11.49),
                        ('loading',14.8),('play',22.6),('options',33.2),
                        ('controls',43.0),('return',44.8)]:
            sp.run(['ffmpeg','-v','error','-y','-ss',str(at),'-i','test.mp4',
                    '-vf',stamp(),'-frames:v','1',name+'.png'],check=True)
