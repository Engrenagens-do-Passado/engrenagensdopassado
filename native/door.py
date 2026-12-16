"""OBS 15:32:45. Preserve the old 840-tick conformance case independently."""
import csv
from hashlib import sha256
import json
import struct

import obs
from gears import DOOR_TICKS, HANDOFF_TICK

SOURCE = 'obs/20261216-183245Z-obs-pc-f4b3c5228738.mp4'
CSV = 'inputs/20261216-183248373Z-gears.csv'
CSV_SHA = '2399b39671f6092e26f347bb928f0cf6ffb51df83dbaf9716fb023931b6e948c'
FPS = 60
# Median offset from horizontal optical flow in four windows of the recording.
OFFSET_MS = 3030
PLAY = 4985
RANGES = ((1567,1567+HANDOFF_TICK*2),(PLAY,PLAY+DOOR_TICKS*2))


def controls(rows):
    origin=round(PLAY*1000/FPS)-OFFSET_MS
    local=(dict(r,ms=int(r['ms'])-origin) for r in rows if int(r['ms'])>=origin)
    raw,events=obs.timeline(local,steps=True,uncut=True)
    if len(raw)<DOOR_TICKS*8:
        raise ValueError('Incomplete door controls')
    data=bytearray()
    pad=[[0]*8]
    index=0
    for tick in range(DOOR_TICKS):
        while index+1<len(events) and events[index+1][0]<=tick:
            index+=1
        _,x,y,_,_,keys,dx,dy=events[index]
        # Mouse gain fitted at the cell, the return of control after Dom and
        # the turn back towards the door. Do not override positions or buttons.
        gain=1.02 if tick<725 else 1.13 if tick<1610 else 1.35
        rx,ry=obs.sticks(dx*gain,dy)
        if 230<=tick<725:
            rx=ry=0
            keys=keys&48 if 514<=tick<549 else 0
        data.extend(struct.pack('<4bB3x',x,y,rx,ry,keys))
        sample=[x,y,rx,ry,keys,dx,dy]
        if pad[-1][1:]!=sample:
            pad.append([HANDOFF_TICK+tick,*sample])
    return bytes(data),pad


# Keep the actual keyboard separate from the converted DualShock axes.
# Independent WASD bits retain opposite directions and Ctrl never lights Shift.
KEYS=('q','w','e','r','a','s','d','g','shift','space','left_mouse','right_mouse')


def keyboard(rows):
    result=[[0,0]]
    for row in rows:
        frame=(int(row['ms'])+OFFSET_MS)*FPS//1000
        mask=sum(int(row[k])<<i for i,k in enumerate(KEYS))
        if frame==result[-1][0]:
            result[-1][1]=mask
        elif mask!=result[-1][1]:
            result.append([frame,mask])
    return result


def recording():
    file=obs.ROOT/'footage'/CSV
    if sha256(file.read_bytes()).hexdigest()!=CSV_SHA:
        raise ValueError('Unexpected door recording')
    with file.open(encoding='utf-8-sig',newline='') as stream:
        rows=list(csv.DictReader(stream))
    return rows


def prepare(cpu100=False):
    rows=recording()
    data,pad=controls(rows)
    end=HANDOFF_TICK+DOOR_TICKS
    profile=dict(start=0,duration=end/30,video=SOURCE,offsetMs=OFFSET_MS,
                 source=dict(video=SOURCE,frames=23664,ranges=RANGES),
                 gameplay=(HANDOFF_TICK,end),pad=pad,keyboard=keyboard(rows),
                 cues=[[0,'Abertura'],[HANDOFF_TICK,'Cela'],[HANDOFF_TICK+522,'Combate'],
                       [HANDOFF_TICK+815,'Salão'],[HANDOFF_TICK+1096,'Q · Olhar'],
                       [HANDOFF_TICK+1794,'G · Objetivo'],[HANDOFF_TICK+1990,'E · Porta']])
    folder=obs.BUILD.with_name('door1x' if cpu100 else 'door')
    (folder/'door.json').write_text(json.dumps(profile,separators=(',',':')),encoding='ascii')
    return data
