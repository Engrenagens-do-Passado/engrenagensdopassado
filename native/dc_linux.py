"""Run one SH-4 image from stdin. Only -Play uses the Linux desktop."""
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

FLYCAST = Path.home() / 'dev/helworks/emus/flycast/app/AppRun'

# Like Helengine's Flycast verifier, use callbacks in the emulator itself.
# -Still and -Video read the emulated video buffer. No desktop input.
PROBE = """
local base = ADDRESS
local locked = LOCKED
local still = STILL
local video = VIDEO
local function read(i)
  local value=flycast.memory.read32(base+4*i)
  if (i==5 or i==10) and value>=2147483648 then return value-4294967296 end
  return value
end
local v, start, paused, initialZ = 0, nil, nil, nil
local function report(tag)
  print(string.format("DC_%s v=%d frames=%d ready=%d mode=%d tick=%d turn=%d side=%d cues=%d tris=%d glyphs=%d pad=%d z=%d vram=%d",
    tag,v,read(0),read(1),read(2),read(3),read(4),read(5),read(6),read(7),read(8),read(9),read(10),read(11)))
end
local function finish(tag)
  report(tag)
  flycast.emulator.exit()
end
local function capture()
  local pvr=0xA05F8000
  local size=flycast.memory.read32(pvr+0x5c)
  local width=(size%1024+1)*2
  local height=math.floor(size/1024)%1024+1
  if width~=640 or (height~=480 and height~=240) then finish("SIZE_FAIL") return end
  local address=0x05000000+flycast.memory.read32(pvr+0x60)
  local data=flycast.memory.readTable32(address,640*480/2)
  io.stdout:write("DC_RGB565_BEGIN")
  for i=0,640*480/2-1 do
    local w=data[address+4*i] or 0
    io.stdout:write(string.char(w%256, math.floor(w/256)%256, math.floor(w/65536)%256, math.floor(w/16777216)%256))
  end
  io.stdout:write("DC_RGB565_END")
  io.stdout:flush()
  return true
end
-- At 60 Hz, sample every other VBlank. Keep the clock independent of
-- readback speed on the software renderer. Inputs go to Maple port one.
local sequence={
  [20]=1024+16, [80]=0, [90]=4, [98]=0, [120]=1024+128, [172]=0,
  [184]=1024, [194]=0, [216]=2, [226]=0, [240]=1024+128, [288]=0,
  [300]=128, [328]=0, [342]=1024+16+4, [380]=0, [404]=64, [446]=0,
  [458]=1024+16, [542]=0, [562]=1024, [574]=0, [592]=128, [616]=0,
  [632]=1024+64, [690]=0
}
local held=0
local function record(t)
  if sequence[t] then
    flycast.input.releaseButtons(1,held)
    held=sequence[t]
    if held~=0 then flycast.input.pressButtons(1,held) end
  end
  if t%2==0 and not capture() then return end
  if t==719 then finish("VIDEO_PASS") end
end
local function step()
  v=v+1
  if v%180==0 then report("WAIT") end
  if v>1000 then finish("TIMEOUT") return end
  if read(0)>=0xffff0000 then finish("ERROR") return end
  if not start then
    if read(0)<5 or read(8)<5 then return end
    if not locked and read(9)==0 then return end
    if read(2)~=0 or (read(1)==0)~=locked then finish("BOOT_FAIL") return end
    report("BOOT")
    start=v
  end
  local t=v-start
  local function press(key) flycast.input.pressButtons(1,key) end
  local function release(key) flycast.input.releaseButtons(1,key) end
  if t==0 then press(8) end
  if t==12 then release(8) end
  if t==30 then
    if locked then
      if read(0)>10 and read(1)==0 and read(2)==0 and read(3)==0 and read(7)==0 then
        finish("LOCKED_PASS")
      else finish("LOCK_FAIL") end
      return
    end
    if read(2)~=1 or read(7)==0 then finish("PLAY_FAIL") return end
    report("PLAY")
    if still then
      if capture() then finish("STILL_PASS") end
      return
    end
    initialZ=read(10)
    if not video then press(128) end
  end
  if video and t>=30 then record(t-30) return end
  if t==48 then release(128) end
  if t==56 then press(1024+16) end
  if t==84 then release(1024+16) end
  if t==88 then press(1024) end
  if t==96 then release(1024) end
  if t==104 then
    report("MOVE")
    if read(4)==0 or read(10)==initialZ or read(5)~=-1 then finish("INPUT_FAIL") return end
    press(8)
  end
  if t==112 then release(8) end
  if t==120 then paused=read(3) report("PAUSE") end
  if t==144 then
    if paused~=read(3) or read(2)~=2 then finish("PAUSE_FAIL") return end
    press(8)
  end
  if t==156 then release(8) end
  if t>=178 and read(2)==1 and read(3)>paused and read(6)>0 then finish("PLAY_PASS") end
end
flycast_callbacks={vblank=step}
print("DC_PROBE_READY")
"""


def split_frames(log, count):
    # Keep emulator output outside the pixel stream, including between frames.
    start, end = b'DC_RGB565_BEGIN', b'DC_RGB565_END'
    frames, messages, pos = [], [], 0
    for _ in range(count):
        index = log.find(start, pos)
        first = index + len(start)
        last = first + 640*480*2
        if index < 0 or not log.startswith(end, last):
            raise RuntimeError('Invalid 640x480 Flycast buffer')
        frames.append(memoryview(log)[first:last])
        messages.append(log[pos:index])
        pos = last + len(end)
    if start in log[pos:] or len(set(frames[0])) < 16:
        raise RuntimeError('Unexpected frame count or blank Flycast buffer')
    messages.append(log[pos:])
    return frames, b''.join(messages)


def preserve_capture(log, video):
    import fcntl

    frames, messages = split_frames(log, 360 if video else 1)
    args = ['ffmpeg','-nostdin','-loglevel','error','-f','rawvideo',
            '-pix_fmt','rgb565le','-s','640x480','-framerate','30','-i','pipe:0','-vf',sys.argv[3]]
    if video:
        args += ['-an','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-threads','4',
                 '-movflags','+faststart','-f','mp4']
    else:
        args += ['-frames:v','1','-f','image2','-update','1','-vcodec','png']
    # Encode in memory so a failed FFmpeg run cannot enter the archive.
    with os.fdopen(os.memfd_create('dc-capture'), 'rb') as encoded:
        fd = encoded.fileno()
        with subprocess.Popen([*args,'-y',f'/proc/self/fd/{fd}'], stdin=subprocess.PIPE,
                              pass_fds=(fd,)) as encoder:
            for pixels in frames:
                encoder.stdin.write(pixels)
        if encoder.returncode:
            raise RuntimeError('Flycast capture encoding failed')
        data = encoded.read()
        if not data:
            raise RuntimeError('Empty Flycast capture')
    folder = Path.home() / 'dev/helworks/builds/helengine-dc/engrenagens'
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S%fZ')
    digest = sha256(data).hexdigest()[:12]
    path = folder / (f'bastiao-{stamp}-{digest}.mp4' if video else f'{stamp}-dc-{digest}.png')
    lock = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with path.open('xb') as output:
            output.write(data)
    finally:
        os.close(lock)
    print(path)
    return messages


def run():
    mode = sys.argv[1]
    cmd = ['bwrap', '--die-with-parent', '--ro-bind', '/', '/', '--dev-bind', '/dev', '/dev',
           '--proc', '/proc', '--tmpfs', '/dev/shm', '--ro-bind-data', '0', '/dev/shm/Engrenagens.elf',
           '--chdir', '/dev/shm', '--setenv', 'HOME', '/dev/shm', '--setenv', 'TMPDIR', '/dev/shm']
    env = os.environ.copy()
    for key in ('XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME'):
        env.pop(key, None)
    emulator = [str(FLYCAST), '-config', 'config:UseReios=yes']
    elf = '/dev/shm/Engrenagens.elf'
    if mode == 'play':
        env.setdefault('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')
        if not env.get('DISPLAY'):
            env.setdefault('WAYLAND_DISPLAY', 'wayland-0')
            env['SDL_VIDEODRIVER'] = 'wayland'
        return subprocess.call([*cmd, '--', *emulator, elf], env=env)

    if mode.startswith('story-'):
        probe = STORY_PROBE
    elif mode == 'pad':
        probe = """
local base=ADDRESS
local function read(i) return flycast.memory.read32(base+4*i)%4294967296 end
local held,age,last=0,0,0
local function step()
  local phase=read(0)-10
  if phase~=last and phase>=1 and phase<=3 then
    print(string.format("ENG_PAD phase=%u actions=%u tick=%u",phase,read(1),read(2)))
    last=phase
    age=0
  end
  local keys=0
  if phase==1 and age%48<16 then keys=4 end
  if phase==3 and age>=10 then keys=1028 end
  if keys~=held then
    flycast.input.releaseButtons(1,held)
    if keys~=0 then flycast.input.pressButtons(1,keys) end
    held=keys
  end
  age=age+1
  if phase==3 and read(1)==3 and read(2)==1643 then
    print("ENG_PAD phase=3 actions=3 tick=1643")
    flycast.emulator.exit()
  end
end
flycast_callbacks={vblank=step}
"""
    elif mode in ('replay','movie'):
        probe = """
local base = ADDRESS
local function read(i) return flycast.memory.read32(base+4*i)%4294967296 end
local last=0
local function step()
  local frame=read(12)
  if frame>0 and frame~=last then
    last=frame
    print(string.format("ENG_CLIP frame=%u",frame))
    io.stdout:flush()
  end
  if read(0)==0 then return end
  print(string.format("ENG_FLOW opening=%u stage=%u",read(8),read(11)))
  print(string.format("ENG_ACTIONS mask=%u hud=%u",read(9),read(10)))
  print(string.format("ENG_PROBE end ticks=%u controls=%u state=%u frames=%u seen=%u tris=%u ok=%u",
    read(1),read(2),read(3),read(4),read(5),read(6),read(7)))
  flycast.emulator.exit()
end
flycast_callbacks={vblank=step}
"""
    else:
        probe = PROBE
    probe = probe.replace('ADDRESS', hex(int(sys.argv[2], 16)))
    probe = probe.replace('= LOCKED', '= '+str(mode == 'locked').lower())
    probe = probe.replace('= STILL', '= '+str(mode == 'still').lower())
    probe = probe.replace('= VIDEO', '= '+str(mode == 'video').lower())
    script = os.memfd_create('dc-check')
    os.write(script, probe.encode())
    os.lseek(script, 0, 0)
    cmd += ['--ro-bind-data', str(script), '/dev/shm/probe.lua',
            '--dir', '/dev/shm/.config/flycast', '--dir', '/dev/shm/.local/share/flycast',
            '--symlink', '/dev/shm/probe.lua', '/dev/shm/.config/flycast/probe.lua',
            '--symlink', '/dev/shm/probe.lua', '/dev/shm/.local/share/flycast/probe.lua']
    emulator += ['-config', 'config:rend.ThreadedRendering=no', '-config', 'config:LuaFileName=probe.lua']
    if mode in ('still','video'):
        emulator += ['-config', 'config:rend.EmulateFramebuffer=yes']
    with subprocess.Popen(['Xvfb', '-displayfd', '1', '-screen', '0', '1280x960x24' if mode in ('movie','story-video') else '800x600x24', '-nolisten', 'tcp',
                           '-noreset'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as server:
        try:
            number = server.stdout.readline().strip()
            if not number.isdigit():
                raise RuntimeError('Xvfb unavailable: '+server.stderr.read().decode(errors='replace'))
            env.pop('WAYLAND_DISPLAY', None)
            env.update(DISPLAY=':'+number.decode(), SDL_VIDEODRIVER='x11', SDL_AUDIODRIVER='dummy',
                       LIBGL_ALWAYS_SOFTWARE='1')
            try:
                if mode.startswith('story-'):
                    return story_run(cmd,emulator,elf,env,script,mode)
                if mode=='movie':
                    movie=CampaignMovie('dc',env,sys.argv[3])
                    with os.fdopen(os.memfd_create('flycast-log'),'w+b') as log, subprocess.Popen(
                            [*cmd,'--',*emulator,elf],env=env,pass_fds=(script,),stdout=log,stderr=subprocess.STDOUT) as proc:
                        deadline=time.monotonic()+400
                        try:
                            while True:
                                done=proc.poll() is not None
                                raw=os.pread(log.fileno(),os.fstat(log.fileno()).st_size,0)
                                output=raw.decode(errors='replace')
                                movie.read(output)
                                if done or 'ENG_PROBE end ' in output:break
                                if time.monotonic()>deadline:raise RuntimeError(output[-900:])
                                time.sleep(.04)
                        finally:
                            try:movie.close()
                            finally:
                                if proc.poll() is None:proc.terminate()
                        for line in output.splitlines():
                            if any(w in line for w in ('ENG_ACTIONS','ENG_PROBE end','ENG_FLOW')):print(line)
                        if 'ENG_PROBE end ' not in output:raise RuntimeError(output[-900:])
                        return 0
                result = subprocess.run([*cmd, '--', *emulator, elf], env=env, pass_fds=(script,),
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        timeout=240 if mode in ('video','replay','pad') else 50)
            except subprocess.TimeoutExpired as error:
                print((error.output or b'')[-1800:].decode(errors='replace'))
                raise SystemExit('Flycast timed out')
        finally:
            server.terminate()
            os.close(script)
    expected = {'locked':'DC_LOCKED_PASS', 'test':'DC_PLAY_PASS', 'still':'DC_STILL_PASS',
                'video':'DC_VIDEO_PASS','pad':'ENG_PAD phase=3 actions=3 tick=1643','replay':'ENG_PROBE end'}[mode]
    raw = result.stdout
    if mode in ('still','video'):
        if expected.encode() in raw and not result.returncode:
            raw = preserve_capture(raw, mode == 'video')
        else:
            raw = raw[-1800:]
    log = (raw + result.stderr).decode(errors='replace')
    for line in log.splitlines():
        if 'ENG_PAD phase=' in line or 'ENG_ACTIONS mask=' in line or 'DC_' in line or 'ENG_PROBE end' in line or 'ENG_FLOW opening' in line:
            print(line)
    if result.returncode or expected not in log:
        print(log[-1800:])
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(run())
