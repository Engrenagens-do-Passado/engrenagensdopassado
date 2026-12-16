"""Pack the localized fork in the unused end of the 30 Hz controller slot."""
import json
from pathlib import Path
import re
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from gears import OBS_BYTES, STEPS_TICKS, DOOR_TICKS
import intro_captions as captions

LOCAL = captions.TRANSLATION.with_name('prison.pt-BR.json')
# Several SoundNodeWaves share the name Dom_E3. Keep the text and the
# response heard on the PC route tied to the same localized export.
EXPORTS = {'Dom_E3':19, 'MARCUS_E3_07A':162}
# The original translation key names a placeholder with identical spoken text.
OLD_COMBAT_KEY = 'Marcus_PrisonV2_02LetsTakeThePrisonBlocks'
LINES = ('Dom_Prison_12TwoOptions', 'MARCUS_E3_07A',
         'Dom_E3', 'Marcus_PrisonE3_02LetsTakeQuarters', 'Dom_Prison_14Smart')


def dialogue(translation=LOCAL):
    if translation and translation.is_file():
        local = json.loads(translation.read_text(encoding='utf-8-sig'))
        if OLD_COMBAT_KEY in local and LINES[1] not in local:
            local[LINES[1]] = local.pop(OLD_COMBAT_KEY)
    else:
        local = {}
    level = captions.Level(package=captions.LOCALIZED,checksum=captions.CHECKSUM)
    text = {}
    for index,(kind,name,_,raw,*_) in level.objects.items():
        if kind=='SoundNodeWave' and name in LINES and index==EXPORTS.get(name,index):
            text[name]=re.search(rb'[ -~]{12,}',raw[:400])[0].decode('ascii')
    if set(text)!=set(LINES) or (local and set(local)!=set(LINES)):
        raise ValueError('Unexpected prison route dialogue')
    if local:
        question=local[LINES[0]]
    else:
        question=re.split(r'(?=through the guards|Or we can)|(?<=and )(?=get right)',text[LINES[0]])
    if len(question)!=4:
        raise ValueError('Expected four parts to the route question')
    return [s.strip() for s in question]+[local.get(key,text[key]) for key in LINES[1:]]


def labels_for(translation=LOCAL, triggers=('L2','R2'), buttons=('R3','SELECT','QUADRADO')):
    # Layout ID and anchor are shared with path.inc. Keep the modal below the HUD.
    labels=[('Saia da área das celas.',160,56),('ESCOLHA O CAMINHO',160,60),
            ('COMBATE',111,77),('TREINAMENTO',209,77),(triggers[0],111,92),(triggers[1],209,92)]
    labels.extend((s,160,210) for s in dialogue(translation))
    labels.extend([(f'Segure {buttons[0]} para ver a ação.',160,56),
                   ('Abra a porta emperrada.',160,56),
                   (f'Segure {buttons[1]} para ver o objetivo.',160,72),
                   (f'{buttons[2]}   Abrir a porta',160,190),
                   ('Porta aberta.',160,56)])
    return labels


def route_font():
    for name in ('arialbd.ttf','LiberationSans-Bold.ttf','DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name,11,layout_engine=ImageFont.Layout.BASIC)
        except OSError:
            continue
    raise ValueError('Latin font required for route captions')


def pack(track, translation=LOCAL, triggers=('L2','R2')):
    if len(track)==DOOR_TICKS*8:
        # Keep the 8-byte input ABI and hash on the console, but omit padding
        # in the launcher slot so the complete UI still fits in the same bank.
        if any(a or b or c for a,b,c in struct.iter_unpack('<5x3B',track)):
            raise ValueError('Nonzero input padding')
        controls=struct.pack('<4sI',b'DOR1',DOOR_TICKS)+b''.join(
            track[i:i+5] for i in range(0,len(track),8))
    elif len(track)==OBS_BYTES and not any(track[STEPS_TICKS*8:]):
        controls=track[:STEPS_TICKS*8]
    else:
        raise ValueError('No space for route captions')
    font=route_font()
    atlas=Image.new('L',(256,64))
    draw=ImageDraw.Draw(atlas)
    records=bytearray()
    cells={}
    labels=labels_for(translation,triggers)
    for i,(s,cx,cy) in enumerate(labels):
        lines=captions.wrap(s,font)
        positions=[]
        for j,line in enumerate(lines):
            y=cy+13*(j+1-len(lines))
            advances=[round(font.getlength(c)) for c in line]
            x=cx-sum(advances)//2
            for c,w in zip(line,advances):
                if c!=' ':
                    if c not in cells:
                        k=len(cells)
                        if k>=84 or w>12:
                            raise ValueError('Route font exceeds the 4-bit texture page')
                        cells[c]=k
                        draw.text((12*(k%21),14*(k//21)+2-font.getbbox('A')[1]),c,font=font,fill=255)
                    positions.append(x | y<<16 | cells[c]<<24)
                x+=w
        if not 0<len(positions)<=64:
            raise ValueError('Route caption too long')
        records+=captions.CAPTION.pack(len(positions),len(lines),*positions,*([0]*(64-len(positions))))
    pixels=(np.asarray(atlas,dtype=np.uint16)>>4)
    words=sum(pixels[:,i::4]<<(4*i) for i in range(4))
    words[63,:16]=np.arange(16)*2*0x421
    data=controls+struct.pack('<4sI',b'UI02',len(labels))+records+words.astype('<u2').tobytes()
    # Live campaign and long take reach the flyby. Preserve the short fixture's padding.
    if len(track)==DOOR_TICKS*8 or not any(controls):
        from interest import flyby
        data+=flyby().packet()
    if len(data)>OBS_BYTES:
        raise ValueError('Route UI exceeded input slot')
    return data.ljust(OBS_BYTES,b'\0')
