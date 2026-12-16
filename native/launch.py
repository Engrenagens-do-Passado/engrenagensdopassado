"""Supply the PS1 runtime from this PC installation for one isolated run."""
import subprocess
import sys
import json
from pathlib import Path
from gears import payload_size, require_game

def replay_bytes():
    profiles=json.loads((Path(__file__).resolve().parents[1]/'comparador/motion.json').read_text(encoding='utf-8'))
    out=bytearray(b'PAD1')
    for name in ('passarela','portao'):
        samples=profiles[name]['pad']
        for tick in range(621):
            axes=next(v[1:] for v in reversed(samples) if v[0]<=tick)
            if len(axes)!=4 or not all(-127<=a<=127 for a in axes):
                raise ValueError('Invalid replay input')
            out.extend(a&255 for a in axes)
    return bytes(out)


def hall_layers(tile, room, loop):
    """Reject truncated or overflowing data before opening the SSH pipe."""
    from gears import HALL_ROOM_BYTES, HALL_LOOP_BYTES, TILE_BYTES, validate_hall
    if len(room) < HALL_ROOM_BYTES or any(room[HALL_ROOM_BYTES:]):
        raise ValueError('Hall exceeds the direct tour slot or is incomplete')
    if len(tile) != TILE_BYTES or len(loop) != HALL_LOOP_BYTES:
        raise ValueError('Invalid direct tour length')
    data = tile + room[:HALL_ROOM_BYTES] + loop
    validate_hall(data)
    return data


def steps_layers(cpu100,extended=False,*,compact=False):
    from steps_material import prepare
    from path_ui import pack
    import obs
    material = prepare(door=True)
    player = material.player
    rooms = material.prison+material.hall+material.companion
    if compact:
        from intro_compact import compact_player, compact_rooms
        player = compact_player(player)
        rooms = compact_rooms(rooms)
    if extended:
        import door
        controls=door.prepare(cpu100)
        return b''.join((player,rooms,pack(controls)))
    # Update the comparator profile only for an actual PS1 run.
    track = obs.prepare(cpu100=cpu100, steps=True)
    if not track.startswith(material.controls):
        raise ValueError('Review metadata does not describe this replay')
    return b''.join((player, rooms, pack(track)))


def main():
    require_game()
    from menu_assets import cover_tile, runtime_effects, runtime_layers, runtime_music
    server, command, *flags = sys.argv[1:]
    menu = '--menu' in flags
    marcus = '--marcus' in flags
    layers = cover_tile()
    if menu:
        layers += runtime_layers() + runtime_effects() + runtime_music()
    intro = '--intro' in flags
    steps = '--steps' in flags
    compact = '--compact' in flags
    if compact and (not steps or '--oxide' not in flags or '--hall' in flags or '--block' in flags):
        raise ValueError('Compact opening requires a 32 MiB campaign replay')
    if '--hall' in flags:
        if not {'--steps','--block','--room','--marcus'} <= set(flags) or menu or intro or '--play' in flags:
            raise ValueError('The direct tour only supports the autonomous cell block')
        from prison import block_data
        from steps_audio import hall_loop
        layers = hall_layers(layers, block_data(7), hall_loop())
        return subprocess.run(['ssh','-T','-o','BatchMode=yes',server,command],input=layers).returncode
    standard_steps = (steps and marcus and not intro and {'--obs','--s02','--walk','--lancer'} <= set(flags)
                      and not {'--room','--block','--play','--match','--wretch'} & set(flags))
    if standard_steps:
        layers += steps_layers('--cpu100' in flags, '--door' in flags, compact=compact)
    elif intro:
        from intro_ps1 import packet
        layers += packet()
    elif marcus:
        if '--wretch' in flags:
            from wretch import viewer_data
            layers += viewer_data()
        else:
            from marcus import viewer_data
            layers += viewer_data('--lancer' in flags, '--walk' in flags)
        if '--match' in flags:
            replay=replay_bytes()
            if any(layers[-len(replay):]):
                raise ValueError('No space for the replay')
            layers=layers[:-len(replay)]+replay
    room = '--room' in flags
    if not standard_steps and (room or '--obs' in flags):
        from prison import room_data, block_lod
        from dom_ps1 import dom_data
        from gears import OBS_BYTES
        mode = 3 if '--dom' in flags else 2 if '--play' in flags else 1 if room else 0
        if '--s02' in flags:
            mode = 6 if '--obs' in flags else 5 if '--play' in flags else 4
        tour = '--block' in flags and '--play' not in flags
        block = block_lod(door=not tour) if steps else None
        sector = b'' if '--block' in flags else room_data(mode,block)
        if room and '--fast' in flags:
            # Request start/end frame markers on automatic camera tours.
            sector = sector[:18]+b'\x01'+sector[19:]
        if steps:
            from prison import block_data
            large=block_data(7 if tour else 8,block)
            sector=(large if '--block' in flags else sector)+large
        layers += sector + dom_data()
        track_start = len(layers)
        if room:
            layers += bytes(OBS_BYTES)
        else:
            from obs import prepare
            layers+=prepare(cpu100='--cpu100' in flags, passage=mode==6 and not steps, steps=steps)
        if steps:
            from path_ui import pack
            layers=layers[:track_start]+pack(layers[track_start:])
    if steps:
        from intro_ps1 import packet
        from steps_audio import packet as sound_bank
        layers += sound_bank(oxide='--oxide' in flags)+packet(steps=True,compact=compact,packed=compact)
    if len(layers) != payload_size(menu,marcus,room or '--obs' in flags,intro,steps,compact=compact,packed=compact):
        raise SystemExit('Unexpected size for PS1 runtime data.')
    return subprocess.run(['ssh','-T','-o','BatchMode=yes',server,command],input=layers).returncode


if __name__ == '__main__':
    raise SystemExit(main())
