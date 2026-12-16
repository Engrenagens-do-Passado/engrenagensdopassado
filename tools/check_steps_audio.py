"""Measure final Steps MP4s against PC timings and visible subtitle pixels."""
import argparse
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


def measure(path,pc,clips,foot,door):
    probe = json.loads(sp.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_type,codec_name,sample_rate,channels,start_time,duration,nb_frames',
        '-of','json',str(path)]))['streams']
    video,sound = probe
    if (int(video['nb_frames'])!=FRAMES or sound['codec_name']!='aac' or
            int(sound['sample_rate'])!=44100 or int(sound['channels'])!=2 or
            any(abs(float(s['duration'])-FRAMES/60)>.01 or abs(float(s['start_time']))>.001 for s in probe)):
        raise ValueError(f'Unexpected MP4 streams: {probe}')
    track = channel(path)
    rates = np.arange(1.001,1.0051,.0001)
    results = []
    for tick,caption,(name,clip) in zip(audio.TICKS+ROUTE,subtitle_starts(path),clips,strict=True):
        voice,r = match(track,clip,tick/30,rates)
        results.append(dict(name=name,voice_s=round(voice,4),caption_s=round(caption,4),
                            vs_caption_ms=round((voice-caption)*1000),
                            vs_pc_ms=round((voice-pc[name])*1000),r=r))
    # Suppress the low-frequency entry cue when locating the first contact.
    hp = signal.butter(3,430,fs=HZ,btype='highpass',output='sos')
    contact,r = match(signal.sosfilt(hp,track),signal.sosfilt(hp,foot),1709/30,rates)
    door_at,door_r = match(track,door,23.399,np.arange(.999,1.002,.0001))
    stats = sp.run(['ffmpeg','-hide_banner','-nostdin','-i',str(path),'-vn','-af',
                    'silencedetect=noise=-55dB:d=0.05,ebur128=peak=true:framelog=verbose',
                    '-f','null','-'],stderr=sp.PIPE,text=True,check=True).stderr
    peak = float(re.search(r'Peak:\s*([-\d.]+) dBFS',stats)[1])
    loudness = float(re.search(r'I:\s*([-\d.]+) LUFS',stats)[1])
    handoff = round(gears.HANDOFF_TICK*HZ/30)
    rms = np.sqrt(np.mean(track[handoff-5500:handoff+5500].reshape(-1,220)**2,axis=1))
    report = dict(file=path.name,streams=probe,lines=results,first_contact_s=round(contact,4),
                  door_s=round(door_at,4),door_r=door_r,
                  foot_r=r,handoff_min_20ms_dbfs=round(float(20*np.log10(rms.min())),1),
                  integrated_lufs=loudness,true_peak_dbtp=peak,silence='silence_start:' in stats)
    print(json.dumps(report,ensure_ascii=False))
    if (peak>=0 or report['silence'] or abs(door_at-23.399)>.1 or abs(contact-1709/30)>.2
            or any(abs(row['vs_caption_ms'])>50 or abs(row['vs_pc_ms'])>100 for row in results[:11])
            or any(abs(row['vs_caption_ms'])>85 or abs(row['vs_pc_ms'])>200 for row in results[11:])):
        raise ValueError('Check subtitle sync, SPU contacts, silence or clipping')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('takes',nargs='+',type=Path)
    args = parser.parse_args()
    gears.require_game()
    pc = channel(obs.ROOT/'footage'/obs.STEPS_VIDEO)
    scene = Level(audio.ROOT,wretch.SCENE,wretch.SCENE_HASH)
    speech = Level(audio.ROOT,intro_captions.LOCALIZED,intro_captions.CHECKSUM)
    floor = Level(audio.ROOT,LEVEL,LEVEL_HASH)
    clips = [(name,audio.wave(speech,name,HZ)) for _,_,name,_ in intro_captions.dialogue(scene)]
    for name in audio.path_ui.LINES[:3]:
        clips.append((name,audio.wave(speech,name,HZ,export=audio.path_ui.EXPORTS.get(name))))
    timing = {name:match(pc,x,tick/30,[1.])[0] for tick,(name,x) in zip(audio.TICKS+ROUTE,clips,strict=True)}
    door = audio.wave(scene,'1_1_PrisonIntro',HZ)[22*HZ:23*HZ]
    foot = audio.wave(floor,'Footsteps_Marcus_Tile01',HZ)
    for path in args.takes:
        measure(path,timing,clips,foot,door)


if __name__=='__main__':
    main()
