"""Check a single interactive PS1 campaign run against its actual disc layout."""
import json
from pathlib import Path
import re
import sys


def check(log, receipt):
    files = {entry['name']: entry for entry in receipt['files']}
    if 'ENG_CAMPAIGN error=' in log or 'HVID_ERROR' in log or 'ENG_MENU_MUSIC restart' in log:
        raise ValueError('CD or audio failure')
    events = iter(log.splitlines())

    def step(pattern):
        for line in events:
            found = re.search(pattern, line)
            if found:
                return float(line.split(']', 1)[0].lstrip('[ ')), found
        raise ValueError('Missing or out of order: '+pattern)

    def extent(name):
        row = files[name]
        return f"lba={row['firstSector']} bytes={row['byteLength']}"+r'\b'

    step('ENG_GEARS ready=1')
    step('ENG_DEV8 ram_banks=4 bank_mib=2')
    for i, (name, frames) in enumerate((('EPIC.HVD', 90), ('MGS.HVD', 132))):
        step('HVID_OPEN '+re.escape(name)+';1 '+extent(name))
        step('HVID_PLAY 320x240 fps=15/1 frame=0 ')
        step(f'ENG_CAMPAIGN film={i} .* displayed={frames} dropped=0 underruns=0')
    step('ENG_CAMPAIGN assets '+extent('ASSETS.BIN'))
    step('ENG_MENU_MUSIC start .* underruns=0')
    step('ENG_MENU ready=1')
    for page in [1, 2, 11, 12, 13]:
        step(f'ENG_MENU page={page} ')
    loading, selection = step(r'ENG_MENU loading difficulty=(\d+) ')
    step('ENG_MENU_MUSIC handoff .* underruns=0')
    step('ENG_INTRO ready=1')
    step('ENG_AUDIO ready=1')
    step('ENG_CAMPAIGN opening .* difficulty='+selection[1])
    opening, _ = step('ENG_STEPS start')
    for i in range(11):
        step(f'ENG_AUDIO line={i} ')
    playing, _ = step('ENG_STEPS handoff tick=1643 .* dropped=0')
    step('ENG_AUDIO handoff lines=11 ')
    # Check live motion, not just the arrival of the handoff marker.
    poses = [tuple(map(int, m.groups())) for line in events
             if (m := re.search(r'ENG_WALK seq=\d+ x=(-?\d+) z=(-?\d+) .* yaw=(-?\d+) ', line))]
    if len({p[:2] for p in poses}) < 2 or len({p[2] for p in poses}) < 2:
        raise ValueError('Missing walking or camera input')
    return dict(disc=receipt['discSha256'], difficulty=int(selection[1]),
                loading_s=round(opening-loading, 3), opening_s=round(playing-opening, 3),
                poses=len(poses))


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    print(json.dumps(check((folder/'emulator.log').read_text(errors='replace'),
                           json.loads((folder/'disc.json').read_text())), indent=2))
