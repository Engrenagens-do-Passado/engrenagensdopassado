"""Flycast campaign telemetry. Concatenated with dc_linux.py for isolated runs."""
import time
import re

STORY_PROBE = """
local base=ADDRESS
local function r(i) return flycast.memory.read32(base+4*i)%4294967296 end
local function signed(n) if n>2147483647 then return n-4294967296 else return n end end
local last,phase,stage,frame,cmd,v=-1,-1,-1,0,0,0
local function step()
  v=v+1
  local p,t = r(1),r(2)
  if stage~=r(34) then
    stage=r(34)
    print(string.format("DC_BOOT v=%u step=%u",v,stage))
    io.stdout:flush()
  end
  if r(16)~=cmd then
    cmd=r(16)
    print(string.format("DC_BUTTON v=%u command=%u",v,cmd))
  end
  if p~=0 and (last~=t or phase~=p or r(0)~=0) then
    last=t
    phase=p
    print(string.format("DC_FRAME v=%u p=%u t=%u sample=%u shown=%u lost=%u tris=%u ram=%u vram=%u aica=%u fps10=%u ms=%u avg=%u draw=%u captions=%u page=%u row=%u",v,p,t,r(3),r(4),r(5),r(6),r(7),r(8),r(9),r(10),r(11),r(12),r(13),r(14),r(15),r(17)))
    if p==5 and (t==1096 or t==1171 or t==1208 or t==1219) then
      print(string.format("DC_CAMERA tick=%u keys=%u state=%u yaw=%d sin=%d cos=%d lens=%u mask=%u look=%u",t,r(33),r(21),signed(r(26)),signed(r(27)),signed(r(28)),r(29),r(30),r(31)))
    end
    io.stdout:flush()
  end
  if r(0)~=0 then
    print(string.format("ENG_FLOW opening=%u stage=%u",r(19),r(36)))
    print(string.format("ENG_ACTIONS mask=%u hud=%u",r(35),r(22)))
    print(string.format("DC_RESULT ticks=%u controls=%u state=%u seen=%u door=%u route=%u steps=%u difficulty=%u code=%u",t,r(20),r(21),r(23),r(24),r(25),r(32),r(18),r(0)))
    io.stdout:flush()
    flycast.emulator.exit()
  end
end
flycast_callbacks={vblank=step}
"""


def story_run(cmd,emulator,elf,env,script,mode):
    import contextlib
    recording = mode=='story-video'
    emulator += ['-config','config:Dreamcast.Sh4Clock=200']
    with contextlib.ExitStack() as stack:
        if recording:
            movie = stack.enter_context(story_recording(env))
            emulator += ['-config','audio:backend=sdl']
        with os.fdopen(os.memfd_create('dc-story-log'),'w+b') as log, subprocess.Popen(
                [*cmd,'--',*emulator,elf],env=env,pass_fds=(script,),stdout=log,stderr=subprocess.STDOUT) as proc:
            position = 0
            deadline = time.monotonic()+65
            tail = b''
            try:
                while True:
                    raw = os.pread(log.fileno(),65536,position)
                    lines = raw.split(b'\n')[:-1]
                    for raw_line in lines:
                        position += len(raw_line)+1
                        tail = (tail+raw_line+b'\n')[-1400:]
                        line = raw_line.decode(errors='replace').strip()
                        m = re.search(r'(?:DC_(?:FRAME|BOOT|RESULT|BUTTON|CAMERA)|ENG_(?:FLOW|ACTIONS|DC_ERROR)) .*',line)
                        if not m:continue
                        line=m[0]
                        if recording:line=movie.observe(line)
                        print(line,flush=True)
                        if line.startswith('DC_RESULT '):
                            expected = 2 if mode=='story-locked' else 1
                            if f'code={expected}' not in line.split():
                                raise RuntimeError('Unexpected Flycast verdict: '+line)
                            return 0
                        deadline=time.monotonic()+45
                    if (not lines and proc.poll() is not None) or time.monotonic()>deadline:
                        print(tail.decode(errors='replace'),flush=True)
                        raise RuntimeError('Flycast stopped advancing')
                    if not lines:time.sleep(.008)
            finally:
                if proc.poll() is None:proc.terminate()
