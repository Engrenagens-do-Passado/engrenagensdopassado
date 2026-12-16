"""Exercise the SPU format, launch boundary and the supplied prison cues."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from check_steps_audio import HZ, check_releases, effect_match, match_ending, music_matches
import gears
import intro_captions
import steps_audio as audio
from prison_ue3 import Level
import wretch


def decode(data):
    # Independent reconstruction, including signed low-nibble-first residuals.
    samples = [0,0]
    for block in range(0,len(data),16):
        mode,shift = divmod(data[block],16)
        a,b = [(0,0),(60,0),(115,-52),(98,-55),(122,-60)][mode]
        for byte in data[block+2:block+16]:
            for nibble in (byte&15,byte>>4):
                predicted = (a*samples[-1]+b*samples[-2]+32)>>6
                value = predicted+(((nibble+8)%16-8)<<(12-shift))
                samples.append(min(32767,max(-32768,value)))
    return np.array(samples[2:])/32767


class AudioTest(unittest.TestCase):
    def test_effect_match_uses_the_nearby_clock_not_a_later_sound(self):
        rng = np.random.default_rng(8242)
        clip = rng.standard_normal(HZ//2)
        track = rng.normal(0,.1,3*HZ)
        track[2*HZ:2*HZ+len(clip)] += clip
        self.assertLess(effect_match(track,clip,1.,1.,900)['r'],.1)
        track[HZ:HZ+len(clip)] += clip*.1
        hit = effect_match(track,clip,1.,1.,900)
        self.assertEqual(hit['time_s'],1.)
        self.assertGreater(hit['r'],.6)

    def test_missing_final_syllable_even_with_background_sound(self):
        rng = np.random.default_rng(246)
        clip = np.r_[rng.standard_normal(HZ),np.zeros(HZ//4)]
        track = rng.normal(0,.05,3*HZ)
        track[HZ:HZ+len(clip)] += clip
        self.assertGreater(match_ending(track,clip,1,[1.]),.9)
        track[2*HZ-3100:2*HZ] -= clip[HZ-3100:HZ]
        with self.assertRaisesRegex(ValueError,'Missing dialogue ending'):
            match_ending(track,clip,1,[1.])

    def test_release_log_detects_cut_repeated_and_missing_voices(self):
        # One second per sample at each pitch. The route uses the retired
        # opening region. Clips 14 and 15 are the unselected responses.
        offsets = [i*6304 for i in range(6)]+[37824+i*12608 for i in range(11)]
        replies = [37824]+[50432+i*6304 for i in range(4)]
        header = audio.HEADER.pack(b'SPU3',offsets[-1]+12608,37824,16,*offsets,*replies)
        left = audio.BASE+offsets[5]
        log = [f'ENG_AUDIO route={i} tick={tick}' for i,tick in enumerate((1845,2207,2336))]
        log.append('ENG_AUDIO split tick=2132')
        ticks = [v+30 for v in audio.TICKS]+[1875,2237,2366,2185,2185,2162]
        for index,tick in sorted(enumerate(ticks),key=lambda x:x[1]):
            log.append(f'ENG_AUDIO free={index} bytes={12608 if index<=11 else 6304} '
                       f'skipped={int(index in (14,15))} tick={tick} spu_live={left+32768}')
        log.append(f'ENG_AUDIO drained samples=28 underruns=0 spu_live={left}')
        log.append(f'ENG_AUDIO end contacts=21 spu_live={left} permanent={left}')
        runtime = '\n'.join(log)
        self.assertEqual(check_releases(runtime,header)['final_spu_bytes'],left)
        for bad in (runtime.replace('tick=2366','tick=2340'),runtime+'\n'+log[3],
                    runtime.replace(log[3],''),runtime.replace('skipped=1','skipped=0'),
                    runtime.replace('split tick=2132','split tick=1643'),
                    runtime.replace('underruns=0','underruns=1')):
            with self.assertRaises(ValueError):
                check_releases(bad,header)

    def test_signed_samples_packet_resets_and_flags(self):
        x = .7*np.sin(np.arange(903)*.116)
        encoded = audio.adpcm(x,stream=True)
        self.assertEqual(len(encoded),33*16)
        self.assertFalse(any(encoded[1::16]))
        self.assertTrue(all(header<13 for header in encoded[::256]))
        y = np.concatenate([decode(encoded[i:i+256]) for i in range(0,len(encoded),256)])
        self.assertLess(np.sqrt(np.mean((y[:len(x)]-x)**2)),.02)
        self.assertEqual(audio.adpcm(x)[-15],1)
        loop = audio.adpcm(x,loop=True)
        self.assertEqual((loop[1],loop[-15]),(4,3))

    def test_game_required_before_loading_reference_packages(self):
        with patch.object(gears,'require_game',side_effect=SystemExit),patch.object(audio,'Level') as read:
            self.assertRaises(SystemExit,audio.packet)
            read.assert_not_called()

    def test_combat_reply_uses_final_recording_despite_duplicate_subtitle(self):
        speech = Level(audio.ROOT,intro_captions.LOCALIZED,intro_captions.CHECKSUM)
        line = audio.path_ui.LINES[1]
        self.assertEqual((line,audio.path_ui.EXPORTS[line]),('MARCUS_E3_07A',162))
        text = audio.path_ui.dialogue(None)[4].encode('ascii')
        for index in (162,193):
            self.assertIn(text,speech.objects[index][3])
        with self.assertRaisesRegex(ValueError,'Placeholder audio'):
            audio.wave(speech,audio.path_ui.OLD_COMBAT_KEY)
        self.assertAlmostEqual(len(audio.wave(speech,line))/audio.RATE,4.193,places=3)

    def test_dialogue_matches_the_original_english_voice_packages(self):
        scene = Level(audio.ROOT,wretch.SCENE,wretch.SCENE_HASH)
        speech = Level(audio.ROOT,intro_captions.LOCALIZED,intro_captions.CHECKSUM)
        voices = {actor:(audio.ROOT/f'Sounds/INT/Human_{actor}_Dialog.upk').read_bytes()
                  for actor in ('Marcus','Dom')}
        opening = [name for _,_,name,_ in intro_captions.dialogue(scene)]
        for name in opening+list(audio.path_ui.LINES):
            with self.subTest(name=name):
                index, = (i for i,(kind,key,*_) in speech.objects.items()
                          if kind=='SoundNodeWave' and key==name and i==audio.path_ui.EXPORTS.get(name,i))
                _,data = speech.properties(index)
                ogg = data[32:32+audio.word(data,20)]
                self.assertTrue(ogg.startswith(b'OggS'))
                actor = name.split('_')[0].title()
                self.assertEqual(voices[actor].count(ogg),1)

    def test_real_bank_and_caption_lifetimes(self):
        bank = audio.packet()
        self.assertEqual(len(bank),gears.STEPS_AUDIO_BYTES)
        magic,size,choice,stream,*table = audio.HEADER.unpack_from(bank)
        offset,replies = table[:17],table[17:]
        self.assertEqual(magic,b'SPU3')
        self.assertEqual(offset,sorted(set(offset)))
        self.assertTrue(all(v%16==0 for v in [*offset,size,choice,stream]))
        self.assertLessEqual(audio.BASE+size,audio.LIMIT)
        self.assertEqual(replies[0],offset[6])
        self.assertLessEqual(replies[0]+choice,size)
        data = bank[audio.HEADER.size:]
        self.assertEqual((data[1],data[offset[1]-15]),(4,3))
        # Check the actual decoded ADPCM. Each foot must also carry a
        # different body movement, and the prompt must remain a separate cue.
        def similarity(x,y):
            return np.dot(x,y)/np.sqrt(np.dot(x,x)*np.dot(y,y))
        body = Level(audio.ROOT,*audio.BODY)
        floor = Level(audio.ROOT,audio.LEVEL,audio.LEVEL_HASH)
        for i,(variant,delay) in enumerate(((4,.024),(1,.037),(3,.018),(5,.031)),1):
            strike = decode(data[offset[i]:offset[i+1]])
            step = audio.wave(floor,f'Footsteps_Marcus_Tile0{i}')
            gear = audio.wave(body,f'CogBodyWalk0{variant}')
            start = round(audio.RATE*delay)
            self.assertGreater(similarity(strike[:len(step)],step),.8)
            residual = strike.copy()
            residual[:len(step)] -= np.tanh(step)
            self.assertGreater(similarity(residual[start:start+len(gear)],gear),.85)
        ui = audio.wave(Level(audio.ROOT,*audio.INTERFACE),'SplittingUp',HZ)
        prompt = decode(data[offset[5]:offset[6]])
        self.assertGreater(similarity(prompt[:len(ui)],ui),.98)
        self.assertTrue(all(data[end-15]==1 for end in [*offset[2:],size,size+choice]))
        self.assertTrue(all(data[size+end-replies[0]-15]==1 for end in replies[1:]))
        bed = data[size+choice:size+choice+stream]
        self.assertFalse(any(bed[1::16]))
        self.assertTrue(all(header<=12 for header in bed[::256]))
        duration = stream*28/(16*audio.RATE)*655/657
        self.assertAlmostEqual(duration,audio.END-.18,delta=.002)
        # Changing the field clock must leave all triggered voices, the
        # launch slot size and the script's tick numbers intact.
        oxide = audio.packet(oxide=True)
        self.assertEqual(len(oxide),gears.STEPS_AUDIO_BYTES)
        stream32 = audio.HEADER.unpack_from(oxide)[3]
        first = audio.HEADER.size
        self.assertEqual(oxide[first:first+size+choice],data[:size+choice])
        self.assertAlmostEqual(stream32*28/(16*audio.RATE)*250/253,audio.END-.25,delta=.002)
        self.assertGreater(stream-gears.HANDOFF_TICK*420*657/655,32768)
        scene = Level(audio.ROOT,wretch.SCENE,wretch.SCENE_HASH)
        speech = Level(audio.ROOT,intro_captions.LOCALIZED,intro_captions.CHECKSUM)
        reply = speech.objects[19][3]
        self.assertIn(audio.path_ui.dialogue(None)[5].encode('ascii'),reply)
        cues = audio.timed(intro_captions.dialogue(scene))
        lines,_ = intro_captions.typeset(cues,30)
        ticks = tuple(line[0] for line in intro_captions.CAPTION.iter_unpack(lines))
        self.assertEqual(ticks,audio.TICKS)
        for i,(_,duration,*_) in enumerate(cues):
            end = (offset+[size])[7+i]
            self.assertAlmostEqual((end-offset[6+i])/12600,duration,delta=.01)
            self.assertLess(ticks[i]+duration*30,gears.HANDOFF_TICK)
        # Emulate the SPU's contiguous free prefix. Delay every ENDX by
        # several fields to cover presentation and polling at stock clock.
        ends = [tick+int(np.ceil((end-start)*30/12600))+5
                for tick,start,end in zip(ticks,offset[6:],offset[7:]+[size],strict=True)]
        loaded = 0
        start = gears.HANDOFF_TICK-(choice+1023)//1024-8
        for tick in range(start,gears.HANDOFF_TICK):
            limit = next((pos for pos,end in zip(offset[6:],ends) if end>tick),size)
            loaded = min(loaded+1024,limit-replies[0],choice)
        self.assertEqual(loaded,choice)

    def test_music_is_continuous_and_matches_both_sides_of_loading(self):
        scene = Level(audio.ROOT,wretch.SCENE,wretch.SCENE_HASH)
        score = audio.wave(scene,'Music_Menu')
        music = audio.continuous(score)
        start = round(audio.MUSIC_START*audio.RATE)
        handoff = round(audio.HANDOFF*audio.RATE)-start
        gap = round(audio.LOAD_GAP*audio.RATE)
        np.testing.assert_array_equal(music[audio.RATE:handoff-4000],score[audio.RATE:handoff-4000])
        np.testing.assert_array_equal(music[handoff+4000:],score[handoff+4000+gap:len(music)+gap])
        track = np.pad(music,(start,0))[::2]
        self.assertEqual(len(music_matches(track,score[::2])),7)
        # Include nine late video frames in the trim, as seen at 100% CPU.
        timeline = np.arange(len(track),dtype=float)
        stretched = np.interp(timeline*(4990/4981),timeline,track)
        with self.assertRaisesRegex(ValueError,'Music_Menu out of sync'):
            music_matches(stretched,score[::2])
        track[round(audio.HANDOFF*HZ):] = 0
        with self.assertRaisesRegex(ValueError,'Missing Music_Menu'):
            music_matches(track,score[::2])


if __name__=='__main__':
    unittest.main()
