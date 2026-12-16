"""Run only inside our private xvfb-run display."""
import ctypes as ct, time, os, subprocess as sp, sys, re
from gears import payload_size, session_image, OBS_TICKS, OBS_BYTES
if "xvfb-run." not in os.environ.get("XAUTHORITY",""):
    raise RuntimeError("Use a private xvfb-run display for game capture")
dev8="--dev8" in sys.argv
menu="--menu" in sys.argv
marcus="--marcus" in sys.argv
walk="--walk" in sys.argv
sprint="--run" in sys.argv
play="--play" in sys.argv
match_inputs="--match" in sys.argv
obs="--obs" in sys.argv
obs_names=('clean',) if '--clean-only' in sys.argv else ('replay','clean')
if play and not (walk and marcus and dev8 and '--video' in sys.argv):
    raise RuntimeError('Play requires the PS1 walking profile')
game="dev8" if dev8 else "bastiao"
from pathlib import Path
from tempfile import TemporaryDirectory
base=Path.cwd()
home=Path.home()
emu=home/'dev/helworks/emus'
import shutil
if not (base/'app').exists():
    shutil.copytree(emu/'duckstation/app',base/'app',symlinks=True)
cfg=base/'app/usr/bin'
(cfg/'portable.txt').touch()
for folder in ['config','data','cache']: (base/folder).mkdir(exist_ok=True)
cfg.mkdir(parents=True,exist_ok=True)
(cfg/'settings.ini').write_text(f"""[Main]
SettingsVersion = 3
SetupWizardIncomplete = false
ConfirmPowerOff = false
PauseOnFocusLoss = false
SaveStateOnExit = false
EnableDiscordPresence = false

[AutoUpdater]
CheckAtStartup = false

[BIOS]
SearchDirectory = {emu}/firmware/ps1
PathNTSCU = openbios.bin
PathNTSCJ = openbios.bin
PathPAL = openbios.bin
TTYLogging = true

[Console]
Enable8MBRAM = {str(dev8).lower()}

[CPU]
OverclockEnable = {str(dev8).lower()}
OverclockNumerator = {4 if dev8 else 1}
OverclockDenominator = 1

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
Backend = {'SDL' if '--video' in sys.argv else 'Null'}

[Logging]
LogToConsole = true
LogLevel = Info

[ControllerPorts]
ControllerSettingsInitialized = true

[Pad1]
Type = AnalogController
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
""")
if play:
    # DuckStation supports multiple bindings for each half-axis.
    with (cfg/'settings.ini').open('a') as bindings:
        bindings.write("""LLeft = SDL-0/-LeftX
LRight = SDL-0/+LeftX
LUp = SDL-0/-LeftY
LDown = SDL-0/+LeftY
RLeft = SDL-0/-RightX
RRight = SDL-0/+RightX
RUp = SDL-0/-RightY
RDown = SDL-0/+RightY
Cross = SDL-0/A
Square = SDL-0/X
L3 = SDL-0/LeftStick
Start = SDL-0/Start
""")
env=dict(os.environ,SDL_AUDIO_DRIVER='disk',SDL_DISKAUDIOFILE=str(base/'game.raw'),SDL_AUDIO_DISK_OUTPUT_FILE=str(base/'game.raw'),PULSE_SERVER='unix:'+str(base/'no-sound'),ALSA_CONFIG_PATH=str(base/'asound.conf'),XDG_DATA_HOME=str(base/'data'),XDG_CONFIG_HOME=str(base/'config'),XDG_CACHE_HOME=str(base/'cache'),QT_QPA_PLATFORM='xcb',LIBGL_ALWAYS_SOFTWARE='1')
(base/'asound.conf').write_text('pcm.!default { type null }')
lvp=Path('/usr/share/vulkan/icd.d/lvp_icd.json')
if lvp.exists():
    env.update(VK_DRIVER_FILES=str(lvp),VK_ICD_FILENAMES=str(lvp))
x=ct.CDLL('libX11.so.6')
xt=ct.CDLL('libXtst.so.6')
x.XOpenDisplay.restype=ct.c_void_p
display=ct.c_void_p(x.XOpenDisplay(None))
def key(name,state):
    code=x.XKeysymToKeycode(display,x.XStringToKeysym(name.encode()))
    xt.XTestFakeKeyEvent(display,code,state,0)
    x.XFlush(display)
def snap(name):
    sp.run(['ffmpeg','-loglevel','error','-y','-f','x11grab','-draw_mouse','0','-window_id',str(window),'-video_size','640x480','-i',os.environ['DISPLAY'],'-frames:v','1',name+'.png'],check=True)
with TemporaryDirectory(dir='/dev/shm',prefix='engrenagens-') as session, open('emulator.log','w') as log:
    # Assemble only in tmpfs. Never launch the template or reuse a previous session.
    exe=Path(session)/(game+'.exe')
    layers=sys.stdin.buffer.read(payload_size(menu,marcus,obs)+1)
    exe.write_bytes(session_image((base/exe.name).read_bytes(),layers,menu,marcus,obs))
    proc=sp.Popen([str(base/'app/AppRun'),'-batch','-nogui','-fullscreen','-fastboot',str(exe)],env=env,stdout=log,stderr=log)
    try:
        if dev8:
            for _ in range(100):
                runtime=Path('emulator.log').read_text(errors='replace')
                if proc.poll() is not None or 'ENG_DEV8 ram_banks=0' in runtime:
                    raise RuntimeError('PS1 exited or expanded memory is mirrored')
                if ('ENG_DEV8 ram_banks=4 bank_mib=2' in runtime and '8MB RAM is enabled' in runtime
                        and 'ENG_GEARS ready=1' in runtime
                        and (not marcus or 'ENG_MARCUS ready=1' in runtime)
                        and (not menu or 'ENG_MENU ready=1' in runtime)
                        and 'CPU clock speed is set to 400% (4 / 1)' in runtime):
                    break
                time.sleep(.2)
            else:
                raise RuntimeError('Missing CPU or RAM confirmation from DuckStation')
        else:
            time.sleep(4)
            if 'ENG_GEARS ready=1' not in Path('emulator.log').read_text(errors='replace'):
                raise RuntimeError('Gears of War PC data not loaded')
        sp.run(['xwininfo','-root','-tree'],stdout=open('windows.txt','w'))
        import re
        match=re.search(r'(0x[0-9a-f]+) "'+game+r'"',Path('windows.txt').read_text())
        if not match: raise RuntimeError('Game window not found')
        window=int(match[1],16)
        x.XRaiseWindow(display,window)
        x.XSetInputFocus(display,window,1,0)
        x.XWarpPointer(display,0,window,0,0,0,0,639,479)
        x.XSync(display,0)
        time.sleep(.3)
        def hold(buttons,seconds):
            for b in buttons:key(b,1)
            time.sleep(seconds)
            for b in buttons:key(b,0)
        hold('g',.17)
        time.sleep(1.45 if dev8 else .35)
        # Warnings can outlive normal OSD messages. Wait outside the recording.
        log_text=Path('emulator.log').read_text(errors='replace')
        if 'OSD [UnsafeCfgWarn]' in log_text:
            time.sleep(11)
        if walk and 'ENG_WALK ready=1' not in log_text:
            raise RuntimeError('Rebuild the PS1 template with -Walk')
        if match_inputs and 'ENG_MATCH ready=1' not in log_text:
            raise RuntimeError('Missing analog reference. Rebuild with -Walk.')
        if obs and 'ENG_OBS ready=1' not in log_text:
            raise RuntimeError('Rebuild with -Obs')
        if marcus and not walk:
            snap('model')
        if '--video' in sys.argv:
            offset=(base/'game.raw').stat().st_size/(44100*4)
            video=sp.Popen(['ffmpeg','-loglevel','error','-y','-f','x11grab','-framerate','60' if dev8 else '30',
                '-draw_mouse','0','-window_id',str(window),'-video_size','640x480','-i',os.environ['DISPLAY'],
                '-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-preset','ultrafast','-crf','15',
                '-movflags','+faststart','test.mp4'],stdin=sp.PIPE)
            try:
                if play:
                    from walk_window import show
                    show(window,key,proc)
                elif obs:
                    time.sleep(.65)
                    for index,name in enumerate(obs_names):
                        hold('zt' if name=='clean' else 't',.18)
                        start=time.monotonic()
                        while True:
                            status=Path('emulator.log').read_text(errors='replace')
                            if status.count('ENG_OBS end hud=')>index:break
                            if proc.poll() is not None or time.monotonic()-start>140 or 'Abort at ' in status:
                                raise RuntimeError('Incomplete OBS playback')
                            if time.monotonic()-start>7 and status.count('ENG_OBS tick=0 ')<=index:
                                raise RuntimeError('OBS session did not start')
                            time.sleep(.3)
                        time.sleep(.9)
                elif match_inputs:
                    time.sleep(.6)
                    for button in ('t','x','zt','x'):
                        hold(button,.15)
                        time.sleep(21.75)
                elif walk:
                    start=time.monotonic()
                    def at(seconds):
                        time.sleep(max(0,start+seconds-time.monotonic()))
                    # Only the emulated pad drives the game. Include continuous
                    # changes of direction, diagonal input and a complete stop.
                    route=[(.85,'w'),(3.25,''),(3.95,'s'),(5.9,''),(6.45,'a'),
                           (8.15,'d'),(11.55,'a'),(13.25,'aw'),(14.8,'wd'),
                           (16.35,'ds'),(17.9,'as'),(19.45,'')]
                    if sprint:
                        # X alone, walk, hold, release, turn the camera, run on
                        # a diagonal, then return to idle with X still held.
                        route=[(.25,'x'),(.90,'w'),(2.0,'wx'),(3.55,'w'),
                               (4.65,'we'),(5.50,'w'),(5.85,'wx'),(7.15,'wax'),
                               (7.85,'wx'),(8.35,'w'),(9.1,'dx'),(10.2,'x'),(11.1,'')]
                    period=12.5 if sprint else 21.6
                    for base_time in (0,period):
                        held=set()
                        for when,buttons in route:
                            at(base_time+when)
                            for k in held-set(buttons):key(k,0)
                            for k in set(buttons)-held:key(k,1)
                            held=set(buttons)
                        if not base_time:
                            at(period-.6)
                            hold('zv',.14)
                    at(period*2-.6)
                elif marcus:
                    start=time.monotonic()
                    def until(seconds):
                        time.sleep(max(0,start+seconds-time.monotonic()))
                    # First pass includes counters, second pass is clean for editing.
                    until(.6)
                    hold('t',.15)
                    for k in range(1,7):
                        until(k*3.2)
                        hold('x',.15)
                    until(22.4)
                    hold('zv',.16)
                    until(22.8)
                    hold('x',.16)
                    until(23.4)
                    hold('t',.16)
                    for k in range(1,7):
                        until(22.8+k*4.0)
                        hold('x',.16)
                    until(51.1)
                elif menu:
                    start=time.monotonic()
                    # Reference starts at frame 931. Time the confirmations to
                    # the first flare, not to the following change of heading.
                    events=[
                        (2.65,'Return'),(4.47,'Down'),(4.86,'Up'),(5.39,'x'),(7.32,'x'),(8.99,'x'),
                        (10.59,'Down'),(11.22,'s'),(11.56,'s'),(11.80,'s'),(12.10,'x'),
                        # Let loading finish, walk and return to main.
                        (21.95,'w'),(23.1,'Return'),(23.7,'c'),
                        # Exercise the disabled save entries, back, cancel
                        # loading with Circle and skip the retry with Start.
                        (24.32,'x'),(24.88,'x'),(25.43,'s'),(25.74,'x'),(26.05,'Up'),
                        (26.42,'x'),(26.95,'c'),(27.40,'x'),(27.97,'Up'),
                        (28.36,'x'),(29.02,'c'),(29.5,'x'),(30.05,'Return'),
                        (30.64,'Return'),(31.16,'c'),
                        # Check all four settings pages as well.
                        (31.7,'Up'),(32.35,'x'),(33.9,'x'),(34.5,'d'),(35.05,'c'),
                        (35.55,'s'),(36,'x'),(36.65,'d'),(37.3,'c'),
                        (37.75,'s'),(38.15,'x'),(38.80,'a'),(39.45,'c'),
                        (39.9,'s'),(40.35,'s'),(40.8,'x'),(41.5,'d'),
                        (42,'s'),(42.5,'x'),(43.4,'c'),(44,'c')]
                    for when,button in events:
                        time.sleep(max(0,start+when-time.monotonic()))
                        hold([button],.75 if button=='w' else .14)
                    time.sleep(1.2)
                elif dev8:
                    time.sleep(1)
                    hold('w',.85)
                    hold('x',.18)
                    time.sleep(.55)
                    hold('d',.35)
                    hold('j',.95)
                    hold('f',.18)
                    hold('jq',.24)
                    hold('j',.62)
                    hold('e',.13)
                    time.sleep(.65)
                    hold('c',.16)
                    hold('a',1.23)
                    hold('wv',.74)
                    hold('w',.35)
                    hold('e',.29)
                    hold('ju',.23)
                    hold('ji',.39)
                    hold('h',.14)
                    time.sleep(.65)
                    hold(['Return'],.2)
                    time.sleep(.75)
                    hold(['Return'],.2)
                    time.sleep(1.1)
                else:
                    time.sleep(1.4)
                    hold(['Return'],.14);time.sleep(.42)
                    hold('w',.77);hold('x',.14);time.sleep(.58)
                    hold('e',.16);hold('jk',1.06);time.sleep(.4)
                    hold('q',.39);hold('jk',1.28);time.sleep(.55)
                    hold('e',.23);hold('c',.14)
                    hold('d',.81);hold('w',.96);hold('a',.76)
                    hold('x',.14);time.sleep(1)
                    snap('dente')
                    time.sleep(3.7)
                    snap('giro')
                    hold('f',.18);hold('ju',.19);hold('ji',.34);hold('h',.1);hold('c',.15)
                    hold('de',.32);hold('wv',.78);hold('ji',.15);hold('h',.09)
                    time.sleep(.55)
                    hold(['Return'],.15);time.sleep(.55)
                    snap('pausa')
                    time.sleep(.6)
            finally:
                video.communicate(input=b'q',timeout=10)
        elif '--preview' in sys.argv:
            # Wait for DuckStation's development RAM and clock warning to expire.
            time.sleep(12)
            snap('preview')
            hold(['Return'],.2)
            time.sleep(.65)
            snap('entrada')
        elif dev8:
            hold('w',.86)
            hold('x',.17)
            time.sleep(.65)
            snap('cobertura')
            hold('j',.55)
            hold('f',.15)
            hold('c',.15)
            hold('d',.85)
            hold('wv',.6)
            time.sleep(.55)
            snap('movimento')
        else:
            snap('titulo')
            hold(['Return'],.16);time.sleep(.65)
            snap('jogo')
            hold('w',.79);hold('x',.16);time.sleep(.35)
            snap('abrigo')
            key('j',1);key('k',1);time.sleep(.5)
            snap('mira')
            key('j',0);key('k',0)
            hold('c',.14);hold('eu',.14)
            key('j',1);key('k',1);time.sleep(.55)
            snap('flanco')
            key('Tab',1);time.sleep(3)
            snap('metricas')
            for b in 'wdei':key(b,1)
            time.sleep(.12)
            snap('eixos')
            for b in 'wdei':key(b,0)
            key('Tab',0);key('j',0);key('k',0)
            hold('g',.18);time.sleep(.28);snap('digital')
            hold('g',.18);time.sleep(.35);snap('reconexao')
    finally:
        proc.terminate()
        try:proc.wait(timeout=4)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()

if marcus:
    runtime=Path('emulator.log').read_text(errors='replace')
    clips=[int(n) for n in re.findall(r'ENG_MARCUS clip=(\d+)',runtime)]
    metrics=re.findall(r'ENG_MARCUS seq=(\d+) frame=(\d+) fps10=(\d+) drawn=(\d+) peak=(\d+) dropped=(\d+)',runtime)
    if not walk and (clips!=list(range(1,7))+list(range(7)) or not metrics):
        raise RuntimeError('Unexpected Marcus playback, inspect emulator.log')
    def extract(name,start,duration):
        sp.run(['ffmpeg','-loglevel','error','-y','-ss',str(start),'-i','test.mp4','-t',str(duration),
                '-an','-vf','setsar=1','-c:v','libx264','-preset','veryfast','-crf','12','-threads','3',
                '-pix_fmt','yuv420p','-movflags','+faststart',name+'.mp4'],check=True)
    shots=[]
    if play:
        sp.run(['ffmpeg','-v','error','-y','-i','test.mp4','-c','copy','-movflags','+faststart','session.mp4'],check=True)
    elif obs:
        h=2166136261
        for byte in layers[-OBS_BYTES:][:OBS_TICKS*8]:
            h=((h^byte)*16777619)&0xffffffff
        rows=[tuple(map(int,row)) for row in re.findall(
            r'ENG_OBS end hud=(\d) ticks=(\d+) hash=(\d+) dropped=(\d+)',runtime)]
        print('OBS replay',rows,flush=True)
        if rows!=[(int(name=='replay'),OBS_TICKS,h,0) for name in obs_names]:
            raise RuntimeError('Incomplete OBS input or dropped geometry')
        pixels=sp.check_output(['ffmpeg','-v','error','-i','test.mp4','-vf','fps=60,crop=12:12:48:48,scale=1:1',
            '-pix_fmt','rgb24','-f','rawvideo','-'])
        pulses=[]
        for i,(r,g,b) in enumerate(zip(pixels[::3],pixels[1::3],pixels[2::3])):
            if r<65 and g>200 and b>200:
                if not pulses or i>pulses[-1][1]+3:pulses.append([i,i+1])
                else:pulses[-1][1]=i+1
        pulses=[v for v in pulses if v[1]-v[0]>=6]
        print('OBS time ranges',pulses,flush=True)
        if len(pulses)!=2*len(obs_names):raise RuntimeError('Missing replay time boundaries')
        for i,name in enumerate(obs_names):
            first,last=pulses[2*i][1],pulses[2*i+1][0]
            if abs(last-first-7203)>180:raise RuntimeError('Unexpected PS1 duration')
            filters=(f'trim=end_frame={last-first},setpts=(PTS-STARTPTS)*7203/{last-first},'
                     'fps=60,tpad=stop_mode=clone:stop_duration=0.12,setsar=1')
            sp.run(['ffmpeg','-v','error','-y','-ss',str(first/60),'-i','test.mp4','-an','-vf',filters,
                    '-frames:v','7203','-c:v','libx264','-preset','veryfast','-crf','12',
                    '-threads','3','-pix_fmt','yuv420p','-movflags','+faststart',name+'.mp4'],check=True)
    elif match_inputs:
        expected=[]
        for route in range(2):
            h=2166136261
            start=len(layers)-2*621*4+route*621*4
            for byte in layers[start:start+621*4]:
                h=((h^byte)*16777619)&0xffffffff
            expected.append(h)
        rows=[tuple(map(int,v)) for v in re.findall(
            r'ENG_MATCH route=(\d) hud=(\d) hash=(\d+) yaw=\d+ pitch=-?\d+ dropped=(\d+)',runtime)]
        print('Analog input checks from PS1',rows,flush=True)
        if rows!=[(i,hud,expected[i],0) for hud in (1,0) for i in range(2)]:
            raise RuntimeError('PS1 input sequence mismatch or dropped geometry')
        # Use the displayed frame boundaries, not the host keystroke time.
        pixels=sp.check_output(['ffmpeg','-v','error','-i','test.mp4','-vf','crop=12:12:48:48,scale=1:1',
            '-pix_fmt','rgb24','-f','rawvideo','-'])
        pulses=[]
        for i,(r,g,b) in enumerate(zip(pixels[::3],pixels[1::3],pixels[2::3])):
            if r<70 and g>185 and b>185:
                if not pulses or i>pulses[-1][1]+2:pulses.append([i,i+1])
                else:pulses[-1][1]=i+1
        pulses=[v for v in pulses if v[1]-v[0]>=5]
        print('Timing boundaries',pulses,flush=True)
        if len(pulses)!=8:raise RuntimeError('Expected four bracketed input passes')
        for i,name in enumerate(('passarela','portao','passarela-clean','portao-clean')):
            first,last=pulses[2*i][1],pulses[2*i+1][0]
            if abs((last-first)-1242)>45:raise RuntimeError('Unstable emulation clock')
            filters=(f'trim=end_frame={last-first},setpts=(PTS-STARTPTS)*1242/{last-first},'
                     'fps=60,tpad=stop_mode=clone:stop_duration=0.1,setsar=1')
            sp.run(['ffmpeg','-v','error','-y','-ss',str(first/60),'-i','test.mp4','-vf',filters,
                    '-frames:v','1242','-an','-c:v','libx264','-preset','veryfast','-crf','12','-threads','3',
                    '-pix_fmt','yuv420p','-movflags','+faststart',name+'.mp4'],check=True)
    elif sprint:
        rows=[tuple(map(int,row)) for row in re.findall(
            r'ENG_WALK seq=\d+ x=(-?\d+) z=(-?\d+) blend=\d+ phase=\d+ speed=(\d+) paused=0 hud=(\d+) dropped=(\d+) run=(\d+) cross=(\d+)',runtime)]
        if any(v[4] for v in rows):raise RuntimeError('Dropped geometry during sprint')
        for hud in (1,0):
            samples=[v for v in rows if v[3]==hud]
            if not any(speed==0 and weight==0 and held for _,_,speed,_,_,weight,held in samples):
                raise RuntimeError('Expected idle while holding X')
            runs=[i for i,v in enumerate(samples) if v[2]>=125 and v[5:]==(256,1)]
            if not runs or not any(v[2]==127 and v[5:]==(0,0) for v in samples[runs[0]+1:]):
                raise RuntimeError('Expected run and return to walk after X release')
            stride=max(abs(samples[i][1]-samples[i-1][1]) for i in runs if i)
            if stride<2700:raise RuntimeError('Expected faster movement with X held')
            print('Roadie Run HUD',hud,'full-speed samples',len(runs),'peak Z delta',stride)
        extract('run',0,11.7)
        extract('run-clean',12.5,11.7)
    elif walk:
        samples=[tuple(map(int,row)) for row in re.findall(
            r'ENG_WALK seq=\d+ x=(-?\d+) z=(-?\d+) blend=(\d+) phase=\d+ speed=(\d+) paused=0 hud=(\d+) dropped=(\d+)',runtime)]
        stats=re.findall(r'ENG_STATS fps10=(\d+) ram_kib=(\d+)',runtime)
        if not samples or not stats or any(s[-1] for s in samples):
            raise RuntimeError('Missing telemetry or dropped triangles in the walking test')
        for hud in (0,1):
            values=[s for s in samples if s[4]==hud]
            steps={(int(x1>x0)-int(x1<x0),int(z1>z0)-int(z1<z0))
                   for (x0,z0,*_),(x1,z1,*_) in zip(values,values[1:])}
            if len(steps)!=9 or not any(s[2]==256 for s in values) or not values or values[-1][2]!=0:
                raise RuntimeError(f'Incomplete pad route for HUD {hud}: {steps}')
        print('Walk',len(samples),'samples, all directions + idle, last FPS x10 / KiB',stats[-1])
        extract('walk',0,20.7)
        extract('clean',21.6,20.7)
        shots=[('forward',2.2),('back',4.8),('left',7.4),('right',10.4),('diagonal',15.4),('idle',20.3)]
    else:
        print('Clips',clips,'metrics',metrics[-1:])
        extract('marcus',0,22.2)
        extract('clean',23.05,27.5)
        for i,name in enumerate(('idle','walk','run','roadie','kick','rise','headset')):
            extract(name,23.05+i*4,3.5)
            shots.append((name,i*3.2+.75))
    for name,when in shots:
        sp.run(['ffmpeg','-v','error','-y','-ss',str(when),'-i','test.mp4',
                '-frames:v','1',name+'.png'],check=True)
elif '--video' in sys.argv:
    codec=['-c:v','copy']
    if menu:
        runtime=Path('emulator.log').read_text(errors='replace')
        pages=[int(n) for n in re.findall(r'ENG_MENU page=(\d+)',runtime)]
        changes=re.findall(r'ENG_MENU option=(\d+) value=(\d+)',runtime)
        print('Pages',pages,'settings',changes)
        cards=re.findall(r'ENG_MENU card=(\d+)',runtime)
        loads=re.findall(r'ENG_MENU loading difficulty=(\d+)',runtime)
        print('Cards',cards,'loading',loads)
        if cards!=list('12012') or loads!=list('122'):
            raise RuntimeError('Unexpected difficulty or retry')
        if pages != [1,2,11,12,13,10,1,2,11,12,11,12,13,12,13,10,1,4,5,4,6,4,7,4,8,4,1] or changes!=[
                ('1','0'),('3','6'),('5','7'),('7','6'),('8','1')]:
            raise RuntimeError('Unexpected menu traversal, inspect emulator.log')
        codec=['-vf','setsar=1','-c:v','libx264','-preset','veryfast','-crf','13','-threads','3','-pix_fmt','yuv420p']
        game='menu'
    elif dev8:
        runtime=Path('emulator.log').read_text(errors='replace')
        rows=re.findall(r'ENG_DEV8 seq=(\d+) vb=(\d+) fps10=(\d+) cover=(\d+) peek=(\d+) swap=(\d+) sprint=(\d+) mode=(\d+) tick=(\d+) analog=(\d+)',runtime)
        if not rows or not any(all(int(value)>0 for value in row[3:7]) and row[9]=='1' for row in rows):
            raise RuntimeError('Movement test did not reach all controller checkpoints')
        codec=['-vf','scale=1280:960:flags=neighbor,setsar=1','-c:v','libx264','-preset','veryfast','-crf','14','-threads','3','-pix_fmt','yuv420p']
    sp.run(['ffmpeg','-loglevel','error','-y','-i','test.mp4','-f','s16le','-ar','44100','-ac','2',
            '-ss',str(offset),'-i','game.raw','-map','0:v','-map','1:a',*codec,
            '-c:a','aac','-b:a','160k','-shortest','-movflags','+faststart',game+'.mp4'],check=True)
    if menu:
        for name,at in [('title',1.3),('main',3.9),('campaign',6.4),('newgame',8.26),
                        ('casual',10.05),('hardcore',11.02),('insane',11.49),
                        ('loading',14.8),('play',22.6),('options',33.2),
                        ('controls',43.0),('return',44.8)]:
            sp.run(['ffmpeg','-v','error','-y','-ss',str(at),'-i','test.mp4',
                    '-frames:v','1',name+'.png'],check=True)
