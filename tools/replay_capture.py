"""Sent with the platform runner. Capture only its private Xvfb game window."""
import ctypes
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import time


class CampaignMovie:
    def __init__(self,port,env,filters,*,sink=None):
        self.port=port
        self.env=env
        self.filters=filters
        self.sink=sink
        self.lock=None
        self.encoder=None
        self.clock=[]
        self.seen=set()
        self.started=None
        self.file=None

    def start(self):
        if self.port=='gc' and 'xvfb-run.' not in self.env.get('XAUTHORITY',''):
            raise ValueError('Dolphin must run under private Xvfb')
        windows=subprocess.check_output(['xwininfo','-root','-tree'],env=self.env,text=True)
        name={'gc':'dolphin','dc':'flycast','n64':'gopher64'}[self.port]
        candidates=[]
        for line in windows.splitlines():
            if name not in line.lower() and not (self.port=='n64' and 'engrenagens' in line.lower()):
                continue
            found=re.search(r'(0x[0-9a-f]+) .*? (\d+)x(\d+)[+-]',line)
            if found and int(found[2])>=320 and int(found[3])>=240:
                candidates.append(found)
        if len(candidates)!=1:
            raise ValueError('Expected a single emulator window on private Xvfb: '+windows[-660:])
        window,width,height=candidates[0].groups()
        x=ctypes.CDLL('libX11.so.6')
        x.XOpenDisplay.restype=ctypes.c_void_p
        display=ctypes.c_void_p(x.XOpenDisplay(self.env['DISPLAY'].encode()))
        if not display:raise RuntimeError('Private display unavailable')
        try:
            x.XMoveWindow(display,int(window,16),0,0)
            x.XSync(display,0)
        finally:
            x.XCloseDisplay(display)
        directory=Path.home()/f'dev/helworks/builds/helengine-{self.port}/engrenagens'
        directory.mkdir(parents=True,exist_ok=True)
        self.lock=os.open(directory,os.O_RDONLY)
        fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.file=directory/f'campaign-{time.time_ns()}.mp4'
        sound=['-an']
        if self.sink:
            if self.env.get('PULSE_SINK')!=self.sink or not self.sink.startswith('engrenagens-dc-'):
                raise ValueError('Missing private Flycast sink')
            sound=['-thread_queue_size','512','-f','pulse','-i',self.sink+'.monitor',
                   '-af','aresample=async=1:first_pts=0','-c:a','aac','-b:a','160k']
        args=['ffmpeg','-hide_banner','-loglevel','error','-n','-thread_queue_size','128','-f','x11grab','-draw_mouse','0',
              '-window_id',window,'-framerate','30','-video_size',f'{width}x{height}',
              '-i',self.env['DISPLAY'],*sound,'-vf',self.filters,'-c:v','libx264',
              '-preset','veryfast','-crf','16','-threads','3','-pix_fmt','yuv420p',
              '-g','30','-movflags','+frag_keyframe+empty_moov+default_base_moof',str(self.file)]
        print('ENG_RECORD',self.file,window,width,height,flush=True)
        self.started=time.monotonic()
        self.encoder=subprocess.Popen(args,env=self.env,stdin=subprocess.PIPE)

    def read(self,output):
        if self.encoder and self.encoder.poll() is not None:
            raise RuntimeError('Campaign capture stopped early')
        for frame in map(int,re.findall(r'ENG_CLIP frame=(\d+)',output)):
            if frame in self.seen:continue
            self.seen.add(frame)
            if frame==463:self.start()
            if not self.encoder:raise RuntimeError('Missing main menu marker')
            self.clock.append([frame,0 if frame==463 else round(time.monotonic()-self.started,4)])

    def close(self):
        try:
            if not self.encoder:return
            if self.encoder.poll() is None:
                self.encoder.communicate(b'q',timeout=30)
            if self.encoder.returncode:raise RuntimeError('FFmpeg ended with an error')
            result={'port':self.port,'file':self.file.name,'clock':self.clock}
            self.file.with_suffix('.json').open('x').write(json.dumps(result))
            print('ENG_MOVIE '+json.dumps(result),flush=True)
        finally:
            if self.lock is not None:os.close(self.lock)
