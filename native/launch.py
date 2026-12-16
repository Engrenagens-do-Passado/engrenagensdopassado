"""Supply the PS1 runtime from this PC installation for one isolated run."""
import subprocess
import sys
from gears import payload_size, require_game


def main():
    require_game()
    from menu_assets import cover_tile, runtime_layers
    server, command, *flags = sys.argv[1:]
    menu = '--menu' in flags
    layers = cover_tile() + (runtime_layers() if menu else b'')
    if len(layers) != payload_size(menu):
        raise SystemExit('Unexpected size for PS1 runtime data.')
    return subprocess.run(['ssh','-T','-o','BatchMode=yes',server,command],input=layers).returncode


if __name__ == '__main__':
    raise SystemExit(main())
