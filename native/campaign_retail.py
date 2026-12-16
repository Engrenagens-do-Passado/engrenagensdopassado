"""Sequential CAM5 payload shared by the PS1 harness and the offline CD exporter."""
import struct
import gears

SECTOR = 2048
MOVIE = 704*1024
SCORE = 64*1024
SCORE_STEP = 33792  # 80 ticks of independently restartable SPU packets
PLAY_STEP = 64*1024
REPLY_START = 15
REPLY_STEP = 32*1024
PLAY = gears.COMPACT_MARCUS_BYTES+gears.ROOM_BYTES+gears.DOM_BYTES+gears.OBS_BYTES
HEADER = struct.Struct(f'<4s{8+gears.MOTION_BLOCKS}I')


def pad(data):
    return data+bytes(-len(data)%SECTOR)


def retail_disc(menu, opening, motion, audio, walking, hall):
    """Each range has its own sector boundary. End the first load at motion 0.

    Interleave one interval of sound and one block of poses with low-rate
    background loading. Replies arrive after their overlapping intro voices.
    Keep the hall in its own extent until the actual route selection.
    """
    gears.validate_opening(opening, packed=True, stream=True)
    gears.validate_player(memoryview(walking)[:gears.COMPACT_MARCUS_BYTES])
    if (len(menu) != gears.MENU_BYTES+gears.MENU_EFFECT_BYTES+gears.MENU_MUSIC_BYTES
            or len(walking) != PLAY or len(hall) != gears.ROOM_BYTES
            or walking[gears.COMPACT_MARCUS_BYTES:][:4] != b'S01A'
            or hall[:4] != b'S01A' or hall[16] != 8
            or len(motion) != gears.MOTION_BLOCKS
            or any(not 44 < len(m) <= gears.MOTION_BYTES or len(m)%4 for m in motion)):
        raise ValueError('Invalid CAM5 assets')
    tag, samples, choices, music = struct.unpack_from('<4sIII',audio)
    bank = 104+samples
    if (tag != b'SPU3' or not samples or not choices or (samples|choices|music)%16
            or samples > 0x70000-0xc000 or choices > samples
            or bank+choices+music > len(audio)
            or music < SCORE+SCORE_STEP*(len(motion)-1)):
        raise ValueError('Invalid SPU3 stream')
    art, song = menu[:-gears.MENU_MUSIC_BYTES], menu[-gears.MENU_MUSIC_BYTES:]
    replies = audio[bank:bank+choices]
    score = audio[bank+choices:bank+choices+music]
    # The last 32 KiB is the uploaded glyph page. Drop only zero padding.
    end = MOVIE-gears.COMPACT_FONT_BYTES
    if any(opening[end:-gears.COMPACT_FONT_BYTES]):
        raise ValueError('CIN3 exceeds the retail opening window')
    scene = opening[:end]+opening[-gears.COMPACT_FONT_BYTES:]
    first = scene+audio[:bank]+score[:SCORE]+motion[0]
    sequence = bytearray()
    for i, block in enumerate(motion[1:],1):
        start = SCORE+(i-1)*SCORE_STEP
        sequence += score[start:start+SCORE_STEP]
        sequence += block
        at = (i-1)*PLAY_STEP
        sequence += walking[at:at+PLAY_STEP]
        if i >= REPLY_START:
            at = (i-REPLY_START)*REPLY_STEP
            sequence += replies[at:] if i == len(motion)-1 else replies[at:at+REPLY_STEP]
    sequence += score[SCORE+(len(motion)-1)*SCORE_STEP:]
    if len(sequence) != music-SCORE+sum(map(len,motion[1:]))+len(walking)+choices:
        raise ValueError('Incomplete timeline')
    head = HEADER.pack(b'CAM5',len(art),len(song),len(scene),bank,choices,music,
                       len(walking),len(hall),*map(len,motion))
    return b''.join(map(pad,(head,art,song,first,bytes(sequence))))+hall
