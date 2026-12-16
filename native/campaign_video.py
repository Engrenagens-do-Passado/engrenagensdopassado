"""Shared campaign movie catalogue and HVID preparation for all launchers."""
import argparse
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys

import gears

LOGOS = (
    ('EpicLogo', 'EPIC.HVD', 'fe9589139999949d1a2b1f8ce4fdd1c33c6652400d711ff2f5211406074e691b'),
    ('MGSLogo', 'MGS.HVD', '839fa0d985317f766554f282610ff77807ef2b52e3dd42a8d2fb1bcb6f2f6b53'),
)
LOGO_MIX = (''.join(f'[0:a:{i}]' for i in range(6)) +
            'amix=inputs=6:duration=longest:weights=1 1 0.7 0.3 0.5 0.5,volume=1.5,alimiter=limit=0.96[m]')


def sources():
    gears.require_game()
    movies = gears.install()/'Wargame/Movies'
    for name, dest, expected in LOGOS:
        source = movies/(name+'.bik')
        if sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError('Unsupported PC movie: '+source.name)
        yield source, dest


def check_duration(source, info):
    """Match the FFmpeg fps filter's nearest whole picture, using the original Bink clock."""
    probe = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                     '-show_entries', 'stream=duration_ts,time_base', '-of', 'json', source])
    stream, = json.loads(probe)['streams']
    seconds = stream['duration_ts'] * Fraction(stream['time_base'])
    frames = int(seconds * Fraction(info['fps_num'], info['fps_den']) + Fraction(1, 2))
    if frames != info['frame_count']:
        raise ValueError(f'HVID duration does not match {source.name}')


@dataclass(frozen=True)
class Movie:
    name: str
    data: bytes
    info: dict

    def receipt(self):
        source, digest = next((src, sha) for src, dest, sha in LOGOS if dest == self.name)
        return dict(name=Path(self.name).stem.lower(), file=self.name,
                    source=source+'.bik', sourceSha256=digest,
                    frames=self.info['frame_count'], fps=self.info['fps_num'],
                    video=self.info['video_codec'], audio=self.info['audio_codec'],
                    bytes=len(self.data), sha256=sha256(self.data).hexdigest())


def prepare(platform, work=None, helworks=None):
    """Return only verified HVID files. Disk-backed sessions can reuse a complete clip."""
    if platform not in ('ps1', 'n64', 'dreamcast', 'gc') or (platform in ('ps1', 'dreamcast') and work is None):
        raise ValueError('Choose ps1 or dreamcast with a working directory, n64 or gc')
    films = list(sources())
    root = Path(helworks or os.environ.get('HELWORKS', 'C:/dev/helworks'))
    tools = root/'helengine/tools/helvideo'
    backend = 'helengine-dc' if platform == 'dreamcast' else 'helengine-n64'
    codecs = root/'helengine-gc/tools' if platform == 'gc' else root/backend/'tools/harness'
    sys.path[:0] = [str(tools), str(codecs)]
    try:
        import hvid_format as hvid
        profile = None
        if platform == 'n64':
            import n64_movie as profile
        elif platform == 'dreamcast':
            import dc_movie as profile
        elif platform == 'gc':
            import gc_movie as profile
        result = []
        for source, name in films:
            path = Path(work)/name if work else None
            info = None
            if path and path.exists():
                data = path.read_bytes()
            elif platform == 'ps1':
                encoder = root/'builds/helengine-ps1/windows/psxavenc/bin/psxavenc.exe'
                subprocess.run([sys.executable,'-B',tools/'helvideo.py','encode',source,path,
                                '--platform','ps1','--audio-mix',LOGO_MIX,'--size','320x240',
                                '--fps','15','--quality','90','--max-sectors','7',
                                '--psxavenc',encoder],check=True,stdout=subprocess.DEVNULL)
                data = path.read_bytes()
            elif platform == 'dreamcast':
                data, info = profile.encode(source, LOGO_MIX, work)
            else:
                data, info = profile.encode(source, LOGO_MIX)
            if info is None:
                info = hvid.verify(BytesIO(data), profile)
            if platform == 'ps1' and (info['width'],info['height'],info['fps_num'],info['fps_den']) != (320,240,15,1):
                raise ValueError(f'Unexpected campaign video profile for {name}')
            check_duration(source, info)
            if path and platform in ('n64','dreamcast','gc') and not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as output:
                    output.write(data)
            result.append(Movie(name, data, info))
        return result
    finally:
        del sys.path[:2]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', choices=('ps1','n64','dreamcast','gc','both'), required=True)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--helworks', type=Path)
    args = parser.parse_args()
    for target in (('ps1','n64') if args.platform == 'both' else (args.platform,)):
        folder = args.work/'hvid'/target
        movies = prepare(target, folder, args.helworks)
        print(json.dumps(dict(platform=target, directory=str(folder),
                              movies=[movie.receipt() for movie in movies]),indent=2))
