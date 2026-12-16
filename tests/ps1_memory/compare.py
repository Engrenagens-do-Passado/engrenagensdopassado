"""Compare the deterministic 600-position builds, never the changing HUD."""
import re
from pathlib import Path
import sys


def read_log(path):
    data = Path(path).read_bytes()
    text = data.decode('utf-16' if data.startswith(b'\xff\xfe') else 'utf-8')
    frames = re.findall(r'ENG_CHECK tick=(\d+) fnv=([0-9a-f]{8})', text)
    if [int(i) for i, _ in frames] != list(range(1, 601)):
        raise ValueError(f'{path} does not have 600 consecutive scanouts')
    result = re.search(r'HALL_DONE frames=(\d+).* pcm_fnv=(\w+) samples=450560 dropped=0', text)
    if not result or not re.search(r'ENG_TOUR end hud=1 peak=\d+ dropped=0', text):
        raise ValueError(f'Incomplete tour in {path}')
    return [v for _, v in frames], result[2], int(result[1])


def compare(before, after):
    first, a, ticks1 = read_log(before)
    second, b, ticks2 = read_log(after)
    if a != b:
        raise ValueError(f'PCM mismatch {a} vs {b}')
    for i, (x, y) in enumerate(zip(first, second), 1):
        if x != y:
            raise ValueError(f'First different scanout at position {i}')
    print(f'MEM_MATCH frames=600 pcm_samples=450560 reference_fields={ticks1} candidate_fields={ticks2}')


if __name__ == '__main__':
    compare(*sys.argv[1:])
