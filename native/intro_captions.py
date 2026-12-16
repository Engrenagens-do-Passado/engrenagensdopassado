"""Read the prison dialogue from the installed game and typeset it for PS1."""
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from prison_ue3 import Level, word

LOCALIZED = 'Maps/SP_Prison/SP_Prison_Cine_Start_LOC_int.war'
CHECKSUM = '19cfa1f89290b5847f1ccab3e828fab86691346c40ddceb1aae1bf94ef3a7374'
TRANSLATION = Path(__file__).resolve().parents[1]/'references/entrada/intro.pt-BR.json'
COUNT = 11
CAPTION = struct.Struct('<HH64I')
FONT_BYTES = 128*128*2


def dialogue(scene):
    """Dom's cues and Marcus's final response come from FaceFX, the rest from Sound."""
    speech = Level(package=LOCALIZED,checksum=CHECKSUM)
    waves = {name:i for i,(kind,name,*_) in speech.objects.items() if kind=='SoundNodeWave'}
    cues = []
    for j in (1668,1669):
        data = scene.objects[j][3]
        pos = 64
        for _ in range(word(data,60)):
            at, = struct.unpack_from('<f',data,pos+24)
            name = None
            while scene.names[word(data,pos)]!='None':
                if scene.names[word(data,pos)]=='FaceFXSeqName':
                    name = data[pos+28:pos+24+word(data,pos+16)-1].decode('ascii')
                pos += 24+word(data,pos+16)
            pos += 8
            cues.append((at,name))
    data = scene.objects[1690][3]
    for k in range(word(data,28)):
        at, = struct.unpack_from('<f',data,56+k*120)
        sound = scene.objects[word(data,140+k*120)]
        cues.append((at,sound[1].removesuffix('Cue')))
    if len(cues)!=COUNT or len(set(name for _,name in cues))!=COUNT:
        raise ValueError('Unexpected prison dialogue tracks')
    result = []
    for at,name in sorted(cues):
        index = waves[name]
        props,_ = speech.properties(index)
        raw = speech.objects[index][3]
        if speech.names[word(raw,4)]!='SpokenText' or not props.get('Subtitles'):
            raise ValueError(f'No spoken text for {name}')
        text = raw[32:31+props['SpokenText']].decode('cp1252')
        result.append((at,props['Duration'],name,text))
    return result


def wrap(text,font):
    def width(s):
        return sum(round(font.getlength(c)) for c in s)
    if width(text)<=288:
        return [text]
    words = text.split()
    lines = min(([' '.join(words[:i]),' '.join(words[i:])] for i in range(1,len(words))),
                key=lambda pair:max(map(width,pair)))
    if max(map(width,lines))>288:
        raise ValueError('Caption too wide for the PS1 frame')
    return lines


def typeset(cues,fps,translation=TRANSLATION):
    local = json.loads(translation.read_text(encoding='utf-8-sig')) if translation and translation.exists() else {}
    if local and set(local)!={row[2] for row in cues}:
        raise ValueError('Translation does not match the eleven prison dialogue cues')
    # Only upload the glyphs used by this session. The last 32 KiB of the
    # launcher slot serve as upload scratch and immediately return to the pool.
    for name in ('arialbd.ttf','LiberationSans-Bold.ttf','DejaVuSans.ttf'):
        try:
            font = ImageFont.truetype(name,12,layout_engine=ImageFont.Layout.BASIC)
            break
        except OSError:
            continue
    else:
        raise ValueError('A Latin font is required for PS1 captions (Arial, Liberation Sans or DejaVu Sans)')
    atlas = Image.new('L',(128,128))
    cells = {}
    records = bytearray()
    for i,(at,length,name,original) in enumerate(cues):
        text = local.get(name,original)
        lines = wrap(text,font)
        start = round(at*fps)
        stop = round((at+max(1.05,length+.15))*fps)
        if i+1<len(cues):stop = min(stop,round(cues[i+1][0]*fps)-1)
        positions = []
        # DuckStation's active display ends at row 231 in this video mode.
        for line,top in zip(lines,[214] if len(lines)==1 else [202,215],strict=True):
            advances = [round(font.getlength(c)) for c in line]
            x = (320-sum(advances))//2
            for char,advance in zip(line,advances):
                if char!=' ':
                    if char not in cells:
                        index = len(cells)
                        cells[char] = index
                        if index>=90 or advance>12:
                            raise ValueError('Subtitle alphabet exceeds the glyph atlas')
                        cell = Image.new('L',(12,14))
                        ImageDraw.Draw(cell).text((0,1-font.getbbox('É')[1]),char,font=font,fill=255)
                        atlas.paste(cell,(12*(index%10),14*(index//10)))
                    positions.append(x | top<<16 | cells[char]<<24)
                x += advance
        if not 0<len(positions)<=64 or stop<=start:
            raise ValueError(f'Invalid subtitle for {name}')
        records += CAPTION.pack(start,stop,*positions,*([0]*(64-len(positions))))
    # Alpha becomes grayscale against the black letterbox. Zero is transparent.
    pixels = (np.asarray(atlas,dtype=np.uint16)>>3)*0x421
    return bytes(records),pixels.astype('<u2').tobytes()
