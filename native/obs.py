"""Bind the supplied OBS take and foreground game controls to the 30 Hz PS1 clock."""
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
from gears import OBS_TICKS

ROOT = Path(__file__).resolve().parents[1]
BUILD = Path('C:/dev/helworks/builds/helengine-ps1/engrenagens/obs')
VIDEO = 'obs/20261216-023338Z-obs-pc-91b82b7e929e.mp4'
CSV = 'inputs/20261216-023342372Z-gears.csv'
OFFSET_MS = 4150   # Median camera lag measured against the captured optical flow
GAMEPLAY = (2235,3504)
BUTTONS = ('space','e','r','shift','left_mouse','right_mouse')


def sticks(dx,dy):
    # Approximate camera gain in turn units per mouse count. Invert screen Y,
    # then compensate for Walk.Tick's radial dead zone and both rotation rates.
    x,y=dx*.67,-dy*1.28
    radius=math.hypot(x,y)
    if radius<.5:
        return 0,0
    scale=min(127,15+radius*113/127)/radius
    return round(x*scale),round(y*scale)


def timeline(rows):
    values=[[0,0,0,0,0] for _ in range(OBS_TICKS)]
    until=0
    lx=ly=buttons=0
    last=-1
    for row in rows:
        ms=int(row['ms'])
        if ms<last:
            raise ValueError('Non-monotonic recording')
        last=ms
        tick=(ms+OFFSET_MS)*30//1000
        if tick>=OBS_TICKS:
            break
        while until<tick:
            values[until][0:2]=lx,ly
            values[until][4]|=buttons
            until+=1
        lx,ly=127*int(row['move_x']),127*int(row['move_y'])
        buttons=sum(int(row[k])<<i for i,k in enumerate(BUTTONS))
        values[tick][2]+=int(row['mouse_dx'])
        values[tick][3]+=int(row['mouse_dy'])
        values[tick][4]|=buttons
    while until<OBS_TICKS:
        values[until][0:2]=lx,ly
        values[until][4]|=buttons
        until+=1
    samples=[]
    payload=bytearray()
    for i,(x,y,dx,dy,keys) in enumerate(values):
        rx,ry=sticks(dx,dy) if GAMEPLAY[0]<=i<GAMEPLAY[1] else (0,0)
        payload.extend(struct.pack('<4bB3x',x,y,rx,ry,keys))
        values_i=[x,y,rx,ry,keys,dx,dy]
        if not samples or samples[-1][1:]!=values_i:
            samples.append([i,*values_i])
    return bytes(payload),samples


def prepare(cpu100=False):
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
