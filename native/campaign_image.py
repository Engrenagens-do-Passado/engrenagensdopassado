"""Produce a complete, offline retail PS1 disc using the verified PC installation at build time."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import runpy
import shutil
import struct
import tempfile

import campaign
import gears


@dataclass(frozen=True)
class Member:
    """Read-only input to the Helengine disc writer. No loose game files."""
    name: str
    data: bytes

    def read_bytes(self):
        return self.data


def verify(image, report):
    if (report['sectorMode'] != 'MODE2/2048' or report['sectorBytes'] != 2048
            or len(image)%2048 or len(image) != report['discBytes']
            or sha256(image).hexdigest() != report['discSha256']):
        raise ValueError('Incomplete PS1 image')
    files = {}
    for item in report['files']:
        start = item['firstSector']*2048
        content = image[start:start+item['byteLength']]
        if len(content) != item['byteLength'] or sha256(content).hexdigest() != item['sha256']:
            raise ValueError('Damaged disc member: '+item['name'])
        files[item['name']] = content
    if len(report['files']) != 5 or set(files) != {'BOOT.EXE','ASSETS.BIN','SYSTEM.CNF','EPIC.HVD','MGS.HVD'}:
        raise ValueError('Incomplete PS1 directory')
    boot = files['BOOT.EXE']
    slot = struct.pack('<4sI8x', b'GOW2', gears.TILE_BYTES)
    tile = boot.find(slot)+len(slot)
    if (not boot.startswith(b'PS-X EXE') or struct.unpack_from('<I', boot, 0x30)[0] != 0x801fff00
            or gears.SLOT in boot or boot.count(slot) != 1 or tile+gears.TILE_BYTES > len(boot)
            or boot[tile:tile+2] == b'\0\0' or not files['ASSETS.BIN'].startswith(b'CAM5')
            or not all(files[m].startswith(b'HVID') for m in ('EPIC.HVD', 'MGS.HVD'))
            or b'801FFF00' not in files['SYSTEM.CNF']):
        raise ValueError('Expected an autonomous 2 MiB disc with both movies')


def build(template, work, output, helworks, replay=False, match=None):
    gears.require_game()
    if output.suffix.lower() != '.iso' or not output.name.isascii() or '"' in output.name:
        raise ValueError('Choose an ASCII .iso file name')
    movie_files = [Member(movie.name, movie.data) for movie in campaign.encode(work)]
    tile, data = campaign.campaign_parts(replay, retail=True)
    executable = gears.session_image(template.read_bytes(), tile, False)
    package = runpy.run_path(str(helworks/'helengine-ps1/scripts/pack-scene-module-disc.py'))['package']
    with tempfile.TemporaryDirectory(dir=work, prefix='disc-') as scratch:
        pending = Path(scratch)/output.name
        report = package(Member('BOOT.EXE', executable), Member('ASSETS.BIN', data), movie_files, pending)
        verify(pending.read_bytes(), report)
        if match and report['discSha256'] != json.loads(match.read_text())['discSha256']:
            raise ValueError('The generated disc differs from the recorded session')
        output.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ('.iso', '.cue', '.json'):
            shutil.copyfile(pending.with_suffix(suffix), output.with_suffix(suffix))
        verify(output.read_bytes(), report)
    print('PS1 2 MiB', 'replay' if replay else 'interactive', output, report['discSha256'])
    return report


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--template', type=Path, required=True)
    cli.add_argument('--work', type=Path, required=True)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--helworks', type=Path, default=Path('C:/dev/helworks'))
    cli.add_argument('--replay', action='store_true')
    cli.add_argument('--match', type=Path)
    build(**vars(cli.parse_args()))
