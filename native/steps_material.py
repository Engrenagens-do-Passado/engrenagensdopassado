"""Game-side source for ports of the playable Steps excerpt.

All buffers are scoped to the launcher. Adapters consume them in memory.
The PS1 packet order is a property of that adapter, not a ROM format.
"""
from dataclasses import dataclass
import struct

import gears
import obs
import steps_harness


@dataclass(frozen=True)
class StepsMaterial:
    player: bytes
    prison: bytes
    hall: bytes
    companion: bytes
    controls: bytes

    def check(self):
        scene = steps_harness.verify_material(self.player, self.prison, self.companion)
        if len(self.hall)!=gears.ROOM_BYTES or struct.unpack_from('<4s3IB', self.hall)!=(b'S01A',96,2088,461346,8):
            raise ValueError('Hall does not match the recorded DuckStation reference')
        if self.controls!=steps_harness.inputs():
            raise ValueError('Wrong input recording')
        return scene


def prepare(*, door=False):
    gears.require_game()
    from marcus import viewer_data
    from prison import block_data, block_lod, room_data
    from dom_ps1 import dom_data
    # The archived take predates the interactive door in the current PS1 build.
    block = block_lod(door=door)
    return StepsMaterial(viewer_data(True, True), room_data(6, block), block_data(8, block),
                         dom_data(), obs.steps_track()[0])
