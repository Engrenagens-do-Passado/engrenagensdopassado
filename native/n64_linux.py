"""Run Gopher64 on a private X server. Only the explicit video mode records it."""
import fcntl
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
import time

EMULATOR = Path.home() / 'dev/helworks/emus/gopher64/gopher64-linux-x86_64'


class Take:
    def __init__(self, env, segment):
        self.env = env
        self.segment = segment
        self.folder = Path.home()/'dev/helworks/builds/helengine-n64/engrenagens'
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lock = os.open(self.folder, os.O_RDONLY)
        fcntl.flock(self.lock, fcntl.LOCK_EX)
        self.audio = os.memfd_create('engrenagens-audio')
        self.pcm = f'/proc/{os.getpid()}/fd/{self.audio}'
        env.update(SDL_AUDIO_DRIVER='disk', SDL_AUDIODRIVER='disk',
                   SDL_AUDIO_DISK_OUTPUT_FILE=f'/proc/self/fd/{self.audio}',
                   SDL_AUDIO_FORMAT='S16LE', SDL_AUDIO_FREQUENCY='48000', SDL_AUDIO_CHANNELS='2')
        self.encoder = None
        self.rate = None

    def start(self):
        info = subprocess.check_output(['xwininfo','-root','-tree'], env=self.env).decode()
        windows = re.findall(r'^\s*(0x[0-9a-fA-F]+).*?\s(\d+)x(\d+)\+', info, re.M)
        if not windows:
            raise RuntimeError('Missing isolated emulator window')
        ident, w, h = max(windows, key=lambda a: int(a[1])*int(a[2]))
        if int(w)<320 or int(h)<240:
            raise RuntimeError('Invalid game window size')
        self.stamp = time.time_ns()
        self.raw = self.folder/f'{self.segment}-raw-{self.stamp}.mp4'
        self.begin = time.monotonic()
        self.offset = os.fstat(self.audio).st_size
        self.encoder = subprocess.Popen(['ffmpeg','-v','error','-n','-f','x11grab','-framerate','30',
            '-window_id',ident,'-i',self.env['DISPLAY'],'-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2',
            '-c:v','libx264','-threads','4','-preset','veryfast','-crf','13','-pix_fmt','yuv420p',
            str(self.raw)],stdin=subprocess.PIPE, env=self.env)
        print('ENG_WINDOW', w, h, self.offset, flush=True)

    def close(self):
        if not self.encoder:
            return
        duration = time.monotonic()-self.begin
        self.encoder.communicate(b'q')
        if self.encoder.returncode:
            raise RuntimeError('Opening capture failed')
        amount = os.fstat(self.audio).st_size-self.offset
        print('ENG_TAKE', self.raw.name, duration, amount, flush=True)
        if amount <= 0:
            raise RuntimeError('No isolated audio captured')
        rate = round(amount/4/duration)
        if not self.rate or abs(rate-self.rate)>self.rate*.15:
            raise RuntimeError(f'Unexpected SDL sample rate {rate}')
        video = self.folder/f'{self.segment}-{self.stamp}.mp4'
        subprocess.run(['ffmpeg','-v','error','-nostdin','-n','-i',str(self.raw),
            '-f','s16le','-ar',str(self.rate),'-ac','2','-skip_initial_bytes',str(self.offset),'-i',self.pcm,
            '-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','160k',
            '-af','apad','-shortest','-movflags','+faststart',str(video)],check=True)
        print('ENG_VIDEO',video.name,flush=True)
        os.close(self.audio)
        os.close(self.lock)


def read_probe(proc, mode, take=None):
    target = b'ENG_N64 blocked' if mode == 'locked' else b'ENG_PROBE end '
    if mode=='opening':
        target=b'ENG_SEGMENT end='
    if mode=='studios':
        target=b'ENG_STUDIOS end'
    trigger=b'ENG_STUDIOS start' if mode=='studios' else b'ENG_SEGMENT start='
    deadline = time.monotonic() + (180 if mode=='opening' else 45)
    with selectors.DefaultSelector() as events:
        events.register(proc.stdout, selectors.EVENT_READ)
        pending = b''
        while time.monotonic() < deadline:
            if not events.select(1):
                continue
            chunk = os.read(proc.stdout.fileno(), 8192)
            if not chunk:
                break
            pending += chunk
            while b'\n' in pending:
                line, pending = pending.split(b'\n', 1)
                if take:
                    audio = re.search(rb'format=S16LE channels=2 freq=(\d+)',line)
                    if audio:
                        take.rate=int(audio[1])
                if b'ENG_' in line:
                    print(line.decode(errors='replace'), flush=True)
                    if take and trigger in line:
                        take.start()
                    if take and mode=='studios' and b'ENG_MOVIE start=1 ' in line:
                        print('ENG_SECOND',time.monotonic()-take.begin,flush=True)
                elif not line.startswith((b'[INFO]', b'[WARN]')):
                    print(line.decode(errors='replace'), file=sys.stderr)
                if target in line:
                    return
                if b'ENG_FAIL' in line or b'ASSERTION FAILED' in line:
                    raise RuntimeError(line.decode(errors='replace'))
    raise RuntimeError(f'Gopher64 did not report {target!r}, exit={proc.poll()}')


def run():
    command = [
        'bwrap', '--die-with-parent', '--ro-bind', '/', '/', '--dev-bind', '/dev', '/dev',
        '--proc', '/proc', '--tmpfs', '/dev/shm', '--ro-bind-data', '0', '/dev/shm/Engrenagens.z64',
        '--chdir', '/dev/shm', '--setenv', 'HOME', '/dev/shm', '--setenv', 'TMPDIR', '/dev/shm',
        '--', str(EMULATOR), '--disable-expansion-pak', 'true', '/dev/shm/Engrenagens.z64'
    ]
    env = os.environ.copy()
    for key in ('XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME', 'WAYLAND_DISPLAY'):
        env.pop(key, None)
    with subprocess.Popen(['Xvfb', '-displayfd', '1', '-screen', '0', '800x600x24',
                           '-nolisten', 'tcp', '-noreset'], stdout=subprocess.PIPE,
                          stdin=subprocess.DEVNULL, stderr=subprocess.PIPE) as server:
        try:
            number = server.stdout.readline().strip()
            if not number.isdigit():
                raise RuntimeError(server.stderr.read().decode(errors='replace') or 'Xvfb failed')
            env.update(DISPLAY=':' + number.decode(), SDL_VIDEO_DRIVER='x11', SDL_VIDEODRIVER='x11',
                       SDL_AUDIODRIVER='dummy', SDL_AUDIO_DRIVER='dummy')
            mode={'video':'opening','studios-video':'studios'}.get(sys.argv[1],sys.argv[1])
            take=Take(env,mode) if sys.argv[1] in ('video','studios-video') else None
            with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  pass_fds=(take.audio,) if take else ()) as proc:
                try:
                    read_probe(proc, mode, take)
                finally:
                    proc.terminate()
                    if take:
                        take.close()
        finally:
            server.terminate()


if __name__ == '__main__':
    run()
