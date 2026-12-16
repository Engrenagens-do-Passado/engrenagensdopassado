"""Read the same session material as campaign.py and verify console runs offline."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

import gears


@dataclass(frozen=True)
class Segment:
    name: str
    ticks: int
    reference: tuple[int, int]  # Half-open range in the continuous 60 Hz PC take.
    rate: int = 30

    def clock(self, seconds):
        return [[self.reference[0]/60, 0], [self.reference[1]/60, seconds]]

    def check(self, log, memory, captions):
        starts = re.findall(r'ENG_SEGMENT start=(\w+) ram=(\d+)', log)
        ends = re.findall(r'ENG_SEGMENT end=(\w+) ticks=(\d+) presented=(\d+) dropped=(\d+) captions=(\d+)', log)
        if starts != [(self.name, str(memory))] or len(ends) != 1 or 'ENG_FAIL' in log:
            raise ValueError('Missing or incorrect campaign run markers')
        name, ticks, presented, dropped, mask = ends[0]
        if (name != self.name or int(ticks) != self.ticks or int(mask) != (1 << captions)-1
                or int(presented) <= 0 or int(presented)+int(dropped) != self.ticks):
            raise ValueError(f'Incomplete {self.name} playback: {ends[0]}')
        return dict(segment=name, ticks=self.ticks, presented=int(presented),
                    dropped=int(dropped), captions=captions, ramBytes=memory)


OPENING = Segment('opening', gears.HANDOFF_TICK, (1567, 4985))
STUDIOS = Segment('studios', 355, (612, 1500), 24)


def check_studios(log, movies, memory):
    """Verify the order, audio-paced duration and frame accounting of the startup films."""
    labels = [s for s in log.splitlines() if s.startswith(('ENG_STUDIOS ', 'ENG_MOVIE '))]
    if (len(labels) != 6 or labels[0] != f'ENG_STUDIOS start ram={memory} hz={STUDIOS.rate}'
            or labels[-1] != 'ENG_STUDIOS end' or 'ENG_FAIL' in log
            or [m['name'] for m in movies] != ['epic','mgs']):
        raise ValueError('Incomplete studio playback')
    shown = missed = 0
    if any('file' in movie for movie in movies):
        opened = [s for s in log.splitlines() if s.startswith('ENG_HVID ')]
        expected = [f"ENG_HVID file={m['name'].upper()}.HVD frames={m['frames']}" for m in movies]
        if opened != expected or any((m.get('file'), m.get('video'), m.get('audio'), m.get('fps')) !=
                                     (m['name'].upper()+'.HVD', 'MPG1', 'S16B', STUDIOS.rate) for m in movies):
            raise ValueError('Incorrect HVID files or N64 codecs')
    for i, movie in enumerate(movies):
        frames = movie['frames']
        result = re.fullmatch(rf'ENG_MOVIE end={i} presented=(\d+) dropped=(\d+) us=(\d+)', labels[2+2*i])
        if not result or labels[1+2*i] != f'ENG_MOVIE start={i} frames={frames}':
            raise ValueError('Unexpected studio order or frame count')
        count, drops, us = map(int, result.groups())
        if not count or count+drops != frames or abs(us/1e6-frames/STUDIOS.rate) > .25:
            raise ValueError('Incomplete movie or incorrect playback speed')
        shown += count
        missed += drops
    if shown+missed != STUDIOS.ticks:
        raise ValueError('Unexpected studio duration')
    return dict(segment=STUDIOS.name, ticks=STUDIOS.ticks, presented=shown, dropped=missed, ramBytes=memory)


ACTOR = struct.Struct('<I6H4B')
POSE_BYTES = 24
CAPTIONS = 11


@dataclass(frozen=True)
class Actor:
    header: tuple
    texture: bytes
    vertices: bytes
    faces: bytes
    poses: bytes


@dataclass(frozen=True)
class Opening:
    packet: bytes
    cameras: bytes
    captions: bytes
    font: bytes
    actors: tuple[Actor, ...]

    def manifest(self):
        return dict(segment=OPENING.name, ticks=OPENING.ticks, hz=OPENING.rate,
                    referenceFrames=OPENING.reference, source=sha256(self.packet).hexdigest(),
                    camera=sha256(self.cameras).hexdigest(), captions=sha256(self.captions).hexdigest(),
                    actors=[dict(kind=a.header[8], first=a.header[1], stop=min(a.header[2], OPENING.ticks),
                                 vertices=a.header[3], triangles=a.header[4], joints=a.header[5],
                                 mesh=sha256(a.vertices+a.faces).hexdigest(),
                                 motion=sha256(a.poses).hexdigest()) for a in self.actors])


def unpack(data):
    magic, length, ticks, count = struct.unpack_from('<4sIHH', data)
    if (len(data) != gears.INTRO_BYTES or magic != b'CIN2' or ticks < OPENING.ticks
            or count != 11 or length > len(data)-32768):
        raise ValueError('Unexpected campaign opening')
    offset = 12+ticks*POSE_BYTES
    cameras = data[12:12+OPENING.ticks*POSE_BYTES]
    captions = data[offset:offset+CAPTIONS*260]
    offset += len(captions)
    actors, pages = [], {}
    for _ in range(count):
        fields = ACTOR.unpack_from(data, offset)
        size, first, end, n, m, joints, frames, page, kind, image, step = fields
        expected = 1 if not step else (end-first+1)//2
        if (not 0 <= first < end <= ticks or not 0 < n <= 768 or not 0 < joints <= 128
                or step not in (0, 2) or frames != expected or image > 1 or page >= 9
                or size != 20+image*61952+20*n+12*m+frames*joints*POSE_BYTES or offset+size > length):
            raise ValueError(f'Invalid campaign actor {kind}')
        start = offset+20
        if image:
            pages[page] = data[start:start+61952]
            start += 61952
        vertices = data[start:start+20*n]
        faces = data[start+20*n:start+20*n+12*m]
        poses = data[start+20*n+12*m:offset+size]
        if page not in pages or any(max(face[:3]) >= n for face in struct.iter_unpack('<3H6B', faces)):
            raise ValueError(f'Invalid campaign surface {kind}')
        actors.append(Actor(fields, pages[page], vertices, faces, poses))
        offset += size
    if offset != length:
        raise ValueError('Campaign block size mismatch')
    return Opening(data, cameras, captions, data[-32768:], tuple(actors))


def opening():
    gears.require_game()
    from intro_ps1 import packet
    return unpack(packet(steps=True))


def gameplay_sounds(transition_ticks=0):
    """Yield original PCM for the score, ambience, contacts, prompt and both paths."""
    gears.require_game()
    import numpy as np
    import steps_audio as audio
    import path_ui
    scene = audio.Level(audio.ROOT, audio.wretch.SCENE, audio.wretch.SCENE_HASH)
    room = audio.Level(audio.ROOT, audio.ROOM, audio.ROOM_HASH)
    rate = audio.RATE
    bed = audio.background(scene,room)[round(audio.HANDOFF*rate):].copy()
    if transition_ticks:
        # In a timed recording the screen is black while PC music continues.
        # Keep live input immediate. Both versions use the same handoff sample.
        count = round(transition_ticks*rate/OPENING.rate)
        if count<512 or count>round(audio.LOAD_GAP*rate):
            raise ValueError('Invalid campaign loading interval')
        start = round((audio.HANDOFF-audio.MUSIC_START)*rate)
        lead = audio.wave(scene,'Music_Menu')[start:start+count].copy()
        lead[:512] *= np.linspace(0,1,512)
        lead[-512:] *= np.linspace(1,0,512)
        bed = np.concatenate((lead,bed))
    yield rate, bed
    yield rate//2, audio.ambient_samples(room)
    floor = audio.Level(audio.ROOT,audio.LEVEL,audio.LEVEL_HASH)
    for samples in audio.contact_samples(floor,audio.Level(audio.ROOT,*audio.BODY)):
        yield rate, samples
    yield rate, audio.wave(audio.Level(audio.ROOT,*audio.INTERFACE),'SplittingUp')*.62
    speech = audio.Level(audio.ROOT,audio.intro_captions.LOCALIZED,audio.intro_captions.CHECKSUM)
    for name in path_ui.LINES:
        yield rate, audio.wave(speech,name,export=path_ui.EXPORTS.get(name))*.9


def soundtrack():
    """Mix only the campaign opening, without the playback-rate correction specific to PS1."""
    gears.require_game()
    import numpy as np
    import steps_audio as audio
    scene = audio.Level(audio.ROOT, audio.wretch.SCENE, audio.wretch.SCENE_HASH)
    room = audio.Level(audio.ROOT, audio.ROOM, audio.ROOM_HASH)
    speech = audio.Level(audio.ROOT, audio.intro_captions.LOCALIZED, audio.intro_captions.CHECKSUM)
    tracks = [(0, 1., audio.background(scene, room))]
    for at, _, name, _ in audio.timed(audio.intro_captions.dialogue(scene)):
        tracks.append((at, .9, audio.wave(speech, name)))
    pcm = audio.mix(tracks, audio.RATE)[:round(OPENING.ticks*audio.RATE/OPENING.rate)]
    pcm[-512:] *= np.linspace(1, 0, 512)
    return audio.RATE, pcm


if __name__ == '__main__':
    manifest = opening().manifest()
    target = Path(__file__).resolve().parents[1]/'output/harness/opening.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(f"{OPENING.name} / {OPENING.ticks} ticks / {len(manifest['actors'])} actors / {target}")
