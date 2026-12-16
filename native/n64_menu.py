"""Nintendo 64 cartridge layout for the shared campaign front end."""
import re
import struct
import subprocess

import numpy as np

import gears

HEADER = 512
SLOTS = {'menu.bin': HEADER + gears.MENU_BYTES, 'score.wav64': 6144*1024}
SLOTS.update({f'cue{i}.wav64': 48*1024 for i in range(1, 7)})


def rgba16(image):
    # FMT_RGBA16 only has a cutout bit. Preserve the font's fractional
    # coverage in RGB so neighboring strokes stay distinguishable.
    r, g, b, a = np.asarray(image, dtype=np.uint16).transpose(2, 0, 1)
    r, g, b = (channel*a//255 >> 3 for channel in (r,g,b))
    words = r << 11 | g << 6 | b << 1 | (a >= 44)
    return words.astype('>u2').tobytes()


def game_hud():
    """One intensity blit per translated message, plus the original HUD layers."""
    from PIL import Image, ImageDraw
    import marcus
    import path_ui
    atlas = marcus.aim_hud()
    if len(atlas)!=4+64*54*2 or atlas[:4]!=b'HUD1':
        raise ValueError('Unexpected campaign HUD atlas')
    words = np.frombuffer(atlas,'<u2',offset=4)
    r,g,b = ((words>>shift)&31 for shift in (0,5,10))
    data = bytearray(((r<<11)|(g<<6)|(b<<1)|(words!=0)).astype('>u2').tobytes())
    labels = path_ui.labels_for(triggers=('Z','R'),buttons=('D ↓','D ↑','B'))
    font = path_ui.route_font()
    header = bytearray(struct.pack('>4sI',b'HUD2',len(labels)))
    for text,cx,cy in labels:
        lines = path_ui.captions.wrap(text,font)
        width = (max(round(font.getlength(line)) for line in lines)+11)&~7
        height = len(lines)*13
        x,y = cx-width//2,cy+13-height
        if min(x,y)<0 or x+width>320 or y+height>240:
            raise ValueError('N64 route prompt exceeds safe area')
        header.extend(struct.pack('>4H',width,height,x,y))
        image = Image.new('L',(width,height))
        draw = ImageDraw.Draw(image)
        for row,line in enumerate(lines):
            draw.text((width//2,13*row+10),line,fill=255,font=font,anchor='ms')
        data.extend(image.tobytes())
    if len(header)!=160 or len(header)+len(data)>64*1024:
        raise ValueError('Oversized campaign HUD')
    return bytes(header+data)


def input_track(replay):
    # Match the PC menu markers in campaign_review. Navigation transitions
    # change page six ticks after the press. Only test sessions supply inputs.
    track = bytearray(HEADER-16)
    if replay:
        start = 60
        track[start] = 1
        for frame in (630, 710, 830):
            track[start + (frame-463+1)//2 - 6] = 1
        track[start + (1158-463+1)//2 - 50] = 2
        track[start + (1158-463+1)//2] = 1
    return bytes(track)


def check_menu(log, capture=False):
    """The replay must select Hardcore and finish the menu before the first prison frame."""
    expected = [(str(tick),'A' if command==1 else 'DOWN') for tick,command in enumerate(input_track(True)) if command]
    if re.findall(r'^ENG_MENU_CMD tick=(\d+) key=(\w+)$',log,re.M)!=expected:
        raise ValueError('Incorrect N64 menu commands')
    events = re.findall(r'^ENG_MENU (?:ready=1 page=0 replay=1|page=(\d+) row=0 tick=\d+|'
                        r'card=(\d+) tick=\d+|end difficulty=(\d+) ticks=(\d+) shown=(\d+))$', log, re.M)
    if (len(events)!=8 or [page for page,*_ in events] != ['', '1','2','11','12','','13','']
            or events[5][1]!='1' or events[-1][2]!='1' or 'ENG_MENU_STATS ' not in log):
        raise ValueError('Incorrect menu replay or difficulty')
    ticks, shown = map(int, events[-1][3:])
    markers = ['ENG_STUDIOS end','ENG_MENU ready=', 'ENG_MENU end ', 'ENG_SEGMENT start=opening']
    offsets = [log.find(label) for label in markers]
    if not 0 < shown <= ticks or offsets[0] < 0 or offsets!=sorted(offsets):
        raise ValueError('Missing handoff from the menu to the opening')
    report = dict(ticks=ticks, presented=shown, dropped=ticks-shown, difficulty=1)
    if capture:
        stamps = re.findall(r'^ENG_MENU_TIME (\w+) ([\d.]+)$', log, re.M)
        if [page for page,_ in stamps]!=['1','2','11','12','13','opening']:
            raise ValueError('Missing menu capture marker')
        times = [float(seconds) for _,seconds in stamps]
        if times[0]<=0 or any(a>=b for a,b in zip(times,times[1:])):
            raise ValueError('Invalid menu capture clock')
        buttons = [float(s) for s in re.findall(r'^ENG_BUTTON_TIME ([\d.]+)$',log,re.M)]
        if (len(buttons)!=len(expected) or buttons[0]<=0 or buttons[-1]>=times[-1]
                or any(a>=b for a,b in zip(buttons,buttons[1:]))):
            raise ValueError('Missing N64 menu input timing')
        shots = [[int(t), float(stamp)] for t, stamp in
                 re.findall(r'^ENG_SHOT_TIME (\d+) ([\d.]+) \d+$',log,re.M)]
        if shots:
            report['shots'] = shots
        report['times'] = times
        report['buttons'] = [[stamp,key] for stamp,(_,key) in zip(buttons,expected)]
    return report


def payload(wave64, replay):
    from menu_assets import layers, cue_samples, music_samples
    art = b''.join(rgba16(page) for page in layers())
    if len(art) != gears.MENU_BYTES:
        raise ValueError('Unexpected N64 menu atlas dimensions')
    header = struct.pack('>4s3I', b'MNU1', len(art), HEADER, int(replay))
    data = {'menu.bin': header + input_track(replay) + art,
            'score.wav64': wave64(22050, music_samples())}
    for i, (_, _, stereo, gain) in enumerate(cue_samples(), 1):
        # Keep UI sounds inside the same 32 kHz mixer budget as the movie and score.
        mono = subprocess.check_output(['ffmpeg','-nostdin','-v','error','-f','f32le','-ar','44100',
            '-ac','2','-i','pipe:0','-ar','22050','-ac','1','-f','f32le','pipe:1'],
            input=stereo.astype('<f4',copy=False).tobytes())
        data[f'cue{i}.wav64'] = wave64(22050, np.frombuffer(mono,'<f4')*gain)
    if data.keys() != SLOTS.keys() or any(len(blob)>SLOTS[name] for name,blob in data.items()):
        raise ValueError('Invalid N64 menu cartridge payload')
    return data
