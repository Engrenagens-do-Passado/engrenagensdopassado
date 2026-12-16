"""Measure final Steps MP4s against PC timings and visible subtitle pixels."""
import argparse
from contextlib import redirect_stdout
import json
from pathlib import Path
import re
import subprocess as sp
import sys

import numpy as np
from scipy import signal

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
import gears
import intro_captions
import obs
from prison_ue3 import Level, LEVEL, LEVEL_HASH
import steps_audio as audio
import wretch

HZ = 11025
FRAMES = 2*(gears.HANDOFF_TICK+gears.STEPS_TICKS)
ROUTE = (1845,2207,2336)  # Question, reply and acknowledgement in the PC replay.


def decode(path,*args):
    return sp.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),*args,'pipe:1'])


def channel(path):
    raw = decode(path,'-vn','-af','pan=mono|c0=c0','-ar',str(HZ),'-f','f32le')
    return np.frombuffer(raw,'<f4')


def match(track,clip,at,rate):
    # Match the first second and allow for the capture's fractional NTSC
    # retiming. Never feed either decoded recording back into the launcher.
    clip = clip[:HZ]
    start = round((at-.5)*HZ)
    window = track[start:start+len(clip)+HZ]
    best = (-1,None)
    for speed in rate:
        ref = np.interp(np.arange(0,len(clip)-1,speed),np.arange(len(clip)),clip)
        corr = signal.correlate(window,ref,mode='valid',method='fft')
        i = int(np.argmax(corr))
        score = corr[i]/max(1e-12,np.linalg.norm(ref)*np.linalg.norm(window[i:i+len(ref)]))
        best = max(best,(float(score),(start+i)/HZ))
    if best[0]<.25:
        raise ValueError(f'No reliable sample match near {at:.3f}s (r={best[0]:.3f})')
    return best[1],round(best[0],3)


def match_ending(track,clip,voice,rates):
    # Ignore trailing padding. Find the last voiced 20 ms block, then check
    # the preceding quarter second at the measured start and NTSC rate.
    energy = np.linalg.norm(clip[:len(clip)//220*220].reshape(-1,220),axis=1)
    voiced = np.flatnonzero(energy>energy.max()*.11)
    if not len(voiced):
        raise ValueError('Empty dialogue sample')
    end = 220*(voiced[-1]+1)
    offset = max(0,end-3000)
    best = 0.
    for speed in rates:
        ref = np.interp(np.arange(offset,end-1,speed),np.arange(offset,end),clip[offset:end])
        start = round(voice*HZ+offset/speed)
        window = track[start-160:start+len(ref)+160]
        sums = np.r_[0,np.cumsum(window*window)]
        norm = np.sqrt((sums[len(ref):]-sums[:-len(ref)]+1e-10)*np.dot(ref,ref))
        corr = signal.correlate(window,ref,mode='valid',method='fft')
        best = max(best,float(np.max(corr/norm)))
    if best<.4:
        raise ValueError(f'Missing dialogue ending at {voice+end/HZ:.3f}s (r={best:.3f})')
    return round(best,3)


def subtitle_starts(path):
    # Match each caption with itself a third of a second into its display.
    # This also handles two lines, translation and adjacent cues without a gap.
    data = decode(path,'-an','-vf','crop=600:68:20:410,scale=300:34','-pix_fmt','gray','-f','rawvideo')
    pixels = np.frombuffer(data,np.uint8).reshape(FRAMES,-1)>205
    for tick in audio.TICKS+ROUTE:
        start = tick*2-18
        text = pixels[tick*2+12:tick*2+21].all(axis=0)
        if text.sum()<15:
            raise ValueError(f'Missing subtitle at tick {tick}')
        hits = pixels[start:tick*2+21,text].mean(axis=1)
        yield (start+int(np.argmax(hits>.85)))/60


def music_matches(track,score):
    """Check the actual Music_Menu wave on both sides of the PC loading interval."""
    points = []
    for at in (16,42,52,55.5,64,76,80):
        offset = at-audio.MUSIC_START+(audio.LOAD_GAP if at>audio.HANDOFF else 0)
        i = round(offset*HZ)
        clip = score[i:i+2*HZ]
        center = round(at*HZ)
        margin = HZ//6
        window = track[center-margin:center+len(clip)+margin]
        sums = np.r_[0,np.cumsum(window.astype(float)**2)]
        best = (-1.,0)
        for speed in np.arange(.996,1.0041,.0002):
            ref = np.interp(np.arange(0,len(clip)-1,speed),np.arange(len(clip)),clip)
            power = sums[len(ref):]-sums[:-len(ref)]
            corr = signal.correlate(window,ref,mode='valid',method='fft')
            corr /= np.sqrt(power*np.dot(ref,ref)+1e-12)
            index = int(np.argmax(corr))
            best = max(best,(float(corr[index]),index-margin))
        if best[0]<.17:
            raise ValueError(f'Missing Music_Menu near {at}s (r={best[0]:.3f})')
        # A late GPU marker can stretch the entire clip without causing a
        # dropout. Detect the resulting drift even when the song still matches.
        if abs(best[1])>.05*HZ:
            raise ValueError(f'Music_Menu out of sync near {at}s ({best[1]*1000/HZ:+.1f} ms)')
        points.append(dict(at_s=at,r=round(best[0],3),offset_ms=round(best[1]*1000/HZ)))
    return points


def check_releases(log,packet):
    """Check the Combat replay against the actual size and pitch of each SPU clip."""
    _,size,choice,stream,*table = audio.HEADER.unpack_from(packet)
    opening = table[6:17]+[size]
    route = table[17:]+[table[17]+choice]
    lengths = [b-a for group in (opening,route) for a,b in zip(group,group[1:])]
    lengths.append(table[6]-table[5])
    split = re.findall(r'ENG_AUDIO split tick=(\d+)',log)
    if split!=['2132']:
        raise ValueError('Missing, repeated or mistimed choice prompt')
    starts = list(audio.TICKS)+[None]*5+[int(split[0])]
    for index,tick in re.findall(r'ENG_AUDIO route=([0-4]) tick=(\d+)',log):
        starts[11+int(index)] = int(tick)
    events = [tuple(map(int,m)) for m in re.findall(
        r'ENG_AUDIO free=(\d+) bytes=(\d+) skipped=(\d+) tick=(\d+) spu_live=(\d+)',log)]
    if sorted(e[0] for e in events)!=list(range(17)):
        raise ValueError('Missing or repeated SPU release')
    for index,n,skipped,tick,live in events:
        if n!=lengths[index] or skipped!=int(index in (14,15)):
            raise ValueError(f'Wrong SPU range or route for clip {index}')
        if skipped:
            if tick!=gears.HANDOFF_TICK+542 or starts[index] is not None:
                raise ValueError('Unused route was not discarded on selection')
            continue
        # 16 bytes encode 28 samples. Allow the presentation and ENDX
        # polling latency at the original CPU clock.
        ticks = n*28*30/(16*(22050 if index<=11 else 11025))
        if starts[index] is None or abs(tick-starts[index]-ticks)>6:
            raise ValueError(f'Early or late SPU release for clip {index}')
    remaining = audio.BASE+table[5]
    if events[-1][-1]!=remaining+32768 or f'spu_live={remaining} permanent={remaining}' not in log:
        raise ValueError('Non-resident sounds still occupy the SPU')
    if f'ENG_AUDIO drained samples={stream//16*28} underruns=0 spu_live={remaining}' not in log:
        raise ValueError('Incomplete music stream or SPU underrun')
    return dict(played=14,skipped=2,prompt_bytes=lengths[16],final_spu_bytes=remaining)


def effect_match(track,clip,at,speed,cutoff):
    # Align quiet accents to the measured music clock (or a foot contact).
    # A wide search can return an unrelated door, step or syllable.
    margin = round(.004*HZ)
    start = round(at*HZ)-margin
    clip = clip[:HZ]
    ref = np.interp(np.arange(0,len(clip)-1,speed),np.arange(len(clip)),clip)
    section = track[start:start+len(ref)+2*margin]
    if cutoff:
        hp = signal.butter(3,cutoff,fs=HZ,btype='highpass',output='sos')
        ref = signal.sosfilt(hp,ref)
        section = signal.sosfilt(hp,section)
    corr = signal.correlate(section,ref,mode='valid')
    index = int(np.argmax(corr))
    power = np.linalg.norm(section[index:index+len(ref)])*np.linalg.norm(ref)
    return dict(time_s=round((start+index)/HZ,4),r=round(float(corr[index]/max(power,1e-12)),3))


def effects(track,contact,music,speed):
    body = Level(audio.ROOT,*audio.BODY)
    clip = audio.wave(body,'CogBodyWalk04',HZ)
    found = {'armour':effect_match(track,clip,contact+.024,speed,900)}
    battle = Level(audio.ROOT,*audio.BATTLE)
    for at,_,name in audio.DISTANT:
        closest = min(music,key=lambda sample:abs(sample['at_s']-at))
        start = at+closest['offset_ms']/1000
        # Keep the low frequencies of the explosion. High-pass the shorter
        # accents to suppress the score and the helicopter in their windows.
        cutoff = 0 if 'Explosion' in name else 900
        found[name] = effect_match(track,audio.wave(battle,name,HZ),start,1.,cutoff)
    return found


def measure(path,pc,clips,foot,door,score,prompt,releases=None):
    probe = json.loads(sp.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_type,codec_name,sample_rate,channels,start_time,duration,nb_frames',
        '-of','json',str(path)]))['streams']
    video,sound = probe
    if (int(video['nb_frames'])!=FRAMES or sound['codec_name']!='aac' or
            int(sound['sample_rate'])!=44100 or int(sound['channels'])!=2 or
            any(abs(float(s['duration'])-FRAMES/60)>.01 or abs(float(s['start_time']))>.001 for s in probe)):
        raise ValueError(f'Unexpected MP4 streams: {probe}')
    track = channel(path)
    # Independently triggered ADPCM samples follow the emulator's field
    # rate. The continuous soundtrack is already corrected by the launcher.
    oxide = 'blocksteps32-' in path.name
    rates = np.arange(1.011,1.0131,.0001) if oxide else np.arange(1.001,1.0051,.0001)
    speech_filter = signal.butter(3,350,fs=HZ,btype='highpass',output='sos')
    speech_track = signal.sosfilt(speech_filter,track)
    results = []
    for tick,caption,(name,clip) in zip(audio.TICKS+ROUTE,subtitle_starts(path),clips,strict=True):
        voice,r = match(track,clip,tick/30,rates)
        end_r = match_ending(speech_track,signal.sosfilt(speech_filter,clip),voice,rates)
        results.append(dict(name=name,voice_s=round(voice,4),caption_s=round(caption,4),
                            vs_caption_ms=round((voice-caption)*1000),
                            vs_pc_ms=round((voice-pc[name])*1000),r=r,end_r=end_r))
    # Suppress the low-frequency entry cue when locating the first contact.
    hp = signal.butter(3,430,fs=HZ,btype='highpass',output='sos')
    contact,r = match(signal.sosfilt(hp,track),signal.sosfilt(hp,foot),1709/30,rates)
    split,split_r = match(track,prompt,pc['SplittingUp'],rates)
    split_delta = round(1000*(split-pc['SplittingUp']))
    door_at,door_r = match(track,door,23.399,np.arange(.999,1.002,.0001))
    stats = sp.run(['ffmpeg','-hide_banner','-nostdin','-i',str(path),'-vn','-af',
                    'silencedetect=noise=-55dB:d=0.05,ebur128=peak=true:framelog=verbose',
                    '-f','null','-'],stderr=sp.PIPE,text=True,check=True).stderr
    peak = float(re.search(r'Peak:\s*([-\d.]+) dBFS',stats)[1])
    loudness = float(re.search(r'I:\s*([-\d.]+) LUFS',stats)[1])
    handoff = round(gears.HANDOFF_TICK*HZ/30)
    rms = np.sqrt(np.mean(track[handoff-5500:handoff+5500].reshape(-1,220)**2,axis=1))
    music = music_matches(track,score)
    sounds = effects(track,contact,music,1.012 if oxide else 1.003)
    report = dict(file=path.name,streams=probe,lines=results,music=music,effects=sounds,
                  prompt_s=round(split,4),prompt_vs_pc_ms=split_delta,prompt_r=split_r,
                  first_contact_s=round(contact,4),
                  door_s=round(door_at,4),door_r=door_r,
                  foot_r=r,handoff_min_20ms_dbfs=round(float(20*np.log10(rms.min())),1),
                  integrated_lufs=loudness,true_peak_dbtp=peak,silence='silence_start:' in stats)
    if releases is not None:
        report['releases'] = releases
    print(json.dumps(report,ensure_ascii=False))
    for name,point in sounds.items():
        if point['r']<.1:
            raise ValueError(f'Weak or missing sound: {name} ({point})')
    if (peak>=0 or report['silence'] or abs(door_at-23.399)>.1 or abs(contact-1709/30)>.2
            or abs(split_delta)>150
            or any(abs(row['vs_caption_ms'])>50 or abs(row['vs_pc_ms'])>100 for row in results[:11])
            or any(abs(row['vs_caption_ms'])>85 or abs(row['vs_pc_ms'])>200 for row in results[11:])):
        raise ValueError('Check subtitle sync, choice prompt, SPU contacts, silence or clipping')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('takes',nargs='+',type=Path)
    parser.add_argument('--log',type=Path,help='Corresponding emulator log for one Combat replay')
    args = parser.parse_args()
    if args.log and len(args.takes)!=1:
        parser.error('--log requires exactly one MP4')
    gears.require_game()
    releases = None
    if args.log:
        with redirect_stdout(sys.stderr):
            releases = check_releases(args.log.read_text(encoding='utf-8',errors='replace'),
                                      audio.packet(oxide='blocksteps32-' in args.takes[0].name))
    pc = channel(obs.ROOT/'footage'/obs.STEPS_VIDEO)
    scene = Level(audio.ROOT,wretch.SCENE,wretch.SCENE_HASH)
    score = audio.wave(scene,'Music_Menu',HZ)
    music_matches(pc,score)
    speech = Level(audio.ROOT,intro_captions.LOCALIZED,intro_captions.CHECKSUM)
    floor = Level(audio.ROOT,LEVEL,LEVEL_HASH)
    clips = [(name,audio.wave(speech,name,HZ)) for _,_,name,_ in intro_captions.dialogue(scene)]
    for name in audio.path_ui.LINES[:3]:
        clips.append((name,audio.wave(speech,name,HZ,export=audio.path_ui.EXPORTS.get(name))))
    timing = {name:match(pc,x,tick/30,[1.])[0] for tick,(name,x) in zip(audio.TICKS+ROUTE,clips,strict=True)}
    prompt = audio.wave(Level(audio.ROOT,*audio.INTERFACE),'SplittingUp',HZ)
    timing['SplittingUp'] = match(pc,prompt,71.062,[1.])[0]
    door = audio.wave(scene,'1_1_PrisonIntro',HZ)[22*HZ:23*HZ]
    foot = audio.wave(floor,'Footsteps_Marcus_Tile01',HZ)
    for path in args.takes:
        measure(path,timing,clips,foot,door,score,prompt,releases)


if __name__=='__main__':
    main()
