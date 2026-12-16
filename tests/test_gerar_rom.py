"""Exercise the campaign generator against the user's install and its two locked outputs."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'native'))
import gears
import n64


class CampaignBuild(unittest.TestCase):
    def test_install_path_and_executable(self):
        def check(path):
            return subprocess.run(['powershell.exe','-NoProfile','-File',str(ROOT/'gerar-rom.ps1'),
                                   '-Gears',str(path),'-Verificar'],capture_output=True)
        home = gears.install()
        for path in (home,home/'Binaries/WarGame-G4WLive.exe'):
            result = check(path)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn(b'1.0.3340.131',result.stdout)
        self.assertNotEqual(check(ROOT/'native').returncode,0)

    def test_ps1_disc(self):
        image = ROOT/'output/ps1/Engrenagens-Campanha.bin'
        cue = image.with_suffix('.cue').read_text(encoding='ascii')
        self.assertIn(f'FILE "{image.name}" BINARY',cue)
        self.assertIn('TRACK 01 MODE2/2048',cue)
        receipt = json.loads(image.with_suffix('.json').read_text())
        data = image.read_bytes()
        self.assertEqual(sha256(data).hexdigest(),receipt['discSha256'])
        files = {}
        for entry in receipt['files']:
            start = entry['firstSector']*receipt['sectorBytes']
            content = data[start:start+entry['byteLength']]
            self.assertEqual(sha256(content).hexdigest(),entry['sha256'])
            files[entry['name']] = content
        self.assertEqual(files['BOOT.EXE'],image.with_suffix('.ps-exe').read_bytes())
        gears.check_template(files['BOOT.EXE'],False)
        self.assertEqual(files['ASSETS.BIN'],gears.blank_slot(False))

    def test_n64_rom(self):
        n64.template(ROOT/'output/n64/Engrenagens-Campanha.z64',campaign=True)


if __name__=='__main__':
    unittest.main()
