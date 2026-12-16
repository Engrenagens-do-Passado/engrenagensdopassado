"""Industrial tiles, stencil and mono effects shared by the two Bastião builds."""
import math
import random


def make_atlas(with_percent=False):
    # Keep the random stream for the effects identical to the original PS1 build.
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
    from hud_font import glyphs
    for ch,rows in glyphs(with_percent).items():
        i=ord(ch)-32
        for y,bits in enumerate(rows):
            for x in range(5):
                if bits&(16>>x):gray(8*(i%16)+x,64+8*(i//16)+y,16)
    return pixels, rng


def sound_blocks(cue, rng):
    """Yield 28 samples per block at 11025 Hz before target-specific encoding."""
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
        yield samples
