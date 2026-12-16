"""Read PC menu art, cues and music before encoding them for the target."""
from math import atan2, cos, hypot
import struct
from PIL import Image
from gears import art

FILTER = Image.Resampling.LANCZOS


def cover_tile():
    # The shared atlas leaves tile 2 blank in every on-disk build.
    grain = art('Menu/T_UI_Menu_Textural').getchannel('A').resize((32,32),FILTER)
    values = []
    for y in range(32):
        for x in range(32):
            v = 13 + grain.getpixel((x,y))//43
            if y<4: v=21
            if 21<y<28: v=6 if (x+y)%12<6 else 19
            if x in (4,27): v-=5
            if min(x,y,31-x,31-y)<2: v=8
            if x in (3,28) and y in (3,28): v=29
            values.append(v*1057)
    return struct.pack('<1024H', *values)


def mask(name, size, color=(255, 255, 255), crop=False):
    alpha = art(name).getchannel('A')
    if crop:
        alpha = alpha.crop(alpha.getbbox())
    result = Image.new('RGBA', size, color)
    result.putalpha(alpha.resize(size, FILTER))
    return result


def backdrop(title):
    # The PC background has black padding above and below the artwork.
    src = art('Menu/UI-menu-main-background').crop((0, 162, 1024, 882)).convert('RGB')
    if title:
        src = src.crop((0, 36, 920, 684))
    src = src.resize((320, 188), FILTER)
    grunge = art('Menu/T_UI_Menu_Textural').getchannel('A').resize(src.size, FILTER)
    frame = Image.new('RGB', (320, 240))
    for y in range(188):
        for x in range(320):
            r, g, b = src.getpixel((x, y))
            grain = grunge.getpixel((x, y))
            edge = min(y, 187-y)
            opacity = min(1, max(0, (edge-4+grain/12)/7))
            # Graded red and darkened centre for a low-resolution text overlay.
            cx = max(0, 1-abs(x-160)/125)
            cy = max(0, 1-abs(y-92)/70)
            shade = opacity * (1-.46*cx*cy)
            red = r*(.80 if title else .69) + grain*.36
            if title:
                red += grain*.26 + (r*.26 if y>125 else 0)
            frame.putpixel((x, y+26), (int(red*shade), int(g*.6*shade), int(b*.59*shade)))
    return frame.convert('RGBA')


def letters(page):
    # Glyphs in the supplied Chrom24 atlas use variable advances. Slice at
    # empty columns, then place in uniform cells for the runtime text renderer.
    src = art('Fontes/WarfareFonts/WarfareFonts_Chrom24__Texture2D_1').getchannel('A')
    def row(y):
        strip = src.crop((0, y, 512, y+31))
        cells = []
        start = None
        for x in range(513):
            if x<512 and strip.crop((x,0,x+1,31)).getbbox():
                if start is None:
                    start = x
            elif start is not None:
                glyph = strip.crop((start,0,x,31))
                cells.append(glyph.crop(glyph.getbbox()))
                start = None
        return cells
    a,b,c = row(0),row(34),row(68)
    glyphs = b[9:24] + c[:11] + a[15:23] + b[:2]
    if len(glyphs)!=36:
        raise ValueError('Unexpected Chrom24 texture layout')
    for index, letter in enumerate(glyphs):
        for y, w, h in [(120,6,8),(154,5,6)]:
            width = max(2,round(w*min(1,letter.width/13)))
            alpha = letter.resize((width,h),FILTER).point(lambda x: min(255, x*(1.55 if h==8 else 1.68)))
            img = Image.new('RGBA',(width,h),'white')
            img.putalpha(alpha)
            page.paste(img,(index%16*9+(w-width)//2,y+index//16*11))


def sprites():
    page = Image.new('RGBA',(256,256))
    page.paste(mask('Menu/gears',(132,42),crop=True),(0,0))
    button = art('Menu/T_UI_masterLI').resize((112,12), FILTER)
    for selected in (0,1):
        bg = Image.new('RGBA',(112,12),(26,9,8,255) if selected else (12,6,5,255))
        if selected:
            bg.alpha_composite(mask('Menu/T_UI_Main_Hover',(112,12),(64,46,42)))
            tone = button.copy()
            # A darker red fill keeps white type legible during the highlight pulse.
            tone.putalpha(button.getchannel('A').point(lambda a:a if a>155 else a*.48))
            bg.alpha_composite(tone)
        else:
            bg.putalpha(button.getchannel('A').point(lambda x: min(255, x*4)))
            bg.paste((73,26,19,255),(3,0,110,1))
        page.paste(bg,(140,0 if selected else 14))
    page.paste(mask('Menu/T_UI_Main_WhiteLine01',(112,6)),(140,28))
    for i,suffix in enumerate(('ArrowL','ArrowR','SliderTick','SliderMinus','SliderPlus')):
        page.paste(mask('Opcoes/T_UI_Options'+suffix,(8,8),crop=True),(140+i*10,36))
    page.paste(mask('Opcoes/T_UI_OptionsSliderBar',(76,6),crop=True),(140,48))
    # The original has faint noise below the bottom line. Trim to the actual
    # outline so stretching across six entries keeps it outside the last row.
    border = art('Menu/T_UI_masterBox').getchannel('A').crop((3,3,239,116))
    frame = Image.new('RGBA',(240,60),'white')
    frame.putalpha(border.resize(frame.size,FILTER))
    page.paste(frame,(0,58))
    letters(page)
    page.paste(mask('Menu/T_UI_Main_Box',(94,48)),(156,120))
    page.paste(mask('Menu/T_UI_masterTopLine',(180,10),crop=True),(0,216))
    page.paste(mask('Menu/T_UI_Main_GoWLogoSM',(79,24),crop=True),(160,180))
    return page


def difficulty():
    cards = Image.new('RGBA',(128,240))
    for i, suffix in enumerate(('Normal','Hard','Insane')):
        img = art('Outros/WarfareUISkin/UI_Difficulty_'+suffix)
        img = img.crop((0,0,512,328)).resize((128,80),FILTER)
        # Preserve the ragged edge. Lift the shadows before quantizing to 5 bits.
        r,g,b,a = img.split()
        curve = [round(255*(x/255)**.80) for x in range(256)]
        cards.paste(Image.merge('RGBA',(r.point(curve),g.point(curve),b.point(curve),a)),(0,80*i))
    return cards


def effects():
    page = Image.new('RGBA',(256,256))
    # Transition layers are RGB luminance masks with opaque alpha.
    for i in range(8):
        name = 'Menu/Transicoes/UI_Transition_%03d' % (i+1)
        if i==6:
            name += '_stretchy'
        a = art(name).convert('L').resize((124,24), FILTER)
        page.paste(a.convert('RGBA'),(128*(i%2),24*(i//2)))
    flare = art('Menu/Transicoes/UI_Transition_Glow01').convert('L')
    page.paste(flare.resize((128,24),FILTER).convert('RGBA'),(0,96))
    omen = art('Outros/WarfareUISkin/T_UI_GameOver_Omen')
    red = omen.getchannel('R').point(lambda x:min(255,x*1.4))
    page.paste(Image.merge('RGBA',(red,red,red,omen.getchannel('A'))).crop((0,0,750,512))
               .resize((168,120),FILTER),(0,128))
    # A shaded eight-tooth ring with an open centre, rotated by the GPU.
    for y in range(40):
        for x in range(40):
            u,v = x-19.5,y-19.5
            r = hypot(u,v)
            outside = 16.4+min(3,max(0,6*cos(8*atan2(v,u))))
            if 10.8<=r<outside:
                luma = 245 if r<12 or 13.3<r<14.3 else 128 if r<13 else 204
                luma -= (13*x+7*y)%37
                page.putpixel((176+x,128+y),(luma,luma,luma,255))
    # Soft, irregular pools of light behind the menu.
    grain = art('Menu/T_UI_Menu_Textural').getchannel('A').resize((76,76),FILTER)
    for y in range(76):
        for x in range(76):
            r = hypot(x-37.5,y-37.5)/38
            v = int(max(0,1-r)**1.7*(160+grain.getpixel((x,y))*.36))
            page.putpixel((176+x,176+y),(v,v,v,255))
    return page


def encode(image, transparent, blend=False):
    # Texel zero is transparent, 0x8000 is black in an opaque PS1 primitive.
    out = bytearray()
    bayer = (0,4,1,5,6,2,7,3)
    for i,(r,g,b,a) in enumerate(struct.iter_unpack('4B',image.tobytes())):
        if transparent and a<44:
            word = 0
        else:
            d = bayer[i%4+4*((i//image.width)&1)] if not transparent else 0
            def channel(c):
                return min(31, (c*a//255+d)>>3)
            word = channel(r) | channel(g)<<5 | channel(b)<<10 or 0x8000
            if blend:
                word |= 0x8000
        out.extend(struct.pack('<H',word))
    return out


def layers():
    return backdrop(True), backdrop(False), sprites(), difficulty(), effects()


def runtime_layers():
    # Same order as menu::load. STP takes effect on semi-transparent primitives only.
    return b''.join(encode(image, i >= 2, i >= 2) for i, image in enumerate(layers()))


def cue_samples():
    """Resolve each UI SoundCue to its actual wave in the installed package."""
    from gears import MENU_CUES
    from steps_audio import INTERFACE, Level, wave
    package = Level(package=INTERFACE[0], checksum=INTERFACE[1])
    cues = {name:i for i,(kind,name,*_) in package.objects.items() if kind=='SoundCue'}
    for cue, size in MENU_CUES:
        # MenuChoose01Cue points to MenuChoose02. Following FirstNode also
        # distinguishes the two directions of navigation and slider changes.
        props, _ = package.properties(cues[cue])
        index = props['FirstNode']
        kind, name, *_ = package.objects[index]
        if kind != 'SoundNodeWave':
            raise ValueError('Unsupported menu cue: '+cue)
        stereo = wave(package, name, 44100, export=index, stereo=True)
        gain = .9 * props.get('VolumeMultiplier', .75)
        yield cue, size, stereo, gain


def runtime_effects():
    from steps_audio import adpcm
    planes = []
    for cue, size, stereo, gain in cue_samples():
        for samples in stereo.T:
            plane = adpcm(samples*gain)
            if len(plane) != size:
                raise ValueError('Unexpected menu cue duration: '+cue)
            planes.append(plane)
    return b''.join(planes)


def music_samples():
    from steps_audio import Level, wave
    from wretch import SCENE, SCENE_HASH
    scene = Level(package=SCENE, checksum=SCENE_HASH)
    return wave(scene, 'Music_Menu')


def runtime_music():
    from gears import MENU_MUSIC_BYTES
    from steps_audio import adpcm
    music = adpcm(music_samples(), stream=True)
    if len(music) != MENU_MUSIC_BYTES:
        raise ValueError('Unexpected Music_Menu duration')
    return music
