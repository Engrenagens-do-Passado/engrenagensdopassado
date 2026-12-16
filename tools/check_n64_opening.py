"""Verify the archived Gopher64 image and soundtrack against the N64 session log."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
from scipy.signal import correlate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'native'))
import n64
from campaign_harness import OPENING, soundtrack


def decoded(video, options):
    return subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(video),*options,'pipe:1'])


def check_pivot(video, loading):
    # The cropped window includes the old off-centre orbit at the left.
    pixels = decoded(video, ['-ss',str(loading+.13),'-an','-frames:v','24','-vf',
        'scale=640:480,crop=152:72:210:254,format=gray','-f','rawvideo'])
    frames = np.frombuffer(pixels, np.uint8).reshape(24,72,152)
    masks = frames>100
    if len(np.unique(masks,axis=0)) < 10:
        raise ValueError('Loading icon is not turning')
    shifts = []
    for mask in masks:
        y,x = np.nonzero(mask)
        if not 350 < len(y) < 950:
            raise ValueError('Loading icon is missing')
        shifts.append(max(abs((210+x.mean())/2-160),abs((254+y.mean())/2-150)))
    if max(shifts)>1:
        raise ValueError(f'Loading icon is orbiting by {max(shifts):.2f} px')
    return max(shifts)


def check_sound(video, shots):
    # Use measured presentation times. A slow host stretches the capture
    # even when all simulated ticks are delivered by the console.
    rate,source = soundtrack()
    captured = np.frombuffer(decoded(video,['-vn','-ac','1','-ar',str(rate),'-f','f32le']),'<f4')
    offsets = []
    for i,(tick,when) in enumerate(shots):
        if i%3 != 1:
            continue
        start = round(when*rate)
        pos = round(tick*rate/OPENING.rate)
        probe = source[pos:pos+rate//6]
        samples = captured[start-rate//3:start+rate//2]
        peak = correlate(samples,probe,mode='valid')
        k = int(np.argmax(peak))
        power = np.linalg.norm(samples[k:k+len(probe)])*np.linalg.norm(probe)
        if power and peak[k]/power>.4:
            offsets.append((tick,(k-rate//3)*1000/rate))
    if len(offsets)<8 or offsets[0][0]>180 or offsets[-1][0]<1440:
        raise ValueError('Insufficient matching audio across the opening')
    ms = np.array([offset for _,offset in offsets])
    drift = np.median(ms[-3:])-np.median(ms[:3])
    if abs(drift)>75 or np.median(abs(ms))>100:
        raise ValueError(f'Opening audio drift {drift:.1f} ms, median offset {np.median(ms):.1f} ms')
    return len(ms),np.median(ms),drift


def check_dialogue(track,clips,lines,shots):
    """Check the choice and both answers against emulated frame presentation."""
    from check_steps_audio import match
    if [i for _,i in lines]!=[0,1,2]:
        raise ValueError('Missing or repeated Combat dialogue')
    ticks,stamps = zip(*shots)
    offsets = []
    for tick,i in lines:
        at = np.interp(tick,ticks,stamps)
        voice,_ = match(track,clips[i],at,np.linspace(.97,1.03,61))
        offsets.append((voice-at)*1000)
    if max(map(abs,offsets))>150 or max(offsets)-min(offsets)>100:
        raise ValueError(f'N64 voice timing mismatch in ms: {offsets}')
    return offsets


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    args=parser.parse_args()
    data=json.loads(args.report.read_text('utf8'))
    stem=Path(data['video']).stem
    if not re.fullmatch(r'opening-[0-9]{19}',stem):
        raise ValueError('Expected a campaign opening report')
    video,=(ROOT/'footage/n64').glob(f'*-n64-{stem}-????????????.mp4')
    log='\n'.join(data['log'])
    run=OPENING.check(log,4*1024*1024,11)
    n64.opening_clock(log,OPENING.ticks,OPENING.rate)
    fps=[int(v)/10 for v in re.findall(r'^ENG_STATS fps10=(\d+)',log,re.M)]
    shift=check_pivot(video,data['menu']['times'][-2])
    hits,offset,drift=check_sound(video,data['menu']['shots'])
    print(f"{video.name}  {run['presented']}/{OPENING.ticks}  min {min(fps)} fps  "
          f"pivot {shift:.2f} px  audio {hits} matches, median {offset:.1f} ms, drift {drift:.1f} ms")
    if run['dropped']:
        raise ValueError('Opening dropped frames')
    if 'gameplay' in data:
        from check_steps_audio import HZ,channel
        from campaign_harness import gameplay_sounds
        from scipy.signal import resample_poly
        game = n64.check_campaign(log,True)
        if game!=data['gameplay']:
            raise ValueError('Gameplay receipt does not match the device log')
        lines = [(int(t),int(i)) for t,i in re.findall(r'ENG_PLAY_VOICE tick=(\d+) line=(\d+)',log)]
        clips = [resample_poly(samples,HZ,rate) for rate,samples in list(gameplay_sounds())[7:10]]
        offsets = check_dialogue(channel(video),clips,lines,game['shots'])
        fps = [int(v)/10 for v in re.findall(r'^ENG_PLAY_STATS fps10=(\d+)',log,re.M)]
        print(f"Gameplay {game['presented']}/{game['ticks']}, min {min(fps)} fps, "
              f"voice offsets {[round(x,1) for x in offsets]} ms")


if __name__=='__main__':
    main()
