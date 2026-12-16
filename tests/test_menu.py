"""Keep the PS1 menu on Helengine's rendering path, even without game assets."""
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


def source(name):
    raw = (ROOT / 'native' / name).read_text(encoding='utf-8')
    return re.sub(r'//[^\n]*|/\*.*?\*/', '', raw, flags=re.S)


class MenuRenderingTest(unittest.TestCase):
    def test_score_uses_the_engine_ring_and_keeps_audio_out_of_vram(self):
        menu = source('menu.inc')
        music = source('menu_audio.inc')
        self.assertIn('Ps1HvidAudio stream', music)
        self.assertRegex(music, r'metrics::spuBytes\s*\+=\s*Ps1HvidAudio::RingBytes')
        self.assertNotRegex(menu+music, r'psyqo::SPU|SPU_VOICES|SPU_IRQ_ADDR|dmaWrite')
        self.assertRegex(menu, r'metrics::sceneVram\s*=\s*cursor\s*-\s*start')
        self.assertRegex(menu, r'music::start\(block.Data\+cursor,block.Length-cursor,')

    def test_navigation_uses_stereo_game_cues_instead_of_battle_effects(self):
        menu = source('menu.inc')
        audio = source('menu_audio.inc')
        self.assertIn('Ps1SpuStereoBank', audio)
        self.assertNotRegex(menu, r'\b(?:sound|beep)\s*\(')
        for cue in ('Clicked', 'Closed', 'Up', 'Down', 'Increment', 'Decrement'):
            self.assertIn('cues::'+cue, menu)

    def test_menu_composes_the_screen_through_helengine(self):
        menu = source('menu.inc')
        self.assertIn('Ps1UiBatch', menu)
        self.assertIn('Ps1UiGridFont', menu)
        self.assertRegex(menu, r'\.Begin\s*\(')
        self.assertRegex(menu, r'check\s*\(\s*\w+\.End\s*\(')
        self.assertNotRegex(menu, r'\b(?:quad|rect|glyph|uploadToVRAM)\s*\(')
        self.assertNotRegex(menu, r'\b(?:Prim|Fragments|OrderingTable)\b|\bTry(?:Append|Reserve)\w+')

    def test_entry_point_does_not_reintroduce_a_second_sprite_writer(self):
        game = source('bastiao.cpp')
        self.assertIn('platform/ps1/rendering/Ps1UiBatch.hpp', game)
        self.assertNotRegex(game, r'\bTry(?:Append|Reserve)(?:TexturedQuad|UiTriangle)\s*\(')
        self.assertNotIn('Prim::TexturedQuad', game)
        self.assertIn('rendering/Ps1RasterRenderer.cpp', source('game.mk'))


if __name__ == '__main__':
    unittest.main()
