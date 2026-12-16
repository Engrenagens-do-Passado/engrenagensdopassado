"""Trusted LAN review server. No arbitrary file serving, uploads or command execution."""
import argparse
import hashlib
import json
import math
import re
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

APP = Path(__file__).resolve().parent
ROOT = APP.parent
FOOTAGE = Path.home()/'dev/helprojs/engrenagens/footage'
TAKE = re.compile(r'(?:dev8|retail|marcus|intro|wretch|lancer|walk|menu|raw|cuts|preview|obs|dc|gamecube|n64)/\d{8}-\d{6}Z-[A-Za-z0-9_-]+-[a-f0-9]{12}\.mp4')
STATE = ROOT / 'data/targets.json'
LOCK = threading.Lock()


def library():
    items = []
    notes = FOOTAGE/'diagnostics.txt'
    diagnostics = set(notes.read_text(encoding='utf-8').splitlines()) if notes.is_file() else set()
    for path in FOOTAGE.glob('*/*.mp4'):
        key = path.relative_to(FOOTAGE).as_posix()
        if TAKE.fullmatch(key) and not path.parent.is_symlink() and path.is_file() and not path.is_symlink():
            thumb = FOOTAGE/'thumbs'/(path.stem+'.jpg')
            # The initial N64 motion experiments never rendered the reference scene.
            experiment=key.startswith('n64/') and re.search(r'Z-n64-steps-(?:raw|v1|render)-',key)
            item=dict(key=key, size=path.stat().st_size, thumb=thumb.is_file(),
                      diagnostic=key in diagnostics or bool(experiment))
            if key.startswith(('obs/','menu/','n64/','dc/','gamecube/')):
                metrics=ROOT/'data'/('metrics-'+path.stem[-12:]+'.json')
                if metrics.is_file() and not metrics.is_symlink():
                    try:
                        item['metrics']=json.loads(metrics.read_text(encoding='ascii'))
                    except (OSError,ValueError):
                        # The next poll retries if a LAN transfer is still in progress.
                        pass
            items.append(item)
    return sorted(items,key=lambda item:item['key'].split('/')[1],reverse=True)


def clip_versions():
    # Detect an atomic replacement even when the name and byte count are unchanged.
    versions = {}
    for path in sorted((ROOT/'media').glob('*.mp4')):
        if path.name == 'reference.mp4' or path.is_symlink() or not path.is_file():
            continue
        try:
            info = path.stat()
        except FileNotFoundError:
            continue
        versions[path.name] = f'{info.st_mtime_ns:x}-{info.st_size:x}-{info.st_ino:x}'
    return versions


def update(doc, change):
    rows = doc['rows']
    i = next(n for n, row in enumerate(rows) if row['id'] == change['id'])
    row = rows[i]
    end = rows[i+1]['start'] if i+1 < len(rows) else doc['duration']
    action = change['action']
    if action in ('split', 'edit'):
        title = change['title'].strip()
        if not 0 < len(title) <= 100:
            raise ValueError
        at = round(float(change['start']), 3)
        if action == 'split':
            if not row['start']+.1 <= at <= end-.1 or len(rows) >= 5000:
                raise ValueError
            child = dict(row, id=uuid.uuid4().hex, title=title, start=at,
                         note='', offset=0, clip='', poster=at)
            rows.insert(i+1, child)
            row = child
        else:
            until = round(float(change['end']), 3)
            if (not at+.1 <= until or not math.isfinite(at+until)
                    or (at != row['start'] if i == 0 else at < rows[i-1]['start']+.1)
                    or (until != end if i+1 == len(rows) else
                        until > (rows[i+2]['start'] if i+2<len(rows) else doc['duration'])-.1)):
                raise ValueError
            row.update(title=title, start=at)
            if i+1 < len(rows):
                rows[i+1]['start'] = until
    elif action == 'clip':
        if change['clip'] != '' and change['clip'] not in clip_versions():
            raise ValueError
        row.update(clip=change['clip'], offset=row['offset'] if change.get('keepOffset') is True else 0)
    elif action == 'offset':
        n = round(float(change['offset']), 3)
        if not -86400 <= n <= 86400:
            raise ValueError
        row['offset'] = n
    elif action == 'note':
        if not isinstance(change['note'], str) or len(change['note']) > 3000:
            raise ValueError
        row['note'] = change['note']
    else:
        raise ValueError
    doc['revision'] += 1
    return row['id']


class Review(BaseHTTPRequestHandler):
    timeout = 30

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; "
                         "object-src 'none'; base-uri 'none'; media-src 'self' blob:")
        self.send_header('Cache-Control', 'no-cache')
        super().end_headers()

    def reply(self, doc):
        versions = clip_versions()
        self.json_response(dict(doc, clips=list(versions), clipVersions=versions))

    def json_response(self, doc):
        data = json.dumps(doc).encode()
        tag = '"' + hashlib.sha256(data).hexdigest() + '"'
        if self.command in ('GET', 'HEAD') and self.headers.get('If-None-Match') == tag:
            self.send_response(304)
            self.send_header('ETag', tag)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header('ETag', tag)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    def do_POST(self):
        origin = 'http://%s:%s' % self.server.server_address
        if (self.path != '/api/targets' or self.headers.get('Origin') != origin
                or self.headers.get('Host') != origin[7:]
                or self.headers.get_content_type() != 'application/json'):
            return self.send_error(403)
        try:
            size = int(self.headers['Content-Length'])
            if not 0 < size <= 32768:
                return self.send_error(413)
            change = json.loads(self.rfile.read(size))
            with LOCK:
                doc = json.loads(STATE.read_text(encoding='utf-8'))
                if change['revision'] != doc['revision']:
                    return self.send_error(409)
                key = update(doc, change)
                tmp = STATE.with_suffix('.tmp')
                tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding='utf-8')
                tmp.replace(STATE)
            self.reply(dict(doc, selected=key))
        except (ValueError, TypeError, KeyError, AttributeError, StopIteration, OverflowError):
            self.send_error(400)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        url = unquote(urlsplit(self.path).path)
        if url == '/api/targets':
            return self.reply(json.loads(STATE.read_text(encoding='utf-8')))
        if url == '/api/footage':
            return self.json_response(library())
        if url == '/api/motion':
            routes=json.loads((APP/'motion.json').read_text(encoding='utf-8'))
            for track in ('obs','passage','steps','door'):
                session=ROOT/'data'/(track+'.json')
                if not session.is_file() or session.is_symlink():
                    continue
                profile=json.loads(session.read_text(encoding='utf-8'))
                key=profile['video']
                if key.startswith('obs/') and TAKE.fullmatch(key) and (FOOTAGE/key).is_file():
                    routes[track]=profile
            return self.json_response(routes)
        if url.startswith('/footage/') and TAKE.fullmatch(url[9:]):
            path, mime = FOOTAGE/url[9:], 'video/mp4'
        elif url.startswith('/poster/') and TAKE.fullmatch(url[8:]):
            path, mime = FOOTAGE/'thumbs'/(Path(url).stem+'.jpg'), 'image/jpeg'
        elif url in ('/favicon.ico', '/icon.svg'):
            path, mime = APP/'icon.svg', 'image/svg+xml'
        elif url in ('/logos/ps1.svg','/logos/n64.svg','/logos/dc.svg','/logos/gc.svg'):
            path, mime = ROOT/'media'/url[1:], 'image/svg+xml'
        elif url in ('/', '/app.js', '/style.css'):
            path = APP / (url[1:] or 'index.html')
            mime = {'/':'text/html','/app.js':'text/javascript','/style.css':'text/css'}[url]
            mime += '; charset=utf-8'
        elif re.fullmatch(r'/thumbs/[a-z0-9]+\.jpg', url):
            path, mime = ROOT/'data'/url[1:], 'image/jpeg'
        elif url == '/media/reference.mp4' or (url.startswith('/media/') and url[7:] in clip_versions()):
            path, mime = ROOT/url[1:], 'video/mp4'
        else:
            return self.send_error(404)
        if not path.is_file() or path.is_symlink() or path.parent.is_symlink():
            return self.send_error(404)
        size = path.stat().st_size
        start, last = 0, size-1
        partial = self.headers.get('Range')
        if partial:
            match = re.fullmatch(r'bytes=(\d{0,18})-(\d{0,18})', partial)
            if match and any(match.groups()):
                left, right = match.groups()
                if left:
                    start = int(left)
                    if right:
                        last = min(last, int(right))
                else:
                    start = max(0, size-int(right))
            else:
                start = size
            if start > last:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.end_headers()
                return
        self.send_response(206 if partial else 200)
        self.send_header('Content-Type', mime)
        self.send_header('Accept-Ranges', 'bytes')
        if partial:
            self.send_header('Content-Range', f'bytes {start}-{last}/{size}')
        remaining = last-start+1
        self.send_header('Content-Length', str(remaining))
        self.end_headers()
        if self.command == 'HEAD':
            return
        try:
            with path.open('rb') as src:
                src.seek(start)
                while remaining:
                    block = src.read(min(256*1024, remaining))
                    if not block:
                        break
                    self.wfile.write(block)
                    remaining -= len(block)
        except (ConnectionError, TimeoutError):
            pass


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8794)
    args = parser.parse_args()
    ThreadingHTTPServer((args.host, args.port), Review).serve_forever()
