from pathlib import Path
import sys, json, subprocess
from gears import blank_slot, require_game
require_game()
root,platform=map(Path,sys.argv[1:3])
# 16-bit 128x128 atlas. Top half contains 8 industrial tiles, lower half a 5x7 stencil.
import struct
from bastiao_assets import make_atlas, sound_blocks
pixels,rng=make_atlas('--menu' in sys.argv or '--marcus' in sys.argv or '--campaign' in sys.argv)
if '--intro' in sys.argv or '--steps' in sys.argv or '--retail-campaign' in sys.argv:
    # Enable additive title fading only on the nontransparent glyph texels.
    for i in range(64*128,len(pixels)):
        if pixels[i]: pixels[i] |= 0x8000
small = '--compact' in sys.argv or '--retail-campaign' in sys.argv
if '--hall' in sys.argv or small:
    # Only the 5x7 glyphs for the title, launcher warning and fallback HUD are used.
    if any(pixels[96*128:]):
        raise ValueError('Glyph outside the compact font')
    font = pixels[64*128:96*128]
    if set(font) != {0, 0xc210}:
        raise ValueError('Unexpected compact glyph colors')
    (root/'atlas.bin').write_bytes(bytes(sum(bool(v)<<k for k,v in enumerate(font[i:i+8]))
                                         for i in range(0,len(font),8)))
else:
    (root/'atlas.bin').write_bytes(struct.pack('<16384H',*pixels))
# Encode ten mono 11025 Hz effects as filter-0 ADPCM, 4096 bytes each.
bank=bytearray()
for cue in (() if '--hall' in sys.argv else range(1,11)):
    for block,samples in enumerate(sound_blocks(cue,rng)):
        shift=0
        while shift<12 and max(map(abs,samples))<(7<<(11-shift)):shift+=1
        bank.extend((shift,1 if block==255 else 0))
        q=[max(-8,min(7,round(v/(1<<(12-shift)))))&15 for v in samples]
        bank.extend(q[i]|q[i+1]<<4 for i in range(0,28,2))
if bank:
    if small:
        # Generate in the original RNG order. The direct campaign only calls cue 3.
        if len(bank) != 10 * 4096:
            raise ValueError('Unexpected ADPCM cue layout')
        bank = bank[2*4096:3*4096]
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
(root/'gears.bin').write_bytes(blank_slot(menu,marcus,'--obs' in sys.argv,'--intro' in sys.argv,'--steps' in sys.argv,'--hall' in sys.argv,'--stream' in sys.argv,
    compact='--compact' in sys.argv,packed='--compact' in sys.argv))
files=['atlas.bin','gears.bin'] if '--hall' in sys.argv else ['atlas.bin','audio.bin','gears.bin']
if '--preview' in sys.argv:
    if '--dev8' not in sys.argv:
        raise SystemExit('Preview requires --dev8')
    from preview import surface
    image = Path(sys.argv[sys.argv.index('--preview')+1])
    (root/'preview.bin').write_bytes(surface(image))
    files.append('preview.bin')
if '--dev8' not in sys.argv and '--campaign' not in sys.argv: files.insert(0,'stage.bin')
(root/'declarations.json').write_text(json.dumps([dict(relativePath=f, sourcePath=str(root/f)) for f in files]))
subprocess.run([sys.executable,'-B',str(platform/'scripts/embed-authored-assets.py'),'--declarations',str(root/'declarations.json'),'--output-archive',str(root/'archive.bin'),'--output-assembly',str(root/'archive.s'),'--incbin-path','archive.bin'],check=True)
