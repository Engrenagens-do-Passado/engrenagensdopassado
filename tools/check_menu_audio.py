"""Check the standard PS1 menu traversal against the installed PC score."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
import gears
from steps_audio import INTERFACE, Level, wave
from wretch import SCENE, SCENE_HASH

HZ = 4410


def check_log(log):
    memory = set(re.findall(r'ENG_MEMORY spu_bytes=(\d+) vram_bytes=(\d+)', log))
    vram = 2*320*240*2 + 128*128*2 + gears.MENU_BYTES + 36*8*2
    if f'ENG_MENU_SFX stereo=1 rate=44100 clips=6 bytes={gears.MENU_EFFECT_BYTES}' not in log:
        raise ValueError('Missing stereo effect bank')
    if memory != {(str((48+32)*1024+gears.MENU_EFFECT_BYTES), str(vram))}:
        raise ValueError(f'Unexpected SPU or VRAM use: {memory}')
    events = re.findall(r'ENG_MENU_MUSIC (\w+) samples=(\d+) buffered=(\d+) underruns=(\d+)', log)
    if any(int(misses) or not int(buffered) for _, _, buffered, misses in events):
        raise ValueError('Menu music ran out of data')
    states = [(state, int(samples)) for state, samples, _, _ in events if state != 'loop_queued']
    if [state for state, _ in states] != ['start','pause','resume','pause','resume']:
        raise ValueError(f'Unexpected music transitions: {states}')
    start, pause, resume, second, back = [samples for _, samples in states]
    if not start == 0 < pause == resume < second == back:
        raise ValueError(f'Music did not resume at the paused sample: {states}')
    return events


def locate(score, energy, track, at):
    # Find the actual PC playhead. Xvfb begins recording after the game's
    # startup messages and the two gameplay intervals suspend the score.
    clip = track[at*HZ:(at+1)*HZ]
    if len(clip) != HZ:
        raise ValueError('Truncated menu audio')
    power = energy[HZ:]-energy[:-HZ]
    corr = signal.correlate(score, clip, mode='valid', method='fft')
    corr /= np.sqrt(power*np.dot(clip, clip)+1e-11)
    i = int(np.argmax(corr))
    if not np.isfinite(corr[i]) or corr[i] < .35:
        raise ValueError(f'Missing Music_Menu near {at}s (r={corr[i]:.3f})')
    return dict(video_s=at, source_s=round(i/HZ, 3), correlation=round(float(corr[i]), 3))


def check_effects(video):
    # Independent of the packed order and FirstNode traversal in the launcher.
    # The times are the pad events of the standard menu replay, in seconds.
    expected = ((4.47,'MenuNavigateDown'), (4.86,'MenuNavigateUp'),
                (5.39,'MenuChoose02'), (7.32,'MenuChoose02'), (8.99,'MenuChoose02'),
                (23.70,'MenuBack01'), (36.65,'MenuSlideBar01Right'), (38.80,'MenuSlideBar01Left'))
    package = Level(package=INTERFACE[0], checksum=INTERFACE[1])
    raw = subprocess.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(video),
                                   '-t','41','-vn','-ac','2','-ar','11025','-f','f32le','-'])
    stereo = np.frombuffer(raw, '<f4').reshape(-1,2)
    # Suppress the score's bass before matching the attack on both channels.
    hp = signal.butter(3, 230, 'highpass', fs=11025, output='sos')
    track = signal.sosfilt(hp, stereo, axis=0)
    result = []
    for at, name in expected:
        source = wave(package, name, 44100, stereo=True)
        ref = signal.sosfilt(hp, signal.resample_poly(source, 1, 4, axis=0), axis=0)[:2600]
        start = round((at-.25)*11025)
        take = track[start:start+11025+len(ref)]
        # The score is mono. Cancel it for spatial effects such as MenuBack01.
        # The two navigation sounds are almost mono, so keep both full channels.
        if not name.startswith('MenuNavigate'):
            ref = ref - ref[:,::-1]
            take = take - take[:,::-1]
        if len(take) < len(ref):
            raise ValueError('Truncated stereo capture')
        corr = sum(signal.correlate(take[:,i], ref[:,i], mode='valid', method='fft') for i in range(2))
        energy = np.r_[0, np.cumsum(np.sum(take**2, axis=1))]
        corr /= np.sqrt((energy[len(ref):]-energy[:-len(ref)])*np.sum(ref**2)+1.e-10)
        pos = int(np.argmax(corr))
        if not np.isfinite(corr[pos]) or corr[pos] < .35:
            raise ValueError(f'Missing {name} near {at}s (r={corr[pos]:.3f})')
        result.append(dict(wave=name, pad_s=at, video_s=round((start+pos)/11025,3),
                           correlation=round(float(corr[pos]),3)))
    return result


def check(video, log, *, volume=False, loop=False):
    events = check_log(log)
    gears.require_game()
    score = wave(Level(package=SCENE, checksum=SCENE_HASH), 'Music_Menu', HZ)
    energy = np.r_[0, np.cumsum(score.astype(float)**2)]
    raw = subprocess.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(video),
                                   '-vn','-ac','1','-ar',str(HZ),'-f','f32le','-'])
    track = np.frombuffer(raw, '<f4')
    # Use title, loading and settings. The short interval between both
    # gameplay visits is dominated by overlapping menu confirmation cues.
    points = [1, 16, 33, 42]
    if volume:
        levels = list(map(int, re.findall(r'ENG_MENU option=10 value=(\d+)', log)))
        # Changing the music slider via X also plays the 927 ms confirmation.
        # Check the quiet interval after that cue and before the next input.
        start = round(51.75*HZ)
        quiet = track[start:start+HZ//2]
        if levels != [9, 10, *range(9)] or len(quiet)!=HZ//2 or np.max(np.abs(quiet)) > .001:
            raise ValueError('Volume test did not mute the music')
        points.extend([47, 56])
    if loop:
        if not any(state == 'loop_queued' for state, *_ in events):
            raise ValueError('Missing loop marker')
        points.extend([120, 144])
    matches = [locate(score, energy, track, at) for at in points]
    paused = sum(float(end)-float(begin) for begin,end in re.findall(
        r'\[\s*([\d.]+)\][^\n]*ENG_MENU_MUSIC pause .*?\[\s*([\d.]+)\][^\n]*ENG_MENU_MUSIC resume ',
        log, re.S))
    start_s = matches[0]['source_s']-points[0]
    for at, found in zip(points, matches):
        expected = (start_s+at-(paused if at>=33 else 0)) % (len(score)/HZ)
        if abs(found['source_s']-expected) > .4 + .008*at:
            raise ValueError(f'Unexpected Music_Menu playhead near {at}s')
    if loop:
        elapsed = len(score)/HZ + matches[-1]['source_s'] - matches[-2]['source_s']
        if abs(elapsed-24) > .5:
            raise ValueError('The captured track did not wrap at the end of Music_Menu')
    return dict(events=events, matches=matches, effects=check_effects(video),
                volume_checked=volume, loop_checked=loop)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--volume', action='store_true', help='Also check the extended 58 s volume test')
    parser.add_argument('--loop', action='store_true', help='Also check the extended 147 s loop test')
    args = parser.parse_args()
    result = check(args.video, args.log.read_text(errors='replace'), volume=args.volume, loop=args.loop)
    print(json.dumps(result, indent=2))
