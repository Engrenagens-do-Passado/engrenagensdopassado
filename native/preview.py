"""Convert one user-selected still to opaque 15-bit PS1 texture data."""
import struct
from PIL import Image, ImageOps


def surface(path):
    with Image.open(path, formats=('PNG', 'JPEG', 'BMP', 'TGA')) as source:
        if getattr(source, 'is_animated', False):
            raise ValueError('Selecione uma imagem estática.')
        image = ImageOps.exif_transpose(source).convert('RGBA')
        image = ImageOps.contain(image, (320, 240), Image.Resampling.LANCZOS)
        canvas = Image.new('RGB', (320, 240))
        canvas.paste(image, ((320-image.width)//2, (240-image.height)//2), image)
    # A zero texel is discarded by the GPU. Use the mask bit for opaque black.
    words = [(r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10) or 0x8000
             for r, g, b in struct.iter_unpack('BBB', canvas.tobytes())]
    return struct.pack('<76800H', *words)
