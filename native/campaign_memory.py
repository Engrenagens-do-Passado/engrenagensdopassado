"""Phase accounting shared by campaign adapters. Transport stays in each port."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class MemoryProfile:
    target: int
    capacity: int

    def measure(self, log, phases):
        """Full residency audit, when the port also tracks the scene allocations."""
        pattern = (r'ENG_RESIDENCY phase=(\w+) tick=(\d+) ram=(\d+) live=(\d+) '
                   r'opening=(\d+) gameplay=(\d+)')
        samples = []
        for phase, tick, ram, live, opening, gameplay in re.findall(pattern, log):
            tick, ram, live, opening, gameplay = map(int, (tick, ram, live, opening, gameplay))
            if not opening + gameplay <= live <= ram:
                raise ValueError('Bad memory accounting in '+phase)
            if ((phase in ('menu','loading') and gameplay) or (phase=='menu' and opening) or
                    (phase=='gameplay' and (opening or not gameplay)) or
                    (phase=='opening' and not opening)):
                raise ValueError('Incorrect scene lifetime in '+phase)
            samples.append((phase, dict(tick=tick, ram=ram, live=live, opening=opening, gameplay=gameplay)))
        return self.summarize(samples, phases)

    def summarize(self, samples, phases):
        """Each port supplies observed bytes per phase and its own optional counters."""
        if not 0 < self.target <= self.capacity or not phases:
            raise ValueError('Invalid campaign memory budget')
        peaks = {}
        previous = None
        for phase, sample in samples:
            if phase != previous and phase in peaks:
                raise ValueError('Phase restarted: '+phase)
            ram = sample['ram']
            if not 0 < ram <= self.capacity:
                raise ValueError('RAM outside the device capacity in '+phase)
            if phase not in peaks or ram > peaks[phase]['ram']:
                peaks[phase] = dict(sample, overTarget=max(0, ram-self.target))
            previous = phase
        if tuple(peaks) != tuple(phases):
            raise ValueError('Incomplete phase measurements')
        return dict(target=self.target, capacity=self.capacity,
                    peak=max(p['ram'] for p in peaks.values()), phases=peaks)
