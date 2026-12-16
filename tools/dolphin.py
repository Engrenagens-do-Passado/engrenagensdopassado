"""Linux side of the GameCube launcher. The profile and the live disc stay in RAM."""
from contextlib import contextmanager, nullcontext
import ctypes as c
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time


KEYBOARD = """[GCPad1]
Device = XInput2/0/Virtual core pointer
Buttons/A = space
Buttons/B = B
Buttons/X = X
Buttons/Y = F
Buttons/Z = Shift_L
Buttons/Start = Return
Main Stick/Up = W
Main Stick/Down = S
Main Stick/Left = A
Main Stick/Right = D
C-Stick/Up = I
C-Stick/Down = K
C-Stick/Left = J
C-Stick/Right = L
Triggers/L = Q
Triggers/R = E
D-Pad/Up = Up
"""


def setup(profile, isolated, video=False):
    config = profile / 'Config'
    config.mkdir(parents=True)
    existing = Path.home() / 'dev/helworks/emus/dolphin/profile/Config/GCPadNew.ini'
    if not isolated and existing.is_file():
        shutil.copyfile(existing, config / 'GCPadNew.ini')
    else:
        (config / 'GCPadNew.ini').write_text(KEYBOARD)
    (config / 'Dolphin.ini').write_text(
        '[Interface]\nOnScreenDisplayMessages = False\nConfirmStop = False\n'
        '[Core]\nSIDevice0 = 6\nSlotA = 255\nSlotB = 255\nOverclockEnable = False\n'
        + ('[DSP]\nBackend = Cubeb\n' if video else '[DSP]\nBackend = No Audio Output\n' if isolated else ''))
    if isolated:
        (config / 'Logger.ini').write_text(
            '[Options]\nWriteToConsole = True\nVerbosity = 4\n'
            '[Logs]\nOSREPORT = True\nOSREPORT_HLE = True\nBOOT = True\n')


@contextmanager
def audio_output():
    """Route only this process to a virtual sink. The node disappears with its owner."""
    name = f'engrenagens-gc-{os.getpid()}'
    properties = ('{ factory.name=support.null-audio-sink node.name=' + name +
                  ' media.class=Audio/Sink node.virtual=true priority.session=1 audio.position=[ FL FR ] }')
    with subprocess.Popen(['pw-cli', '-m', 'create-node', 'adapter', properties],
                          stdout=subprocess.DEVNULL) as owner:
        try:
            for _ in range(30):
                nodes = json.loads(subprocess.check_output(['pw-dump']))
                if any(n['type'].endswith(':Node') and n['info']['props'].get('node.name') == name for n in nodes):
                    yield name
                    return
                time.sleep(.1)
            raise RuntimeError('Failed to create the private Dolphin audio output')
        finally:
            owner.terminate()


@contextmanager
def record_game(sink, x11, display, campaign=False):
    """Keep a complete, uniquely named take in the Linux game archive's input directory."""
    windows = subprocess.check_output(['xwininfo', '-root', '-tree'], text=True)
    window = re.search(r'(0x[0-9a-f]+) "Dolphin [^\n]* 640x480[+-]', windows)
    if not window or 'xvfb-run.' not in os.environ.get('XAUTHORITY', ''):
        raise RuntimeError('Expected an isolated 640x480 Dolphin window')
    # Without a window manager Dolphin starts at (-1,-1). XGetImage requires
    # the entire game window to lie inside the Xvfb framebuffer.
    x11.XMoveWindow.argtypes = [c.c_void_p, c.c_ulong, c.c_int, c.c_int]
    x11.XSync.argtypes = [c.c_void_p, c.c_int]
    x11.XMoveWindow(display, int(window[1], 16), 0, 0)
    x11.XSync(display, 0)
    directory = Path.home() / 'dev/helworks/builds/helengine-gc/engrenagens'
    directory.mkdir(parents=True, exist_ok=True)
    lock = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Only a verified recording receives the name used by the live preview.
        session = time.time_ns()
        path = directory / f'capture-{session}.mp4'
        profile = 'campaign' if campaign else 'bastiao'
        reviewed = directory / f'{profile}-{session}.mp4'
        if reviewed.exists():
            raise FileExistsError(reviewed)
        # The private Pulse monitor led the first Dolphin scanout by about
        # two fields on the campaign calibration take. Delay only this profile.
        audio_filter = 'aresample=async=1:first_pts=0'
        if campaign:
            audio_filter += ',adelay=32:all=1'
        command = ['ffmpeg', '-n', '-xerror', '-loglevel', 'error', '-abort_on', 'empty_output_stream',
                   '-thread_queue_size', '256', '-f', 'x11grab', '-window_id', window[1],
                   '-draw_mouse', '0', '-framerate', '60', '-video_size', '640x480', '-i', os.environ['DISPLAY'],
                   '-thread_queue_size', '256', '-f', 'pulse', '-i', sink + '.monitor',
                   '-vf', 'setsar=1' if campaign else sys.argv[3], '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p',
                   '-r', '60', '-af', audio_filter, '-c:a', 'aac', '-b:a', '192k',
                   '-movflags', '+faststart', str(path)]
        started = time.monotonic()
        with subprocess.Popen(command, stdin=subprocess.PIPE) as recorder:
            try:
                time.sleep(1.7)
                if recorder.poll() is not None:
                    raise RuntimeError('Unable to start the GameCube recording')
                yield started, reviewed
            finally:
                if recorder.poll() is None:
                    recorder.communicate(b'q', timeout=20)
        if recorder.returncode:
            raise RuntimeError(f'FFmpeg failed with status {recorder.returncode}')
        output = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries',
                                         'stream=codec_type,duration', '-of', 'json', str(path)])
        streams = {s['codec_type']: float(s.get('duration', 0)) for s in json.loads(output)['streams']}
        if min(streams.get('audio', 0), streams.get('video', 0)) < 15 or abs(streams['audio'] - streams['video']) > .5:
            raise RuntimeError(f'Incomplete GameCube recording: {streams}')
        path.rename(reviewed)
        print('Dolphin recording:', reviewed)
    finally:
        os.close(lock)


def exercise_pad(sink, campaign=None):
    """Verify the title, playing and pause states on the smoke test's private X server."""
    x11 = c.CDLL('libX11.so.6')
    test = c.CDLL('libXtst.so.6')
    x11.XOpenDisplay.restype = c.c_void_p
    x11.XKeysymToKeycode.argtypes = [c.c_void_p, c.c_ulong]
    x11.XFlush.argtypes = x11.XCloseDisplay.argtypes = [c.c_void_p]
    x11.XDefaultRootWindow.argtypes = [c.c_void_p]
    x11.XDefaultRootWindow.restype = c.c_ulong
    x11.XGetImage.argtypes = [c.c_void_p, c.c_ulong, c.c_int, c.c_int, c.c_uint, c.c_uint, c.c_ulong, c.c_int]
    x11.XGetImage.restype = c.c_void_p
    x11.XGetPixel.argtypes = [c.c_void_p, c.c_int, c.c_int]
    x11.XGetPixel.restype = c.c_ulong
    x11.XDestroyImage.argtypes = [c.c_void_p]
    test.XTestFakeKeyEvent.argtypes = [c.c_void_p, c.c_uint, c.c_int, c.c_ulong]
    display = x11.XOpenDisplay(None)
    if not display:
        raise RuntimeError('Unable to reach the private X server')
    try:
        root = x11.XDefaultRootWindow(display)

        def expect_bar(name, x, y, rgb):
            # Query one point on the title stripe or health bar. No frames are recorded.
            deadline = time.monotonic() + 2
            while True:
                point = x11.XGetImage(display, root, x, y, 1, 1, 0xffffff, 2)
                if not point:
                    raise RuntimeError('Cannot read the HUD color on Xvfb')
                try:
                    value = x11.XGetPixel(point, 0, 0)
                finally:
                    x11.XDestroyImage(point)
                if all(abs((value >> shift & 255) - channel) <= 15 for shift, channel in zip((16, 8, 0), rgb)):
                    return
                if time.monotonic() >= deadline:
                    raise RuntimeError(f'{name}: expected {rgb} at ({x},{y}), found #{value:06x}')
                time.sleep(.05)

        def tap(*keys, held=None, duration=.4):
            for down in (1, 0):
                for key in keys:
                    code = x11.XKeysymToKeycode(display, key)
                    if not code or not test.XTestFakeKeyEvent(display, code, down, 0):
                        raise RuntimeError('Failed to send game input on Xvfb')
                x11.XFlush(display)
                time.sleep(duration if down else .4)
                if down and held:
                    expect_bar(*held)

        if campaign=='menu':
            for _ in range(5):
                tap(ord(' '))
            return
        if campaign=='game':
            tap(ord(' '),ord('x'),duration=.8)
            return

        title = (320, 151, (255, 170, 57))
        health = (108, 62, (98, 238, 252))
        expect_bar('title', *title)
        with record_game(sink, x11, display) if sink else nullcontext():
            tap(0xff0d)
            # A released Start must not make the pad appear disconnected and pause the game.
            expect_bar('battle', *health)
            tap(ord('w'), duration=.8 if sink else .4)
            if sink:
                tap(0x20)
            tap(ord('q'), ord('e'), held=('heat', 376, 62, (255, 170, 57)), duration=.9 if sink else .4)
            if sink:
                tap(ord('x'))
                tap(ord('d'), duration=.9)
                tap(ord('q'), ord('e'), duration=1.2)
                tap(ord('b'))
                tap(ord('d'), duration=1.1)
                tap(ord('w'), 0xffe1, duration=1.7)
                tap(ord('j'), duration=.36)
                tap(ord('q'), ord('e'), duration=.85)
                tap(ord('w'), duration=1.2)
            tap(0xff0d)
            expect_bar('pause', *title)
            tap(0xff0d)
            expect_bar('resume', *health)
            if sink:
                time.sleep(1.2)
    finally:
        x11.XCloseDisplay(display)


def campaign_run(process, log, sink, mode):
    """Observe the private Dolphin log. Bind captures to the same window and sound sink."""
    deadline = time.monotonic()+420
    recorded = mode=='campaign-video'
    context = nullcontext()
    if recorded:
        while time.monotonic()<deadline and process.poll() is None:
            status = log.read_text(errors='replace')
            if 'ENG_READY' in status:
                break
            if 'ENG_FAIL' in status or 'ENG_LOCKED' in status:
                raise RuntimeError(status[-1000:])
            time.sleep(.04)
        else:
            raise RuntimeError('Dolphin failed before the first frame')
        x11 = c.CDLL('libX11.so.6')
        x11.XOpenDisplay.restype = c.c_void_p
        display = x11.XOpenDisplay(None)
        if not display:
            raise RuntimeError('No private display')
        context = record_game(sink,x11,display,campaign=True)
    marks = []
    cursor = 0
    menu = game = False
    try:
        with context as capture:
            if recorded:
                start,path = capture
            while time.monotonic()<deadline and process.poll() is None:
                time.sleep(.012 if recorded else .08)
                with log.open('rb') as source:
                    source.seek(cursor)
                    raw = source.read()
                size = raw.rfind(b'\n')+1
                cursor += size
                for line in raw[:size].decode(errors='replace').splitlines():
                    if 'ENG_' not in line:
                        continue
                    line = line[line.index('ENG_'):]
                    print(line,flush=True)
                    if line.startswith('ENG_LOCKED') and mode=='campaign-locked':
                        return
                    if line.startswith(('ENG_FAIL','ENG_LOCKED')):
                        raise RuntimeError(line)
                    if mode=='campaign-pad':
                        if 'ENG_PAD phase=1 ' in line and not menu:
                            menu=True
                            exercise_pad(None,'menu')
                        if 'ENG_PAD phase=3 actions=3 ' in line:
                            return
                        if 'ENG_PAD phase=3 ' in line and not game:
                            game=True
                            exercise_pad(None,'game')
                    if recorded and line.startswith('ENG_CLIP frame='):
                        marks.append([int(line.split('=')[1]),round(time.monotonic()-start,5)])
                    if line.startswith('ENG_PROBE end '):
                        if recorded:
                            time.sleep(.4)
                        break
                else:
                    continue
                break
            else:
                raise RuntimeError('Campaign timed out or Dolphin exited: '+log.read_text(errors='replace')[-1200:])
        if recorded:
            report=dict(port='gc',file=path.name,clock=marks)
            with path.with_suffix('.json').open('x') as f:
                json.dump(report,f)
            print('ENG_MOVIE '+json.dumps(report),flush=True)
    finally:
        if recorded:
            x11.XCloseDisplay.argtypes=[c.c_void_p]
            x11.XCloseDisplay(display)


def run(profile, disc, isolated, sink=None):
    runtime = Path.home() / '.local/share/helengine/linux-runtime/usr'
    system = runtime / 'share/games'
    env = os.environ.copy()
    env['LD_LIBRARY_PATH'] = f'{runtime}/lib/x86_64-linux-gnu:{runtime}/lib'
    env['XDG_CACHE_HOME'] = str(profile / 'cache')
    if isolated:
        if 'xvfb-run.' not in env.get('XAUTHORITY', ''):
            raise RuntimeError('Smoke test requires a private Xvfb')
        env['LIBGL_ALWAYS_SOFTWARE'] = '1'
        if sink:
            env.update(PULSE_SINK=sink, SDL_AUDIODRIVER='pulseaudio')
        else:
            env['SDL_AUDIODRIVER'] = 'dummy'
    else:
        desktop = subprocess.check_output(['systemctl', '--user', 'show-environment'], text=True)
        env.update(line.split('=', 1) for line in desktop.splitlines()
                   if line.startswith(('DISPLAY=', 'XAUTHORITY=', 'XDG_RUNTIME_DIR=', 'PULSE_SERVER=')))
    # Same private system data overlay as helworks/emus/dolphin/launch.sh.
    command = ['bwrap', '--die-with-parent', '--bind', '/', '/', '--overlay-src', '/usr/share',
               '--tmp-overlay', '/usr/share', '--ro-bind', str(system), '/usr/share/games',
               '--', str(runtime / 'games/dolphin-emu-nogui'), '-u', str(profile),
               '--platform=x11', '-v', 'OGL', '-e', str(disc)]
    if not isolated:
        subprocess.run(command, env=env, check=True)
        return
    log = profile / 'boot.log'
    movie=CampaignMovie('gc',env,sys.argv[3]) if sys.argv[1]=='movie' else None
    with log.open('wb') as trace, subprocess.Popen(
            command, env=env, stdout=trace, stderr=subprocess.STDOUT, start_new_session=True) as process:
        try:
            if sys.argv[1].startswith('campaign-'):
                return campaign_run(process,log,sink,sys.argv[1])
            replay = disc.suffix == '.dol'
            pad=disc.name=='pad.dol'
            deadline = time.monotonic() + (240 if replay else 45)
            started = None
            while process.poll() is None and time.monotonic() < deadline:
                time.sleep(.04 if movie else .25)
                output = log.read_text(errors='replace')
                if movie:movie.read(output)
                if any(token in output for token in (' threw', '[GC] Failed to', 'Unknown instruction', 'An error occurred')):
                    break
                if pad:
                    if 'ENG_PAD phase=3 actions=3 tick=1643' in output:
                        for status in output.splitlines():
                            if 'ENG_PAD phase=' in status:
                                print(status[status.index('ENG_PAD phase='):])
                        return
                    if 'ENG_PAD phase=3 ' in output:
                        exercise_pad(None,'game')
                    elif 'ENG_PAD phase=1 ' in output and 'ENG_PAD phase=2 ' not in output:
                        exercise_pad(None,'menu')
                    continue
                if replay:
                    for line in output.splitlines():
                        if 'ENG_PROBE end ' in line and ' ok=' in line:
                            for status in output.splitlines():
                                if 'ENG_ACTIONS mask=' in status:
                                    print(status[status.index('ENG_ACTIONS mask='):])
                                if 'ENG_FLOW opening=' in status:
                                    print(status[status.index('ENG_FLOW opening='):])
                            print(line[line.index('ENG_PROBE end '):])
                            return
                    continue
                if '[GC] Packaged startup scene id: BastiaoGC' in output and '[GC] First draw completed.' in output:
                    if started is None:
                        started = time.monotonic()
                        time.sleep(1)
                        exercise_pad(sink)
                    elif time.monotonic() - started >= 8 and process.poll() is None:
                        print('Dolphin: BastiaoGC, title, battle, heat, pause and resume verified, no runtime error for 8 s.')
                        return
            print(log.read_text(errors='replace')[-1800:], file=sys.stderr)
            raise RuntimeError(f'Dolphin boot or input test failed (exit {process.poll()})')
        finally:
            if movie:
                try:movie.close()
                except Exception:
                    if process.poll() is None:os.killpg(process.pid,signal.SIGTERM)
                    raise
            # bwrap and Dolphin share this private group. Terminating only bwrap leaves the guest alive.
            try:
                os.killpg(process.pid, signal.SIGTERM)
                time.sleep(.5)
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def main():
    video = sys.argv[1] in ('video','campaign-video')
    isolated = sys.argv[1] not in ('play','play-dol','campaign-play')
    size = int(sys.argv[2])
    with tempfile.TemporaryDirectory(dir='/dev/shm', prefix='engrenagens-gc-') as session:
        profile = Path(session) / 'profile'
        disc = Path(session) / ('pad.dol' if sys.argv[1]=='pad' else
                                'replay.dol' if sys.argv[1] in ('replay','play-dol','movie') else 'game.gcm')
        with disc.open('xb') as out:
            while size:
                chunk = sys.stdin.buffer.read(min(size, 1024 * 1024))
                if not chunk:
                    raise ValueError('Incomplete GameCube session')
                out.write(chunk)
                size -= len(chunk)
        setup(profile, isolated, video)
        with audio_output() if video else nullcontext() as sink:
            run(profile, disc, isolated, sink)


if __name__ == '__main__':
    main()
