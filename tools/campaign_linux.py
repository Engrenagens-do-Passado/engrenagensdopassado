"""Boot an ephemeral campaign disc on a private Xvfb, recording DuckStation only."""
import ctypes as ct
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import struct
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import time

import gears
from review_profile import profile

if 'xvfb-run.' not in os.environ.get('XAUTHORITY', ''):
    raise RuntimeError('Use xvfb-run on a private display')
base = Path.cwd()
emu = Path.home()/'dev/helworks/emus'
clock = 1 if '--cpu100' in sys.argv else 8
retail = '--retail' in sys.argv
if retail and clock != 1:
    raise ValueError('Retail PS1 requires stock CPU')
hardware = profile('duckstation', clock*100, 2 if retail else 8)
print('ENG_BUILD', hardware.emulator, hardware.label, flush=True)


def disc(root):
    if '--image' in sys.argv:
        # Accept only the complete, already authored CD for this test. Neither
        # a launcher slot nor the original installation exists on the guest.
        manifest = json.loads(Path('disc.json').read_text())
        size = manifest['discBytes']
        if not 2048 < size <= 32*1024*1024 or size%2048 or manifest['sectorMode']!='MODE2/2048':
            raise ValueError('Invalid exported data track')
        data = sys.stdin.buffer.read(size+1)
        if len(data)!=size or sha256(data).hexdigest()!=manifest['discSha256']:
            raise ValueError('Exported disc does not match the receipt')
        (root/'game.iso').write_bytes(data)
        cue = root/'game.cue'
        cue.write_text('FILE "game.iso" BINARY\n  TRACK 01 MODE2/2048\n    INDEX 01 00:00:00\n')
        print('ENG_DISC direct=1 sha256='+manifest['discSha256'], flush=True)
        return cue
    lengths = struct.unpack('<4I', sys.stdin.buffer.read(16))
    if lengths[0] != gears.TILE_BYTES or not all(0 < n <= 10*1024**2 for n in lengths):
        raise ValueError('Invalid campaign session')
    files = [root/name for name in ('boot.exe', 'ASSETS.BIN', 'EPIC.HVD', 'MGS.HVD')]
    for path, n in zip(files, lengths):
        data = sys.stdin.buffer.read(n)
        if len(data) != n:
            raise ValueError('Truncated campaign session')
        if path == files[0]:
            data = gears.session_image(Path('template.exe').read_bytes(), data, False)
        path.write_bytes(data)
    if sys.stdin.buffer.read(1):
        raise ValueError('Unexpected data after campaign')
    package = runpy.run_path('pack-scene-module-disc.py')['package']
    receipt = package(files[0], files[1], files[2:], root/'game.bin')
    Path('disc.json').write_text(json.dumps(receipt, indent=2))
    return root/'game.cue'


def settings(root):
    # Keep the entire portable instance and all generated game data in tmpfs.
    # Only the unmodified public application is shared with other profiles.
    shutil.copytree(emu/'duckstation/app', root/'app', symlinks=True)
    cfg = root/'app/usr/bin'
    (cfg/'portable.txt').touch()
    (cfg/'settings.ini').write_text(f"""[Main]
SettingsVersion = 3
SetupWizardIncomplete = false
ConfirmPowerOff = false
PauseOnFocusLoss = false
SaveStateOnExit = false
EnableDiscordPresence = false
EmulationSpeed = 1.0

[AutoUpdater]
CheckAtStartup = false

[BIOS]
SearchDirectory = {emu}/firmware/ps1
PathNTSCU = openbios.bin
PathNTSCJ = openbios.bin
PathPAL = openbios.bin
TTYLogging = true

[Console]
Enable8MBRAM = {str(not retail).lower()}

[CPU]
OverclockEnable = {str(clock != 1).lower()}
OverclockNumerator = {clock}
OverclockDenominator = 1

[CDROM]
LoadImageToRAM = false
ReadSpeedup = 1
SeekSpeedup = 1

[GPU]
Renderer = Software

[Display]
ShowOSDMessages = false
ShowFPS = false
ShowSpeed = false
ShowResolution = false
AspectRatio = 4:3
CropMode = Overscan

[Audio]
Backend = SDL

[Logging]
LogToConsole = true
LogLevel = Info

[ControllerPorts]
ControllerSettingsInitialized = true

[Pad1]
Type = {'DigitalController' if '--digital' in sys.argv else 'AnalogController'}
ForceAnalogOnReset = false
Analog = Keyboard/G
LUp = Keyboard/W
LDown = Keyboard/S
LLeft = Keyboard/A
LRight = Keyboard/D
RLeft = Keyboard/Q
RRight = Keyboard/E
RUp = Keyboard/U
RDown = Keyboard/I
L3 = Keyboard/V
R3 = Keyboard/F
Start = Keyboard/Return
Up = Keyboard/Up
Down = Keyboard/Down
Left = Keyboard/Left
Right = Keyboard/Right
Select = Keyboard/Tab
Cross = Keyboard/X
Circle = Keyboard/C
Triangle = Keyboard/T
Square = Keyboard/Z
L1 = Keyboard/H
R1 = Keyboard/R
L2 = Keyboard/J
R2 = Keyboard/K
[MediaCapture]
Backend = FFmpeg
VideoContainer = mp4
VideoCodec = libopenh264
VideoBitrate = 16000
VideoAutoSize = false
VideoWidth = 640
VideoHeight = 480
AudioCodec = aac
AudioBitrate = 192
[Folders]
Videos = {base}
[Hotkeys]
ToggleMediaCapture = Keyboard/F8
""")
    shutil.copyfile(cfg/'settings.ini', 'settings.ini')
    return dict(os.environ, SDL_AUDIO_DRIVER='dummy', PULSE_SERVER='unix:'+str(root/'no-sound'),
                XDG_DATA_HOME=str(root/'data'), XDG_CONFIG_HOME=str(root/'config'),
                XDG_CACHE_HOME=str(root/'cache'), QT_QPA_PLATFORM='xcb', LIBGL_ALWAYS_SOFTWARE='1')


x = ct.CDLL('libX11.so.6')
xt = ct.CDLL('libXtst.so.6')
x.XOpenDisplay.restype = ct.c_void_p
display = ct.c_void_p(x.XOpenDisplay(None))
if not display.value:
    raise RuntimeError('Private display unavailable')


def key(name, state):
    code = x.XKeysymToKeycode(display, x.XStringToKeysym(name.encode()))
    xt.XTestFakeKeyEvent(display, code, state, 0)
    x.XFlush(display)


def hold(name, seconds=.17):
    key(name, 1)
    time.sleep(seconds)
    key(name, 0)


def wait_for(marker, timeout=30):
    deadline = time.monotonic()+timeout
    while time.monotonic() < deadline:
        log = Path('emulator.log').read_text(errors='replace')
        if 'ENG_CAMPAIGN error=' in log or 'Bastiao: invalid' in log or proc.poll() is not None:
            raise RuntimeError('Campaign stopped, see emulator.log')
        if marker in log:
            print('ENG_TEST', round(time.monotonic()-start, 3), marker, flush=True)
            return log
        time.sleep(.08)
    raise TimeoutError(marker)


def focus():
    for _ in range(100):
        tree = sp.check_output(['xwininfo', '-root', '-tree'], text=True)
        match = re.search(r'(0x[0-9a-f]+) "[^"]+".*?640x480\+0\+0', tree)
        if match:
            # X can list the window before DuckStation has mapped it. Focusing
            # an unmapped Xvfb window aborts the session with BadMatch.
            status = sp.run(['xwininfo', '-id', match[1]], text=True, capture_output=True)
            if status.returncode or 'IsViewable' not in status.stdout:
                time.sleep(.05)
                continue
            window = int(match[1], 16)
            x.XRaiseWindow(display, window)
            x.XSetInputFocus(display, window, 1, 0)
            x.XSync(display, 0)
            return window
        time.sleep(.05)
    raise RuntimeError('Missing game window on Xvfb\n'+tree)


def begin_recording():
    global recording
    hold('F8',.06)
    for _ in range(60):
        if any(base.glob('*.mp4')):
            recording=True
            return
        time.sleep(.05)
    raise RuntimeError('No DuckStation MP4')


def test():
    log = wait_for('ENG_GEARS ready=1')
    log = wait_for('ENG_RETAIL ram_bytes=2097152' if retail else 'ENG_DEV8 ram_banks=4 bank_mib=2')
    expected_clock = ('CPU clock speed is set to 800% (8 / 1)' in log if clock == 8
                      else 'CPU clock speed is set to' not in log)
    if ('8MB RAM is enabled' in log) == retail or not expected_clock:
        raise RuntimeError('Unexpected CPU or RAM')
    if not retail:
        hold('g')
    if '--play' in sys.argv:
        from walk_window import show
        show(window, key, proc)
        return
    wait_for('ENG_CAMPAIGN film=0', 20)
    wait_for('ENG_CAMPAIGN film=1', 20)
    wait_for('ENG_MENU ready=1')
    if '--loop' in sys.argv:
        wait_for('ENG_MENU_MUSIC loop_queued', 160)
    time.sleep(2)
    for button, marker in [('Return', 'page=1 '), ('x', 'page=2 '), ('x', 'page=11 '),
                           ('x', 'page=12 '), ('Down', 'card=1 '), ('x', 'loading difficulty=1 ')]:
        hold(button)
        wait_for('ENG_MENU '+marker, 6)
        if '--studios' in sys.argv and button=='Return':
            # Keep a few frames beyond the first menu frame for the switch.
            time.sleep(.4)
            return
        if '--replay' in sys.argv and button=='Return':
            # One recording, from the first navigable menu to the last input.
            begin_recording()
        time.sleep(1.45)
    wait_for('ENG_CAMPAIGN opening', 60)
    log=wait_for('ENG_STEPS start', 12)
    if retail and ('ENG_PAD opening analog='+('0' if '--digital' in sys.argv else '1')) not in log:
        raise RuntimeError('Unexpected controller mode for opening')
    wait_for('ENG_STEPS handoff tick=1643', 115)
    if '--replay' in sys.argv:
        log=wait_for('ENG_OBS end hud=',160)
        if 'ticks=2064 hash=3346998816 dropped=0' not in log or 'task=1 open=1' not in log:
            raise RuntimeError('Incomplete continuous input replay')
        time.sleep(.4)
        return
    time.sleep(1)
    hold('w', 3)
    hold('e', .8)
    time.sleep(2)


def finish():
    hold('F8', .07)
    for _ in range(80):
        clips = list(base.glob('*.mp4'))
        if len(clips) == 1:
            info = sp.run(['ffprobe', '-v', 'quiet', '-show_entries', 'stream=codec_type,duration',
                           '-of', 'json', clips[0]], capture_output=True, text=True)
            if info.returncode == 0:
                break
        time.sleep(.1)
    else:
        raise RuntimeError('Capture was not finalized')
    durations = {s['codec_type']:float(s['duration']) for s in json.loads(info.stdout)['streams']}
    if abs(durations['audio']-durations['video']) > .15:
        raise ValueError('Truncated SPU recording')
    print('ENG_CAPTURE', durations, flush=True)
    clips[0].rename('game.mp4')
    sp.run(['ffmpeg', '-nostdin', '-v', 'error', '-n', '-i', 'game.mp4', '-vf', hardware.filter(),
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-c:a', 'copy',
            '-movflags', '+faststart', 'review.mp4'], check=True)


with TemporaryDirectory(dir='/dev/shm', prefix='engrenagens-') as session, open('emulator.log', 'w') as log:
    root = Path(session)
    cue = disc(root)
    env = settings(root)
    start = time.monotonic()
    proc = sp.Popen([root/'app/AppRun', '-batch', '-nogui', '-fullscreen', '-fastboot', cue],
                    env=env, stdout=log, stderr=sp.STDOUT)
    recording = False
    try:
        window = focus()
        if not {'--play','--probe','--replay'}.intersection(sys.argv):
            # Record only the game, starting before the first MDEC frame.
            wait_for('HVID_OPEN EPIC.HVD;1', 40)
            begin_recording()
        test()
    finally:
        try:
            if recording and proc.poll() is None:
                finish()
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except sp.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            for index, clip in enumerate(sorted(base.glob('*.mp4'))):
                os.link(clip, base.parent/f'{base.name}-{index}-{clip.stem}.mp4')
