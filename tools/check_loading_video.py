"""Inspect the stock PS1 loading screen in a raw game capture, before overlays."""
import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import re
import subprocess as sp


def sample(frame):
    """Hash all YUV planes except the H.264 macroblocks touching the bar."""
    if len(frame) != 640*480*3//2:
        raise ValueError('Truncated 640x480 YUV420 frame')
    view = memoryview(frame)
    h = sha256()
    offset = 0
    for divisor in (1, 2, 2):
        stride = 640//divisor
        left, right = 176//divisor, 464//divisor
        top, bottom = 368//divisor, 400//divisor
        end = offset+stride*(480//divisor)
        h.update(view[offset:offset+stride*top])
        for y in range(top, bottom):
            pos = offset+y*stride
            h.update(view[pos:pos+left])
            h.update(view[pos+right:pos+stride])
        h.update(view[offset+stride*bottom:end])
        offset = end
    # DuckStation's overscan crop maps the 132x2 rectangle to these two
    # scanline pairs. Count the light pixels along its whole horizontal run.
    width = sum(pixel > 120 for pixel in view[383*640+180:383*640+460])
    return h.digest(), width


def proof(samples, fps, seconds):
    longest = []
    for key, run in groupby(samples, lambda value: value[0]):
        widths = [item[1] for item in run]
        if len(widths) > len(longest):
            longest = widths
    if (len(longest) < fps*(seconds-.12) or not longest or longest[0] != 0
            or longest[-1] != 264 or len(set(longest)) < 100
            or any(b < a for a,b in zip(longest, longest[1:]))):
        raise ValueError('Expected a fixed background and a continuous 0..264 pixel bar')
    return dict(frozenFrames=len(longest), barSteps=len(set(longest))-1,
                barPixels=longest[-1], unchangedOutside=[176,368,464,400])


def check(clip, log):
    def stamp(marker):
        times = re.findall(r'^\[\s*(\d+\.\d+)\].*?'+re.escape(marker), log, re.M)
        if len(times) != 1:
            raise ValueError('Missing or repeated '+marker)
        return float(times[0])
    t0 = stamp('Starting encoder thread.')
    select = stamp('ENG_MENU loading difficulty=')
    start = stamp('ENG_FREEZE frame=')
    release = stamp('ENG_MENU_RELEASE ram=0 vram=0 spu=0 dma=0 scene=0')
    read = stamp('ENG_CAMPAIGN read_start')
    end = stamp('ENG_CAMPAIGN read_end')
    full = stamp('ENG_PROGRESS a=132 b=132')
    opening = stamp('ENG_CAMPAIGN opening')
    if not t0 < select <= start <= release <= read < end <= full <= opening:
        raise ValueError('Invalid loading event order')
    metadata = sp.check_output(['ffprobe','-v','error','-select_streams','v:0',
                                '-show_entries','stream=width,height,avg_frame_rate',
                                '-of','json',str(clip)])
    video = json.loads(metadata)['streams'][0]
    fps = float(Fraction(video['avg_frame_rate']))
    if (video['width'], video['height']) != (640,480) or not 58 < fps < 61:
        raise ValueError('Use the raw 640x480 game capture at NTSC speed')
    # Include both edges. The log is on a wall clock, the encoder uses the
    # emulated clock. Never seek directly to the first expected bar pixel.
    seconds = opening-start
    args = ['ffmpeg','-v','error','-nostdin','-ss',str(max(0,start-t0-1.5)),
            '-i',str(clip),'-t',str(seconds+3),'-an','-sn','-pix_fmt','yuv420p',
            '-f','rawvideo','pipe:1']
    samples = []
    with sp.Popen(args, stdout=sp.PIPE) as decoder:
        while data := decoder.stdout.read(640*480*3//2):
            samples.append(sample(data))
        if decoder.wait():
            raise ValueError('Could not decode game recording')
    return dict(video=clip.name, cdSeconds=round(end-read,4), loadingSeconds=round(opening-select,4),
                **proof(samples, fps, seconds))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('session',type=Path)
    cli.add_argument('--video',type=Path)
    cli.add_argument('--save',action='store_true')
    args = cli.parse_args()
    if args.video is None:
        folder = Path(__file__).resolve().parents[1]/'footage/menu'
        args.video, = folder.glob('*-menu-'+args.session.name+'-*-game-*.mp4')
    report = check(args.video, (args.session/'emulator.log').read_text(errors='replace'))
    encoded = json.dumps(report, indent=2)
    if args.save:
        (args.session/'loading-frame.json').write_text(encoded+'\n',encoding='utf-8')
    print(encoded)
