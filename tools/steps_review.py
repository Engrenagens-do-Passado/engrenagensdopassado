"""Produce a machine-readable Steps report without copying media into the build."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'native'))
import gears
import review_profile
import steps_harness as case
import steps_material
from steps_lods import StepsLods


def snapshot(scene, row, overrides=()):
    """Measure one complete S01 composition independently of the signed PS1 payload."""
    choices = row['lods'].copy()
    seen = set()
    for setting in overrides:
        slot, _, name = setting.partition('=')
        if slot in seen or slot not in scene.props or name not in scene.props[slot].names:
            raise ValueError(f'Invalid or repeated S01 LOD override: {setting}')
        choices[slot] = name
        seen.add(slot)
    parts = scene.compose(row, choices)
    digest = sha256()
    for part in parts:
        for _, raw in part.assets():
            digest.update(raw)
    return dict(choices=choices, triangles=sum(p.model.indices.size//3 for p in parts),
                rgbaBytes=sum(t.nbytes for p in parts for t in p.textures.values()),
                sha256=digest.hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runner', type=Path, required=True)
    parser.add_argument('--ps1-log', type=Path, required=True)
    parser.add_argument('--frame', type=int, default=4728)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--lod', nargs='*', default=[], metavar='SLOT=LEVEL')
    args = parser.parse_args()
    gears.require_game()
    mark = case.at_frame(args.frame)
    case.verify_media(ROOT/'footage')
    data = case.inputs()
    result = subprocess.run([str(args.runner), '--trace'], input=data, stdout=subprocess.PIPE, check=True)
    rows = case.verify_trace(result.stdout)
    count = case.verify_ps1(args.ps1_log.read_text(errors='replace'), rows)
    material = steps_material.prepare()
    scene = material.check()
    print(f'{scene} / {count} PS1 samples / {len(rows)} ticks')
    source = StepsLods()
    lods = source.review(rows, mark['tick'])
    selected = rows[mark['tick']]
    snapshots = {'auto': snapshot(source, selected)}
    if args.lod:
        snapshots['forced'] = snapshot(source, selected, args.lod)
    for slot, prop in lods.items():
        summary = ', '.join(f"{name}={cost['triangles']}" for name, cost in prop['levels'].items())
        print(f"S01 {slot} / {prop['mark']['level']} / triangles {summary}")
    for mode, sample in snapshots.items():
        print(f"S01 {mode} / {sample['choices']} / {sample['triangles']} triangles / {sample['rgbaBytes']} B RGBA")
    print(mark, selected)
    profiles = [review_profile.profile('duckstation',100,2)]
    for emulator in ('duckstation','psoxide'):
        profiles.extend(review_profile.profile(emulator,p) for p in (100,800))
    profiles.extend(review_profile.profile(e) for e in ('gopher64','flycast','dolphin'))
    report = dict(scene=scene, frameHz=60, tickHz=30, gameplayFirst=2*gears.HANDOFF_TICK,
                  sourceRanges=case.obs.STEPS_RANGES, mark=mark,
                  reference={cpu:dict(key=k,sha256=h) for cpu,(k,h) in case.REFERENCE.items()},
                  profiles=[dict(**asdict(p),label=p.label) for p in profiles],
                  material={k:dict(size=len(v),sha256=sha256(v).hexdigest()) for k,v in vars(material).items()},
                  lods=lods, s01=snapshots, trace=rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, separators=(',',':')),encoding='utf-8')
    print(args.output)


if __name__ == '__main__':
    main()
