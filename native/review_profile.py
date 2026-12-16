"""Hardware identification shared by Engrenagens review builds and captures.

These are the emulated clock setting and memory capacities. Per-frame usage
and measured FPS are separate counters. Never infer either from video speed.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    emulator: str
    cpu_percent: int
    ram_mib: int
    video: str
    audio: str = ''

    @property
    def label(self):
        return ' '.join(s for s in (
            f'CPU {self.cpu_percent}%', f'RAM {self.ram_mib} MiB', self.video, self.audio
        ) if s)

    def filter(self, filters=''):
        # FFmpeg draws the background around the actual text bounds. This
        # also works on 320-wide scanouts and with three-digit multipliers.
        overlay = (
            'drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf:'
            f"text='{self.label}':expansion=none:fontcolor=white:"
            "fontsize='min(15,trunc((w-10)/35))':box=1:boxcolor=black:boxborderw=4:"
            'x=w-text_w-5:y=4:fix_bounds=1'
        )
        return ','.join(filter(None, (filters, overlay)))


def profile(emulator, cpu_percent=100, ram_mib=None):
    # Add a combination only when the corresponding launcher can request it.
    if emulator == 'duckstation':
        ram_mib = 8 if ram_mib is None else ram_mib
        if (cpu_percent, ram_mib) in ((100, 2), (100, 8), (800, 8)):
            return Profile(emulator, cpu_percent, ram_mib, 'VRAM 1 MiB', 'SPU 512 KiB')
    elif emulator == 'psoxide' and cpu_percent in (100, 800) and ram_mib in (None, 32):
        return Profile(emulator, cpu_percent, 32, 'VRAM 1 MiB', 'SPU 512 KiB')
    elif cpu_percent == 100:
        if emulator == 'gopher64' and ram_mib in (None, 4):
            return Profile(emulator, 100, 4, 'VRAM compartilhada')
        if emulator == 'flycast' and ram_mib in (None, 16):
            return Profile(emulator, 100, 16, 'VRAM 8 MiB', 'AICA 2 MiB')
        if emulator == 'dolphin' and ram_mib in (None, 24):
            return Profile(emulator, 100, 24, 'EFB 2 MiB TEX 1 MiB', 'ARAM 16 MiB')
    raise ValueError(f'Unsupported hardware profile: {emulator}, {cpu_percent}%, {ram_mib} MiB')
