"""Capture only the private Flycast window and its dedicated PipeWire monitor."""
from contextlib import contextmanager


class StoryMovie(CampaignMovie):
    def observe(self,line):
        if line.startswith('DC_BOOT ') and line.endswith(' step=3'):
            self.start()
        if not self.encoder:return line
        if self.encoder.poll() is not None:raise RuntimeError('Flycast recorder exited early')
        stamp=round(time.monotonic()-self.started,5)
        if line.startswith('DC_FRAME '):
            values=dict(re.findall(r'(\w+)=(\d+)',line))
            phase,tick=int(values['p']),int(values['t'])
            if (not self.clock or self.clock[-1][0]!=phase or tick%60==0 or
                (phase==5 and tick in (1096,1171,1208,1219,2064))):
                self.clock.append([phase,tick,stamp])
        return line+f' capture={stamp:.5f}'


@contextmanager
def story_recording(env):
    name = f'engrenagens-dc-{os.getpid()}'
    props = ('{ factory.name=support.null-audio-sink node.name='+name+
             ' media.class=Audio/Sink node.virtual=true priority.session=1 audio.position=[ FL FR ] }')
    with subprocess.Popen(['pw-cli','-m','create-node','adapter',props],stdout=subprocess.DEVNULL) as owner:
        try:
            for _ in range(40):
                nodes=json.loads(subprocess.check_output(['pw-dump']))
                if any(n['type'].endswith(':Node') and n['info']['props'].get('node.name')==name for n in nodes):
                    break
                time.sleep(.1)
            else:raise RuntimeError('Flycast private audio device unavailable')
            env.update(PULSE_SINK=name,SDL_AUDIODRIVER='pulseaudio',
                       PULSE_SERVER=f'unix:/run/user/{os.getuid()}/pulse/native')
            movie=StoryMovie('dc',env,r'crop=min(iw\,ih*4/3):min(ih\,iw*3/4),scale=640:480,setsar=1',sink=name)
            try:yield movie
            finally:movie.close()
        finally:owner.terminate()
