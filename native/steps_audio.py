"""Cook the supplied PC SoundNodeWaves in memory for a single PS1 session."""
from pathlib import Path
import struct
import subprocess

import numpy as np
from scipy.signal import resample_poly

import gears
import intro_captions
import path_ui
from prison_ue3 import Level, LEVEL, LEVEL_HASH, word
import wretch

ROOT = Path(__file__).resolve().parents[1]/'references/entrada/CookedPC'
ROOM = 'Maps/SP_Prison/SP_Prison_S01_Audio.war'
ROOM_HASH = 'bef555b973d03daee8aa4ef7d5a096e1b69e31087eefd03b06b93f45d86ce2ba'
PRISON_AUDIO = 'Maps/SP_Prison/SP_Prison_Audio.war'
PRISON_AUDIO_HASH = '581a5d36d7796fd095b2946e867200776be7caec709b2c3c33dfbb5fae49c580'
INTERFACE = ('Sounds/Interface_Audio.upk','8e208c9ef4a93b1a4bf5fa6ab3bfbc3c934f8af94cbf9b5cc1229b4b9947cedd')
BODY = ('Sounds/Foley_BodyMoves.upk','92e33edd8b9ef980fae911de964a1293680dd9d8dfe37e5768975f40a97f2034')
BATTLE = ('Sounds/Ambient_Weapons.upk','5331ac60ec09f7a6c7d6299b0971426481f3d8c3c5ad6ba95cd676159f67978a')
# Quiet background accents chosen for the prison, not events timed from the PC.
DISTANT = ((58.3,.26,'DistantAutomaticB02'),(67.35,.13,'DistantExplosionA01'),
           (80.25,.19,'DistantGun03'))
# Cross-correlation peaks against the PC take 20261216-145049Z, rounded to 30 Hz.
# FaceFX and InterpTrackSound have different offsets. Use one clock for text and voice.
TICKS = (559,813,864,1087,1200,1297,1318,1425,1506,1555,1614)
HEADER = struct.Struct('<4sIII17I5I')
BASE = 0xc000  # After the engine's ten effects. HVID owns 0x70000..0x77fff.
LIMIT = 0x70000
RATE = 22050
MUSIC_START = .02875
# In the PC take the game clock stops for 133 fields at the loading screen,
# but the music and ambient loops keep playing.
LOAD_GAP = 133/60
HANDOFF = gears.HANDOFF_TICK/30
END = (gears.HANDOFF_TICK+gears.STEPS_TICKS)/30


def timed(cues):
    return [(tick/30,duration,name,text) for tick,(_,duration,name,text) in zip(TICKS,cues,strict=True)]


def wave(level, name, rate=RATE, *, export=None, stereo=False):
    index, = (i for i,(kind,key,*_) in level.objects.items()
              if kind=='SoundNodeWave' and key==name and (export is None or i==export))
    props,data = level.properties(index)
    raw = level.objects[index][3]
    if b'placeholder' in raw[:len(raw)-len(data)].lower():
        raise ValueError(f'Placeholder audio: {name} (export {index})')
    size = word(data,20)
    if size<=0 or size!=word(data,24) or 32+size>len(data) or data[32:36]!=b'OggS':
        raise ValueError('Bad SoundNodeWave bulk data: '+name)
    pcm = subprocess.check_output(['ffmpeg','-v','error','-nostdin','-f','ogg','-i','pipe:0',
                                   '-ac','2' if stereo else '1','-ar',str(rate),'-f','f32le','pipe:1'],input=data[32:32+size])
    samples = np.frombuffer(pcm,'<f4')
    if stereo:
        # MenuNavigateUp describes one channel in Duration while the other
        # cues count both. SampleDataSize always counts both 16-bit planes.
        frames = props['SampleDataSize']//4
        if (props['NumChannels'] != 2 or props['SampleRate'] != rate
                or frames-len(samples)//2 not in (0,128) or not np.isfinite(samples).all()):
            raise ValueError('Invalid stereo wave: '+name)
        return samples.reshape(-1,2)
    # UE3 stores the aggregate duration across the channels of these cooked waves.
    if abs(len(samples)/rate-props['Duration']/props['NumChannels'])>.05 or not np.isfinite(samples).all():
        raise ValueError('Truncated audio: '+name)
    return samples


def adpcm(samples, *, stream=False, loop=False):
    """Encode independent 256-byte packets. Track the decoder's quantized history."""
    if not len(samples) or (stream and loop):
        raise ValueError('Expected a non-empty SPU sample or stream')
    blocks = (len(samples)+27)//28
    padded = (blocks+15)//16*16
    pcm = np.rint(np.clip(samples,-1,1)*32767).astype(np.int32)
    pcm = np.pad(pcm,(0,padded*28-len(pcm))).reshape(-1,16,28)
    out = np.zeros((*pcm.shape[:2],16),np.uint8)
    a = np.array([0,60,115,98,122],np.int32)
    b = np.array([0,0,-52,-55,-60],np.int32)
    prev = older = np.zeros(len(pcm),np.int32)
    for j in range(16):
        x = pcm[:,j]
        # Estimate predictor/scale on the original samples, then close the
        # feedback loop around the actual signed four-bit residuals.
        history = np.column_stack((older,prev,x))
        error = x[:,None,:]-((history[:,None,1:-1]*a[:,None]+history[:,None,:-2]*b[:,None]+32)>>6)
        peaks = np.max(np.abs(error),axis=2)
        filt = np.argmin(peaks,axis=1) if j else np.zeros(len(x),np.int32)
        peak = peaks[np.arange(len(x)),filt]
        shift = np.clip(np.ceil(np.log2(np.maximum(peak,1)/7)),0,12).astype(np.int32)
        out[:,j,0] = (filt<<4)+(12-shift)
        nibbles = np.empty_like(x)
        for k in range(28):
            prediction = (prev*a[filt]+older*b[filt]+32)>>6
            q = np.clip((x[:,k]-prediction+((1<<shift)>>1))>>shift,-8,7)
            older,prev = prev,np.clip(prediction+(q<<shift),-32768,32767)
            nibbles[:,k] = q&15
        out[:,j,2:] = nibbles[:,::2] | nibbles[:,1::2]<<4
    out = out.reshape(-1,16)[:blocks]
    if not stream:
        out[0,1] = 4 if loop else 0
        out[-1,1] = 3 if loop else 1
    return out.tobytes()


def mix(tracks, rate):
    parts = [(round(start*rate),gain*samples) for start,gain,samples in tracks]
    output = np.zeros(max(start+len(x) for start,x in parts),np.float32)
    for start,x in parts:
        output[start:start+len(x)] += x
    return np.tanh(output)


def ambient_samples(room):
    """Return seamless half-rate PCM for all platform audio encoders."""
    half = RATE//2
    air = wave(room,'interior_room01',half)
    wind = wave(room,'exterior_wind27',half)
    # Stretch the wind to the same loop length instead of splicing a second
    # copy in the middle of the room tone.
    ambience = air*.9+np.interp(np.linspace(0,len(wind)-1,len(air)),np.arange(len(wind)),wind)*.45
    # Crossfade the wrap and align it to a whole SPU block.
    length = (len(air)-half//4)//28*28
    fade = np.linspace(0,1,len(air)-length)
    ambience[:len(fade)] = ambience[length:]*(1-fade)+ambience[:len(fade)]*fade
    return ambience[:length]


def ambient_loop(room):
    return adpcm(ambient_samples(room),loop=True)


def hall_loop():
    gears.require_game()
    data = ambient_loop(Level(ROOT,ROOM,ROOM_HASH))
    if len(data) != gears.HALL_LOOP_BYTES:
        raise ValueError('Unexpected ambient loop duration')
    return data


def continuous(samples, *, loop=False):
    """Bridge the PC loading interval with an equal-power crossfade."""
    n = round((END-MUSIC_START)*RATE)
    gap = round(LOAD_GAP*RATE)
    if loop:
        samples = np.resize(samples,n+gap)
    if len(samples)<n+gap:
        raise ValueError('Truncated prison score')
    center = round((HANDOFF-MUSIC_START)*RATE)
    side = round(.12*RATE)
    left,right = center-side,center+side
    out = samples[:n].copy()
    angle = np.linspace(0,np.pi/2,right-left)
    out[left:right] = out[left:right]*np.cos(angle)+samples[left+gap:right+gap]*np.sin(angle)
    out[right:] = samples[right+gap:n+gap]
    out[:RATE] *= np.linspace(0,1,RATE)
    return out


def background(scene,room, *, tail=.18):
    # The in-game Music_MenuPrisonCue is still playing during the choice.
    # All samples come from CookedPC. The reference recording supplies times only.
    prison = Level(ROOT,PRISON_AUDIO,PRISON_AUDIO_HASH)
    attack = wave(scene,'WretchAAttackSmall03')
    insect = wave(room,'InsectWizz07')
    fan = wave(prison,'machine_fan02')
    battle = Level(ROOT,*BATTLE)
    bed = mix([(MUSIC_START,1.02,continuous(wave(scene,'Music_Menu'))),
               (MUSIC_START,.24,continuous(wave(room,'interior_factory04'),loop=True)),
               (MUSIC_START,.12,continuous(wave(room,'exterior_wind27'),loop=True)),
               (1.399,.72,wave(scene,'1_1_PrisonIntro')),
               (.988,.60,wave(scene,'stinger_scare01')),
               (.259,.48,wave(scene,'stinger_scare22')),
               (4.509,.45,wave(scene,'stinger_scare16')),
               (4.016,.23,attack),(5.6373,.44,wave(scene,'WretchAAttackSmall04')),
               (13.2456,.32,attack),(41.0288,.13,insect),(56.5321,.16,insect),
               (60.3321,.15,np.tile(fan,2)),
               # The entry has a fixed tick in both interactive and replay modes.
               # Put it on the existing stream to free channel 14 for the prompt.
               (HANDOFF,.77,wave(room,'stinger_calming02')),
               (HANDOFF+2.67,.57,wave(room,'helicopter_flyby04')),
               *((at,gain,wave(battle,name)) for at,gain,name in DISTANT)],RATE)
    # Leave a small margin for the last SPU interrupt before the replay marker.
    bed = bed[:round((END-tail)*RATE)]
    fade = round(.38*RATE)
    bed[-fade:] *= np.linspace(1,0,fade)
    return bed


def contact_samples(floor,body):
    # Mix movement into the four alternating contacts. No motion means
    # no new armour sounds, even when the player stops before the doorway.
    for n,(variant,delay,gain) in enumerate(((4,.024,.32),(1,.037,.25),
                                             (3,.018,.35),(5,.031,.27)),1):
        foot = wave(floor,f'Footsteps_Marcus_Tile0{n}')
        armour = wave(body,f'CogBodyWalk0{variant}')
        yield mix([(0,1.,foot),(delay,gain,armour)],RATE)


def contacts(floor,body):
    for samples in contact_samples(floor,body):
        yield adpcm(samples)


def packet(*, oxide=False):
    gears.require_game()
    scene = Level(ROOT,wretch.SCENE,wretch.SCENE_HASH)
    speech = Level(ROOT,intro_captions.LOCALIZED,intro_captions.CHECKSUM)
    room = Level(ROOT,ROOM,ROOM_HASH)
    floor = Level(ROOT,LEVEL,LEVEL_HASH)
    # 4966 fields consume 3693698 stereo samples on the isolated PSoXide
    # clock. Correct the continuous bed only. Speech starts on game ticks.
    # End the fade slightly earlier to make room for the expanded stream.
    bed = background(scene,room,tail=.25 if oxide else .18)
    ratio = (253,250) if oxide else (657,655)  # DuckStation runs at 59.817 Hz.
    stream = adpcm(resample_poly(bed,*ratio),stream=True)
    half = RATE//2
    bank = [ambient_loop(room)]
    bank.extend(contacts(floor,Level(ROOT,*BODY)))
    bank.append(adpcm(wave(Level(ROOT,*INTERFACE),'SplittingUp',half)*.62))
    for _,_,name,_ in timed(intro_captions.dialogue(scene)):
        bank.append(adpcm(wave(speech,name)*.9))
    # Use the localized recordings matched to the PC take, including Marcus's
    # final read. The alternate placeholder has exactly the same subtitles.
    routes = [adpcm(wave(speech,name,half if i else RATE,export=path_ui.EXPORTS.get(name))*.9)
              for i,name in enumerate(path_ui.LINES)]
    choice = b''.join(routes)
    offsets = np.cumsum([0]+[len(x) for x in bank])
    replies = offsets[6]+np.cumsum([0]+[len(x) for x in routes])
    if BASE+offsets[-1]>LIMIT or replies[-1]>offsets[-1]:
        raise ValueError('Prison voices exceed the SPU allocation')
    header = HEADER.pack(b'SPU3',offsets[-1],len(choice),len(stream),*offsets[:-1],*replies[:-1])
    data = header+b''.join(bank)+choice+stream
    if len(data)>gears.STEPS_AUDIO_BYTES:
        raise ValueError('PS1 audio exceeds the launch slot')
    print(f'Steps audio: {len(data)} bytes, SPU bank {offsets[-1]}, stream {len(stream)}')
    return data.ljust(gears.STEPS_AUDIO_BYTES,b'\0')
