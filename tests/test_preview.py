import struct
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native'))
from preview import surface


class PreviewTest(unittest.TestCase):
    def convert(self, image):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'sample.png'
            image.save(source)
            before = source.read_bytes()
            packed = surface(source)
            self.assertEqual(before, source.read_bytes())
            return struct.unpack('<76800H', packed)

    def test_channels_and_seam(self):
        image = Image.new('RGBA', (320, 240), (255, 0, 0, 255))
        image.putpixel((159, 0), (0, 255, 0, 255))
        image.putpixel((160, 0), (0, 0, 255, 255))
        image.putpixel((319, 239), (255, 255, 255, 0))
        words = self.convert(image)
        self.assertEqual(words[158:161], (31, 992, 31744))
        self.assertEqual(words[-1], 0x8000)

    def test_widescreen(self):
        words = self.convert(Image.new('RGB', (640, 360), 'white'))
        self.assertEqual(words[:320*30], (0x8000,)*(320*30))
        self.assertEqual(words[320*30:320*210], (0x7fff,)*(320*180))
        self.assertEqual(words[320*210:], (0x8000,)*(320*30))


if __name__ == '__main__':
    unittest.main()
