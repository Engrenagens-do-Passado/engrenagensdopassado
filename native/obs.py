"""Bind the supplied OBS take and foreground game controls to the 30 Hz PS1 clock."""
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
from gears import OBS_TICKS, HANDOFF_TICK, STEPS_TICKS

ROOT = Path(__file__).resolve().parents[1]
BUILD = Path('C:/dev/helworks/builds/helengine-ps1/engrenagens/obs')
VIDEO = 'obs/20261216-023338Z-obs-pc-91b82b7e929e.mp4'
CSV = 'inputs/20261216-023342372Z-gears.csv'
OFFSET_MS = 4150   # Median camera lag measured against the captured optical flow
GAMEPLAY = (2235,3504)
BUTTONS = ('space','e','r','shift','left_mouse','right_mouse','q','g')
PASSAGE_VIDEO = 'obs/20261216-132557Z-obs-pc-d9f4c21852ab.mp4'
PASSAGE_CSV = 'inputs/20261216-132615854Z-gears.csv'
PASSAGE_START = 98
PASSAGE_MS = 17795
PASSAGE_TICKS = 900
STEPS_VIDEO = 'obs/20261216-145049Z-obs-steps-pc-a27acf4a39fa.mp4'
STEPS_CSV = 'inputs/20261216-145056088Z-gears.csv'
STEPS_MS = 6725
# Half-open source ranges (60 Hz). Do not stretch pauses or loading over gameplay.
STEPS_SOURCE = 'obs/20261216-145049Z-obs-pc-fd6bc7fb1dd6.mp4'
STEPS_RANGES = ((3014,3541),(3670,6429),(6562,8242))
STEPS_PLAY_MS = round(STEPS_RANGES[-1][0]*1000/60)


def sticks(dx,dy):
    # Approximate camera gain in turn units per mouse count. Invert screen Y,
    # then compensate for Walk.Tick's radial dead zone and both rotation rates.
    x,y=dx*.67,-dy*1.28
    radius=math.hypot(x,y)
    if radius<.5:
        return 0,0
    scale=min(127,15+radius*113/127)/radius
    return round(x*scale),round(y*scale)


def button_mask(row):
    # Legacy CSVs have no Q/G columns. Preserve their six bits byte for byte.
    result=sum(int(row[k])<<i for i,k in enumerate(BUTTONS[:6]))
    if int(row.get('ctrl',0)):
        result|=8
    return result | int(row.get('q',0))<<6 | int(row.get('g',0))<<7


def timeline(rows, passage=False, steps=False, *, start_tick=0, uncut=False):
    """Sample a 30 Hz window, or an entire new take from F8 without old cuts."""
    if start_tick<0:
        raise ValueError('Negative start tick')
    count=STEPS_TICKS if steps else PASSAGE_TICKS if passage else OBS_TICKS
    offset=STEPS_MS-STEPS_PLAY_MS if steps else PASSAGE_MS-PASSAGE_START*1000 if passage else OFFSET_MS
    # Timings of the conversation and camera handoff belong to the old OBS
    # takes only. Applying them to a fresh capture can erase real Q/G inputs.
    if uncut:
        count=offset=0
    values=[[0,0,0,0,0] for _ in range(count)]
    until=0
    lx=ly=buttons=0
    last=-1
    for row in rows:
        ms=int(row['ms'])
        if ms<last:
            raise ValueError('Non-monotonic recording')
        last=ms
        tick=(ms+offset)*30//1000-start_tick
        if tick<0:
            if start_tick and tick>=-start_tick:
                lx,ly=127*int(row['move_x']),127*int(row['move_y'])
                buttons=button_mask(row)
            continue
        if tick>=count:
            if not uncut:
                break
            values.extend([0,0,0,0,0] for _ in range(tick+1-count))
            count=tick+1
        while until<tick:
            values[until][0:2]=lx,ly
            values[until][4]|=buttons
            until+=1
        lx,ly=127*int(row['move_x']),127*int(row['move_y'])
        buttons=button_mask(row)
        values[tick][2]+=int(row['mouse_dx'])
        values[tick][3]+=int(row['mouse_dy'])
        values[tick][4]|=buttons
    while until<count:
        values[until][0:2]=lx,ly
        values[until][4]|=buttons
        until+=1
    samples=[]
    payload=bytearray()
    for i,(x,y,dx,dy,keys) in enumerate(values):
        if uncut:
            rx,ry=sticks(dx*(1.35 if steps else 1.32 if passage else 1),dy)
        elif passage or steps:
            # During the route choice the PC mouse controls the menu.
            # Keep the original deltas for review, with no camera or action input.
            if (214<=i+start_tick<742 if steps else 355<=i+start_tick<853):
                rx=ry=0
                keys=keys&48 if steps and 496<=i+start_tick<550 else 0
            else:
                rx,ry=sticks(dx*(1.35 if steps else 1.32),dy)
        else:
            rx,ry=sticks(dx,dy) if GAMEPLAY[0]<=i+start_tick<GAMEPLAY[1] else (0,0)
        payload.extend(struct.pack('<4bB3x',x,y,rx,ry,keys))
        values_i=[x,y,rx,ry,keys,dx,dy]
        if not samples or samples[-1][1:]!=values_i:
            samples.append([i,*values_i])
    return bytes(payload),samples


def steps_track():
    source=ROOT/'footage'/STEPS_CSV
    if sha256(source.read_bytes()).hexdigest()!='42076538ea7dbbea15290514bccd297654a986d935cdac0a8c2d82cae5dfda45':
        raise ValueError('Unexpected first steps controls')
    with source.open(encoding='utf-8-sig',newline='') as stream:
        return timeline(csv.DictReader(stream),steps=True)


def prepare(cpu100=False, passage=False, steps=False):
    if steps:
        data,pad=steps_track()
        end=HANDOFF_TICK+STEPS_TICKS
        if sum(b-a for a,b in STEPS_RANGES)!=end*2 or STEPS_RANGES[-1][1]-STEPS_RANGES[-1][0]!=STEPS_TICKS*2:
            raise ValueError('OBS cut and game clock disagree')
        profile=dict(start=0,duration=end/30,video=STEPS_VIDEO,offsetMs=STEPS_MS,
                     source=dict(video=STEPS_SOURCE,frames=20657,ranges=STEPS_RANGES),
                     gameplay=(HANDOFF_TICK,end),
                     pad=[[0]*8]+[[HANDOFF_TICK+i,*axes] for i,*axes in pad],
                     cues=[[0,'Abertura'],[646,'Jack'],[HANDOFF_TICK,'Primeiros passos'],
                           [1705,'Avanço'],[1740,'Giro'],[1785,'Mira'],[1845,'Dom'],[2145,'Escolha'],[2185,'Combate'],[2390,'Saída'],[2420,'Salão']])
        build=BUILD.with_name('steps1x' if cpu100 else 'steps')
        (build/'steps.json').write_text(json.dumps(profile,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
        return data.ljust(OBS_TICKS*8,b'\0')
    if passage:
        source = ROOT/'footage'/PASSAGE_CSV
        if sha256(source.read_bytes()).hexdigest()!='5678049dd3a09ea007bd0f980974f096096b49c0f9629b22d99c2648b7e2f404':
            raise ValueError('Unexpected S02 controls')
        with source.open(encoding='utf-8-sig',newline='') as stream:
            data,pad=timeline(csv.DictReader(stream),True)
        profile=dict(start=PASSAGE_START,duration=PASSAGE_TICKS/30,video=PASSAGE_VIDEO,
                     offsetMs=PASSAGE_MS,gameplay=(0,PASSAGE_TICKS),pad=pad,
                     cues=[[0,'Cela'],[133,'Giro'],[177,'Mira'],[310,'Porta'],[355,'Segunda sala'],[853,'Saída']])
        build=BUILD.with_name('cross1x' if cpu100 else 'cross')
        (build/'passage.json').write_text(json.dumps(profile,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
        return data.ljust(OBS_TICKS*8,b'\0')
    if sha256((ROOT/'footage'/CSV).read_bytes()).hexdigest()!='f5be0d8e50a73dbf49249e250c3d2cb914abe12da5236b5c2e04c66e12a1c27f':
        raise ValueError('Unexpected input file')
    with (ROOT/'footage'/CSV).open(encoding='utf-8-sig',newline='') as stream:
        data,pad=timeline(csv.DictReader(stream))
    profile=dict(start=0,duration=120.05,video=VIDEO,offsetMs=OFFSET_MS,gameplay=GAMEPLAY,pad=pad,
                 cues=[[0,'Campanha'],[330,'Carregamento'],[540,'Abertura'],[2235,'Controle'],
                       [2286,'Avanço'],[2730,'Inclinação'],[3048,'Mira L2'],[3206,'Disparo R2'],[3504,'Pausa']])
    build=BUILD.with_name('obs1x') if cpu100 else BUILD
    (build/'obs.json').write_text(json.dumps(profile,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    return data
