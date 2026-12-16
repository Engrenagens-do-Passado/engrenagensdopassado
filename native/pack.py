from pathlib import Path
import sys, json, subprocess
from gears import blank_slot, require_game
require_game()
root,platform=map(Path,sys.argv[1:3])
# 16-bit 128x128 atlas. Top half contains 8 industrial tiles, lower half a 5x7 stencil.
import math, random, struct
rng=random.Random(735)
pixels=[0]*16384
def gray(x,y,v):
    v=min(31,max(1,int(v)))
    pixels[y*128+x]=v*1057
for tile in range(8):
    for y in range(32):
        for x in range(32):
            edge=min(x,31-x,y,31-y)
            v=16+rng.randrange(-2,3)
            if tile==0: v=16
            if tile==1: # stacked plates
                if y%8==0:v=8
                if y%8==1:v=22
                if 6<x<26 and 10<y<22:v=6 if y%3 else 12
            if tile==2:
                # Runtime texture. Preserve the RNG sequence for other tiles and audio.
                rng.randrange(-3,3)
                continue
            if tile==3: # paving
                if x%16==0 or y%16==0:v=10
                if x in (3,28) and 4<y<28:v=8 if y%3 else 18
                if 9<x<22 and 9<y<22:v-=3
            if tile==4: # cast metal
                v+=3 if y<5 else -2
                if x in (5,6,25,26):v-=5
                if y in (6,24):v=8
                if 13<x<18 and 6<y<24:v=21
            if tile==5: # tower
                if 3<x<28 and y%8 in (2,3,4):v=5 if x%6 else 12
                if x in (3,28):v=23
            if tile==6: # chevrons
                if (x+y)%16<8:v=4
            if tile==7:
                v=29 if 3<y<28 else 10
                if x%8==0:v=14
            if tile and edge<2:v=6 if edge==0 else 22
            if tile and x in (3,28) and y in (3,28):v=29
            gray(x+32*(tile%4),y+32*(tile//4),v)
glyphs={
'A':'0E11111F111111','B':'1E11111E11111E','C':'0F10101010100F','D':'1E11111111111E',
'E':'1F10101E10101F','F':'1F10101E101010','G':'0F10101711110F','H':'1111111F111111',
'I':'1F04040404041F','J':'0702020212120C','K':'11121418141211','L':'1010101010101F',
'M':'111B1515111111','N':'11191915131311','O':'0E11111111110E','P':'1E11111E101010',
'Q':'0E11111115120D','R':'1E11111E141211','S':'0F10100E01011E','T':'1F040404040404',
'U':'1111111111110E','V':'11111111110A04','W':'11111115151B11','X':'11110A040A1111',
'Y':'11110A04040404','Z':'1F01020408101F','0':'0E11131519110E','1':'040C040404040E',
'2':'0E11010204081F','3':'1E01010E01011E','4':'02060A121F0202','5':'1F10101E01011E',
'6':'0F10101E11110E','7':'1F010204080808','8':'0E11110E11110E','9':'0E11110F01011E',
'/':'01010204081010',':':'00040400040400','-':'0000001F000000','+':'0004041F040400',
'>':'00100804081000','<':'00010204020100','.':'00000000000606','!':'04040404040004'}
if '--menu' in sys.argv or '--marcus' in sys.argv or '--campaign' in sys.argv:
    glyphs['%']='19190204081313'
for ch,rows in glyphs.items():
    i=ord(ch)-32
    for y,bits in enumerate(bytes.fromhex(rows)):
        for x in range(5):
            if bits&(16>>x):gray(8*(i%16)+x,64+8*(i//16)+y,16)
if '--intro' in sys.argv or '--steps' in sys.argv:
    # Enable additive title fading only on the nontransparent glyph texels.
    for i in range(64*128,len(pixels)):
        if pixels[i]: pixels[i] |= 0x8000
if '--hall' in sys.argv:
    # Only the 5x7 glyphs for the launcher warning / fallback HUD are needed.
    if any(pixels[96*128:]):
        raise ValueError('Tour glyph outside the compact font')
    font = pixels[64*128:96*128]
    (root/'atlas.bin').write_bytes(bytes(sum(bool(v)<<k for k,v in enumerate(font[i:i+8]))
                                         for i in range(0,len(font),8)))
else:
    (root/'atlas.bin').write_bytes(struct.pack('<16384H',*pixels))
# Encode ten mono 11025 Hz effects as filter-0 ADPCM, 4096 bytes each.
bank=bytearray()
for cue in (() if '--hall' in sys.argv else range(1,11)):
    hz=(0,102,71,192,165,86,474,836,222,730,52)[cue]
    decay=(0,18,24,12,7,9,5,29,3,8,4)[cue]
    for block in range(256):
        samples=[]
        for j in range(28):
            t=(block*28+j)/11025
            phase=math.tau*t*hz
            n=rng.uniform(-1,1)
            v=math.sin(phase*(1+(.8 if cue in (6,9) else -.45)*t))
            if cue==8:v=math.sin(phase)+.6*math.sin(phase*2.14)+.32*math.sin(phase*3.74)+.26*n
            elif cue==3:v=math.sin(phase*(1+2*math.exp(-25*t)))+.86*n
            elif cue in (1,2,4,5,7,10):v+=n*(.48 if cue==2 else 1)
            samples.append(int(14500*v*math.exp(-decay*t)))
        shift=0
        while shift<12 and max(map(abs,samples))<(7<<(11-shift)):shift+=1
        bank.extend((shift,1 if block==255 else 0))
        q=[max(-8,min(7,round(v/(1<<(12-shift)))))&15 for v in samples]
        bank.extend(q[i]|q[i+1]<<4 for i in range(0,28,2))
if bank:
    (root/'audio.bin').write_bytes(bank)
menu='--menu' in sys.argv
if menu and ('--dev8' not in sys.argv or '--preview' in sys.argv):
    raise SystemExit('Use --menu with --dev8 only')
marcus='--marcus' in sys.argv
if marcus:
    if '--dev8' not in sys.argv or '--preview' in sys.argv:
        raise SystemExit('Use --marcus with --dev8 only')
    from marcus import package, PROP_PACKAGE, PROP_HASH
    package()
    if '--lancer' in sys.argv:
        package(PROP_PACKAGE,PROP_HASH)
if '--intro' in sys.argv or '--steps' in sys.argv:
    sys.path.insert(0,str(root.parent/'ue3-audit/deps'))
    from intro import verify
    verify()
(root/'gears.bin').write_bytes(blank_slot(menu,marcus,'--obs' in sys.argv,'--intro' in sys.argv,'--steps' in sys.argv,'--hall' in sys.argv,'--stream' in sys.argv))
files=['atlas.bin','gears.bin'] if '--hall' in sys.argv else ['atlas.bin','audio.bin','gears.bin']
if '--preview' in sys.argv:
    if '--dev8' not in sys.argv:
        raise SystemExit('Preview requires --dev8')
    from preview import surface
    image = Path(sys.argv[sys.argv.index('--preview')+1])
    (root/'preview.bin').write_bytes(surface(image))
    files.append('preview.bin')
if '--dev8' not in sys.argv: files.insert(0,'stage.bin')
(root/'declarations.json').write_text(json.dumps([dict(relativePath=f, sourcePath=str(root/f)) for f in files]))
subprocess.run([sys.executable,'-B',str(platform/'scripts/embed-authored-assets.py'),'--declarations',str(root/'declarations.json'),'--output-archive',str(root/'archive.bin'),'--output-assembly',str(root/'archive.s'),'--incbin-path','archive.bin'],check=True)
