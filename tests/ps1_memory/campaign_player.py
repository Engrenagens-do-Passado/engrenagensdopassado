"""In-memory campaign check. Keep only telemetry, audio totals and hashes."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import struct
import sys
import gears


def audio_stats(stream):
    """Drain stereo S16LE in bounded chunks without persisting the mix."""
    carry = b''
    samples = peak = audible = gap = longest = 0
    while chunk := stream.read(32768):
        block = carry+chunk
        end = len(block) & ~3
        carry = block[end:]
        for left, right in struct.iter_unpack('<hh', memoryview(block)[:end]):
            samples += 1
            if left or right:
                if audible:
                    longest = max(longest, gap)
                audible += 1
                peak = max(peak, abs(left), abs(right))
                gap = 0
            else:
                gap += 1
    if carry or not audible:
        raise ValueError('Missing or truncated stereo output')
    return dict(samples=samples, active=audible, peak=peak, gap=longest)


def realtime(image, env, *, disc_fds=()):
    with open(os.devnull, 'wb') as sink, ThreadPoolExecutor(max_workers=1) as worker:
        reader, writer = os.pipe()
        with os.fdopen(reader, 'rb') as source:
            stats = worker.submit(audio_stats, source)
            try:
                env.update(ENG_FRAME_FD=str(sink.fileno()), ENG_PCM_FD=str(writer))
                proc = subprocess.run(['../player'], env=env, input=image, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, pass_fds=(sink.fileno(),writer,*disc_fds), timeout=600)
            finally:
                os.close(writer)
            if not proc.returncode:
                print('CAMPAIGN_PCM', *(f'{k}={v}' for k, v in stats.result().items()), flush=True)
            return proc


def scene_file(payload):
    """Exercise a sustained read with numbered copies of actual room pages."""
    import steps_stream
    from stream_pages import PAGE, checksum
    spans, _ = steps_stream.split(payload)
    data = bytearray((bytes(spans[2])+bytes(spans[3]))*16)
    if len(data) != 5*1024*1024:
        raise ValueError('Unexpected room file size')
    digest = witness = 0
    for i in range(len(data)//PAGE):
        page = memoryview(data)[i*PAGE:(i+1)*PAGE]
        struct.pack_into('<I', page, 0, i)
        digest = (digest*33+checksum(page, i+1)) & 0xffffffff
        for j in range(128):
            word, = struct.unpack_from('<I', page, (j*17 % 128)*64)
            witness = (witness*33+word) & 0xffffffff
    return data, digest, witness


def damaged_first_block(image, disc, env):
    """Flip a bit in the first DMA destination and require a clean stop before tick zero."""
    import hall_stream
    damaged = bytearray(disc)
    damaged[hall_stream.LBA*2352+24+88] ^= 1
    with hall_stream.mount(damaged) as file:
        mode = dict(env, ENG_LOCKED='1', ENG_DISC='/proc/self/fd/'+str(file.fileno()))
        result = subprocess.run(['../oxide32'], input=image, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, env=mode, pass_fds=(file.fileno(),),
                                check=True, timeout=120)
    trace = result.stdout.decode(errors='replace')
    if ('LOCKED_OK fields=180' not in trace or 'ENG_SCENE_ERROR part=4 reason=12' not in trace
            or 'ENG_SCENE_CLOSED workspace=0' not in trace or 'ENG_STEPS start' in trace
            or 'Abort at' in trace):
        raise ValueError('Corrupt motion block did not release the CD safely\n'+trace[-680:])
    print('CAMPAIGN_CORRUPT rejected=1 fields=180 workspace=0',flush=True)


def run(fixed, compact=False, clock="1", *, stream=False, compress=True, load=False, limit=128):
    if load and not stream:
        raise ValueError('A sustained read requires the scene CD')
    if stream and not compact:
        raise ValueError('Scene streaming needs the packed replay')
    flags=dict(menu=False,marcus=True,obs=True,steps=True)
    if compact:
        flags.update(compact=True,packed=True)
    payload=sys.stdin.buffer.read(gears.payload_size(**flags)+1)
    template=Path('helengine_ps1.ps-exe').read_bytes()
    if stream:
        import steps_stream
        import hall_stream
        extra=b''
        if load:
            extra,digest,witness=scene_file(payload)
            print(f'CAMPAIGN_LOAD bytes={len(extra)} digest={digest} witness={witness}',flush=True)
        image,disc=steps_stream.build(template,payload,compress,extra_sectors=extra,limit=limit)
    else:
        image=gears.session_image(template,payload,**flags)
    end=gears.HANDOFF_TICK+gears.STEPS_TICKS
    env=dict(os.environ,ENG_CLOCK=clock,ENG_TICKS=str(end))
    for key in ('ENG_CAMPAIGN','ENG_DISC_FD','ENG_DISC','ENG_LOCKED','ENG_BENCH'):
        env.pop(key,None)
    if not fixed:
        locked=subprocess.run(['../oxide32'],env=dict(env,ENG_LOCKED='1'),input=template,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True,timeout=120)
        trace=locked.stdout.decode(errors='replace')
        if ('LOCKED_OK fields=180' not in trace or 'ENG_GEARS ready=0' not in trace
                or any(x in trace for x in ('ENG_GEARS ready=1','ENG_STATS','ENG_STEPS start','Abort at'))):
            raise ValueError('Empty executable started without a PC session')
        print('CAMPAIGN_LOCK blocked=1 fields=180',flush=True)
        if stream and not load and clock=='1':
            damaged_first_block(image,disc,env)
    opening = gears.opening_bytes(compact, compact)
    bank = memoryview(payload)[-opening-gears.STEPS_AUDIO_BYTES:-opening]
    print('CAMPAIGN_BANK sha256='+sha256(bank).hexdigest(),flush=True)
    with ExitStack() as stack:
        fds=()
        if stream:
            handle=stack.enter_context(hall_stream.mount(disc))
            fds=(handle.fileno(),)
            if fixed:
                env['ENG_DISC']='/proc/self/fd/'+str(handle.fileno())
            else:
                env['ENG_DISC_FD']=str(handle.fileno())
        if fixed:
            env['ENG_CAMPAIGN']='1'
            proc=subprocess.run(['../oxide32'],env=env,input=image,stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,pass_fds=fds,timeout=600)
        else:
            proc=realtime(image,env,disc_fds=fds)
    log=proc.stdout.decode(errors='replace')
    print(log,flush=True)
    proc.check_returncode()
    required=[f'ENG_CLOCK multiplier={clock}','ENG_BUS banks=16 dma_mib=8 cpu_only_mib=24 otc=ok',
              'ENG_GEARS ready=1','ENG_DEV32 ram_banks=16','ENG_STEPS handoff tick=1643',
              'ENG_OBS end hud=1 ticks=840 hash=2216468728 dropped=0']
    if stream:
        order=tuple(map(int,re.findall(r'^ENG_SCENE_READY part=(\d+)',log,re.M)))
        if 'ENG_SCENE_ERROR' in log or order!=gears.STEPS_CD_ORDER:
            raise RuntimeError('Incomplete scene reads')
        if not fixed:
            required.append('ENG_CD dropped=0')
        if load:
            required+=[f'bytes={len(extra)} pages=640 digest={digest} witness={witness} ',
                       'ENG_LOAD_RECORDS batch=128 created=81920 released=81920 ']
    if fixed:
        required+=['CAMPAIGN_DONE frames=2483']
        scans=re.findall(r'ENG_CHECK tick=(\d+) fnv=(\w+)',log)
        if [int(t) for t,_ in scans] != list(range(1,end+1)):
            raise ValueError('Incomplete scanout')
    else:
        required+=['ENG_AUDIO handoff lines=11','ENG_AUDIO drained samples=1841336 underruns=0','ENG_VIDEO frames=']
    if not all(x in log for x in required) or re.search(r'dropped=[1-9]|MEM_FAIL|Abort at',log):
        raise RuntimeError('Incomplete campaign: '+str([x for x in required if x not in log]))

if __name__ == '__main__':
    run('--fixed' in sys.argv,'--compact' in sys.argv,'8' if '--fast' in sys.argv else '1',
        stream='--stream' in sys.argv,compress='--raw' not in sys.argv,load='--load' in sys.argv,
        limit=32 if '--rle32' in sys.argv else 128)
