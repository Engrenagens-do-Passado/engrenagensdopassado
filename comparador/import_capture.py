"""Attach a completed game-only MP4 to a target from the Linux capture job."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import NamedTemporaryFile

MEDIA = Path(__file__).resolve().parent.parent / 'media'
HOST = os.environ.get('ENGRENAGENS_BIND', '127.0.0.1') + ':8794'


def api(change=None):
    client = http.client.HTTPConnection(HOST, timeout=10)
    try:
        if change is None:
            client.request('GET', '/api/targets')
        else:
            client.request('POST', '/api/targets', json.dumps(change),
                           {'Origin': 'http://' + HOST, 'Content-Type': 'application/json'})
        res = client.getresponse()
        if res.status != 200:
            raise SystemExit(f'HTTP {res.status}. Confira a revisão do alvo e tente novamente.')
        return json.load(res)
    finally:
        client.close()


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda: src.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def publish(target, video, replace=False, auto_cover=False):
    doc = api()
    row = next((r for r in doc['rows'] if r['id'] == target), None)
    if not row or not target.isalnum():
        raise SystemExit('Alvo desconhecido.')
    if auto_cover:
        if target != 'cover' or video.name != 'dev8.mp4':
            raise SystemExit('A publicação automática exige cover e dev8.mp4.')
        if row['clip'] and not re.fullmatch(r'dev8(?:-[a-f0-9]{16})?\.mp4', row['clip']):
            print('Captura manual de cobertura preservada.')
            return
    if (not video.is_file() or video.suffix.lower() != '.mp4'
            or video.resolve() == (MEDIA/'reference.mp4').resolve()):
        raise SystemExit('Informe o MP4 de uma captura de jogo finalizada.')
    before = video.stat()
    result = subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'stream=codec_name,duration,avg_frame_rate,width,height', '-of', 'json', video])
    streams = json.loads(result)['streams']
    if not streams or streams[0]['codec_name'] != 'h264' or float(streams[0].get('duration', 0)) <= 0:
        raise SystemExit('A captura deve ter vídeo H.264 com duração definida.')
    checksum = digest(video)
    if checksum == '97336a7f358b635b7f4ff5512fc1f642e909397456ccf716dfb8414133305251':
        raise SystemExit('O longplay não é uma captura de PS1.')
    current = MEDIA / row['clip']
    if row['clip'] and current.is_file() and digest(current) == checksum:
        print('Captura já vinculada, ajuste preservado.')
        return
    if row['clip'] and not (replace or auto_cover):
        raise SystemExit('O alvo já tem uma captura. Use --replace para trocar o vínculo.')
    prefix = 'dev8' if auto_cover else target
    dest = MEDIA / f'{prefix}-{checksum[:16]}.mp4'
    if not dest.exists():
        with NamedTemporaryFile(dir=MEDIA, suffix='.part', delete=False) as tmp:
            part = Path(tmp.name)
        try:
            shutil.copyfile(video, part)
            if video.stat().st_mtime_ns != before.st_mtime_ns or digest(part) != checksum:
                raise SystemExit('O vídeo mudou durante a cópia. Aguarde o fim da gravação.')
            os.link(part, dest)
        finally:
            part.unlink(missing_ok=True)
    elif dest.is_symlink() or digest(dest) != checksum:
        raise SystemExit('Conflito no arquivo de destino.')
    api(dict(id=target, action='clip', clip=dest.name, revision=doc['revision'], keepOffset=auto_cover))
    print(f'http://{HOST}/#{target}', dest.name, streams[0])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', help='ID do alvo no endereço, por exemplo cover')
    parser.add_argument('video', type=Path)
    parser.add_argument('--replace', action='store_true')
    parser.add_argument('--auto-cover', action='store_true', help='Atualizar somente o teste técnico de cobertura')
    args = parser.parse_args()
    publish(args.target, args.video, args.replace, args.auto_cover)
