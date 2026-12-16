"""Supply the PS1 menu from this PC installation for one isolated run."""
from pathlib import Path
import subprocess
import sys
from gears import MENU_BYTES, require_game


def main():
    require_game()
    from menu_assets import runtime_layers
    layers = runtime_layers()
    if len(layers) != MENU_BYTES:
        raise SystemExit('Unexpected menu size. Rebuild the menu.')
    server, command = sys.argv[1:]
    return subprocess.run(['ssh','-T','-o','BatchMode=yes',server,command],input=layers).returncode


if __name__ == '__main__':
    raise SystemExit(main())
