"""Seed the shared timeline once. Rebuild missing stills without resetting edits."""
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent.parent
ref = root / 'media/reference.mp4'
data = root / 'data'
data.mkdir(exist_ok=True)
thumbs = data / 'thumbs'
thumbs.mkdir(exist_ok=True)
state = data / 'targets.json'

def seed():
    probe = subprocess.check_output(['ffprobe','-v','error','-show_chapters',
                                     '-show_format','-of','json',ref])
    meta = json.loads(probe)
    chapters = meta['chapters']
    assert chapters[2]['tags']['title'] == 'Trial By Fire'
    cuts = [
        # First visible Gears title, frame 931 at 30000/1001 fps. Round up
        # to a millisecond so a seek never lands on the last black frame.
        ('title', 31.065, 'Tela de título', 32),
        ('menu', 33.55, 'Menu principal', 35.6),
        ('campaign', 36.25, 'Campanha', 37.4),
        ('newgame', 38.22, 'Novo jogo', 39.5),
        ('difficulty', 40, 'Dificuldade', 41.6),
        ('loading', 42.85, 'Carregamento', 47),
        ('intro', 52.386, 'Primeira cutscene', 102),
        ('control', 109.576, 'Primeiros passos', 119),
        ('cover', 150, 'Movimento e cobertura', 156),
        ('ashes', 162.5, 'Ashes', 188),
    ]
    rows = []
    def add(key, at, title, poster, group):
        rows.append(dict(id=key, start=at, title=title, thumb=key, group=group,
                         poster=poster, clip='dev8.mp4' if key=='cover' else '',
                         offset=0, note=''))
    for key, at, title, poster in cuts:
        add(key, at, title, poster, 'Abertura' if at < 52 else 'Ato 1')
    group = 'Ato 1'
    for i, ch in enumerate(chapters[2:], 2):
        title = ch['tags']['title']
        if title.startswith('Act '):
            act, title = title.split(': ', 1)
            group = 'Ato ' + act[4:]
        if title == 'Credits':
            title = group = 'Créditos'
        at = float(ch['start_time'])
        add('ch'+str(i), at, title, at+min(15, (float(ch['end_time'])-at)/2), group)
    return dict(revision=0, duration=float(meta['format']['duration']), rows=rows)

if not state.exists():
    state.write_text(json.dumps(seed(), ensure_ascii=False, indent=2))
doc = json.loads(state.read_text())
for row in doc['rows']:
    dest = thumbs / (row['thumb'] + '.jpg')
    if not dest.exists():
        subprocess.run(['ffmpeg','-v','error','-nostdin','-ss',str(row['poster']),
                        '-i',ref,'-an','-frames:v','1','-vf','scale=192:108',
                        '-q:v','3',dest], check=True)
print(len(doc['rows']), 'alvos,', len(list(thumbs.glob('*.jpg'))), 'miniaturas')
