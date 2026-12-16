"""Keep immutable game recordings on Linux, in the project and on the mounted Drive."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

REMOTE = 'dev/helprojs/engrenagens/footage'
DRIVE = Path('G:/My Drive/Engrenagens/footage')
BUILD = 'dev/helworks/builds/helengine-ps1/engrenagens'
# The comparator's working copy lives on a different disk from the media shares.
MEDIA = (('S', Path('/mnt/media_8tb_1')), ('T', Path('/mnt/media_8tb_3')))


def historical_copy(root, entries):
    for label, volume in MEDIA:
        if not os.path.ismount(volume) or not (volume/'videos').is_dir():
            continue
        folder = volume/'videos'/'Engrenagens'/'footage'
        try:
            for sha, name in entries.items():
                preserve(root/name, folder/name, sha)
            return label
        except (ValueError, OSError) as exc:
            print(f'Incomplete {label}: {exc}', file=sys.stderr)
            # Never mask a mismatch on the main archive by switching disks.
            return None
    return None


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''):
            h.update(data)
    return h.hexdigest()


def preserve(source, target, checksum):
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with source.open('rb') as src, target.open('xb') as dst:
            shutil.copyfileobj(src,dst,1024*1024)
    if target.is_symlink() or digest(target)!=checksum:
        raise ValueError(f'Archive mismatch: {target}')


def inventory(session=None):
    root = Path.home()/REMOTE
    build = Path.home()/BUILD
    # Scan only the dedicated game outputs, never the longplay or unpacked resources.
    sources = [('gamecube',Path.home()/'dev/helworks/builds/helengine-gc/engrenagens'),
               ('n64',Path.home()/'dev/helworks/builds/helengine-n64/engrenagens'),
               ('dc',Path.home()/'dev/helworks/builds/helengine-dc/engrenagens'),
               ('retail',build),('dev8',build/'dev8'),('menu',build/'menu'),
               ('marcus',build/'marcus'),('lancer',build/'lancer'),('preview',build/'preview'),
               ('intro',build/'intro'),
               ('wretch',build/'wretch'),
               ('walk',build/'walk'),('walk',build/'room'),('walk',build/'dom'),('walk',build/'s02'),
               ('walk',build/'oxide32'),('walk',build/'oxide32-steps'),('walk',build/'oxide32-steps1x'),
               ('walk',build/'oxide32-stream'),
               ('walk',build/'oxide32-compact'),('walk',build/'oxide32-compact1x'),
               ('walk',build/'oxide32-compact-stream'),('walk',build/'oxide32-compact1x-stream'),
               ('obs',build/'obs'),('obs',build/'obs100'),('obs',build/'obs1x'),
               ('obs',build/'cross'),('obs',build/'cross1x'),
               ('obs',build/'steps'),('obs',build/'steps1x'),
               ('obs',build/'door'),('obs',build/'door1x'),
               ('obs',build/'stepsaudio'),('obs',build/'stepsaudio1x'),
               ('cuts',build/'comparador/media')]
    # The PS1 runner gives each take its own immutable file names. A new
    # session can be verified on every volume without rereading every other
    # platform's archive. With no selection, keep the full integrity audit.
    if session:
        sources = [('menu', build/'menu')]
    entries = {}
    pattern = 'menu/*-menu-'+session+'-*' if session else '*/*'
    for path in sorted(root.glob(pattern)):
        if path.is_file() and not path.is_symlink() and path.suffix in ('.mp4','.png'):
            entries[digest(path)] = path.relative_to(root).as_posix()
    for profile,folder in sources:
        if not folder.is_dir():
            continue
        # Each isolated Linux capture holds this directory exclusively until
        # ffmpeg closes all outputs. Its own postflight picks up the new take.
        if sys.platform=='linux':
            import fcntl
            lock=os.open(folder,os.O_RDONLY)
            try:
                fcntl.flock(lock,fcntl.LOCK_SH|fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(lock)
                continue
        for p in sorted(folder.iterdir()):
            if session and not p.name.startswith(session+'-'):
                continue
            if not p.is_file() or p.is_symlink() or p.suffix not in ('.mp4','.png'):
                continue
            if profile=='cuts' and not re.fullmatch(
                    r'(?:dev8|(?:[a-z0-9]+|menu-ps1)-[0-9a-f]{12,16})\.mp4',p.name):
                continue
            if not re.fullmatch(r'[A-Za-z0-9_-]+',p.stem):
                continue
            # A power loss can leave an empty capture. Keep it out of the
            # library so poster generation cannot block the next recording.
            if p.stat().st_size == 0:
                print(f'Skipping empty capture: {p}', file=sys.stderr)
                continue
            sha = digest(p)
            if sha in entries:
                continue
            when = datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).strftime('%Y%m%d-%H%M%SZ')
            raw = p.name=='test.mp4' or (profile=='gamecube' and p.stem.startswith('capture-'))
            group = 'stills' if p.suffix=='.png' else 'raw' if raw else profile
            desc = profile if p.stem==profile or (profile=='lancer' and p.stem=='marcus') else profile+'-'+p.stem
            name = f'{group}/{when}-{desc}-{sha[:12]}{p.suffix}'
            preserve(p,root/name,sha)
            entries[sha] = name
        if sys.platform=='linux':
            os.close(lock)
    # Keep all attempts even if a broken MP4 cannot provide a poster.
    media = historical_copy(root, entries)
    posters = root/'thumbs'
    posters.mkdir(parents=True,exist_ok=True)
    for name in entries.values():
        if name.endswith('.mp4'):
            # Preserve failed Dolphin attempts even when no video track reached the muxer.
            if name.startswith('raw/') and 'Z-gamecube-capture-' in name:
                continue
            still = posters/(Path(name).stem+'.jpg')
            if not still.exists():
                subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-ss','0.3','-i',str(root/name),
                                '-frames:v','1','-vf','scale=160:-2','-q:v','4',str(still)],check=False)
    print(json.dumps(dict(entries=entries, media=media)))


def sync(session=None):
    root = Path(__file__).resolve().parents[1]/'footage'
    # Inventory runs via stdin on Linux. Only the local sync needs the SSH target.
    sys.path.insert(0, str(root.parent/'native'))
    from review_host import ssh_host
    host = ssh_host()
    ssh = ['ssh','-T','-o','BatchMode=yes',host]
    command = 'python3 -B - --inventory'
    if session:
        if not re.fullmatch(r'(?:continuous-)?(?:retail-)?campaign-\d{8}-\d{6}-\d{3}', session):
            raise ValueError('Unknown campaign session')
        command += ' --session '+session
    result = subprocess.run(ssh+[command],input=Path(__file__).read_bytes(),
                            stdout=subprocess.PIPE,check=True)
    report = json.loads(result.stdout)
    entries, media = report['entries'], report['media']
    if session and not entries:
        raise ValueError('No archived files for '+session)
    uploaded = 0
    drive_ok = DRIVE.parent.parent.is_dir()
    for sha,name in entries.items():
        if not re.fullmatch(r'[a-z0-9]+/[A-Za-z0-9_-]+\.(mp4|png)',name) or not re.fullmatch(r'[0-9a-f]{64}',sha):
            raise ValueError('Unexpected archive path or digest')
        local = root/name
        local.parent.mkdir(parents=True,exist_ok=True)
        if not local.exists():
            subprocess.run(['scp','-q','-o','BatchMode=yes',f'{host}:{REMOTE}/{name}',str(local)],check=True)
        if local.is_symlink() or digest(local)!=sha:
            raise ValueError(f'Local recording mismatch: {local}')
        if drive_ok:
            try:
                preserve(local,DRIVE/name,sha)
                uploaded += 1
            except (OSError,ValueError) as exc:
                print(exc,file=sys.stderr)
                drive_ok = False
    videos = sum(x.endswith('.mp4') for x in entries.values())
    print(f'Footage: {videos} MP4, {len(entries)-videos} PNG. SHA-256 OK: '
          f'Linux {len(entries)}, PC {len(entries)}, Drive {uploaded}, '
          f'{media or "S/T"}: {len(entries) if media else "pending"}.')
    if not media:
        raise SystemExit('Historical media copy incomplete. Keep all sources and retry tools/footage.py.')
    if not drive_ok:
        raise SystemExit(f'Google Drive unavailable or incomplete. Retry tools/footage.py with {DRIVE} mounted.')


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--inventory',action='store_true')
    cli.add_argument('--session',help='Verify only the recordings of this unique PS1 campaign session')
    opts=cli.parse_args()
    if opts.session and not re.fullmatch(r'(?:continuous-)?(?:retail-)?campaign-\d{8}-\d{6}-\d{3}', opts.session):
        cli.error('Invalid PS1 campaign session')
    (inventory if opts.inventory else sync)(opts.session)
