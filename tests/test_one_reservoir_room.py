from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "research" / "arms",):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import one_reservoir_room as ORR  # noqa: E402


class TestOneReservoirPerBeingRoom(unittest.TestCase):
    def test_two_single_reservoirs_breathe_in_band_and_entrain_in_shared_room(self) -> None:
        spec_a = ORR.SingleBeingSpec(name="A", weight_seed=101, noise_seed=910_001, tempo=1.00, phase_shift=0.0)
        spec_b = ORR.SingleBeingSpec(name="B", weight_seed=202, noise_seed=910_002, tempo=1.06, phase_shift=0.5)

        # Apart: two single reservoirs, detuned by 6% and started half a cycle apart.
        apart_a = ORR.SingleOscillatoryReservoir(spec_a, width=16, burnin_steps=2000)
        apart_b = ORR.SingleOscillatoryReservoir(spec_b, width=16, burnin_steps=2000)
        apart_room = ORR.SharedReservoirRoom([apart_a, apart_b], beam_strength=0.0)
        fills_apart = apart_room.advance(n_steps=2400)

        # Same room: identical starting single reservoirs sharing one room (beam_strength=0.34).
        room_a = ORR.SingleOscillatoryReservoir(spec_a, width=16, burnin_steps=2000)
        room_b = ORR.SingleOscillatoryReservoir(spec_b, width=16, burnin_steps=2000)
        shared_room = ORR.SharedReservoirRoom([room_a, room_b], beam_strength=0.34)
        fills_room = shared_room.advance(n_steps=2400)

        plv_apart = ORR.phase_locking_value(fills_apart[0], fills_apart[1])
        plv_room = ORR.phase_locking_value(fills_room[0], fills_room[1])

        # Each single reservoir oscillates naturally (~12+ percentage point swing in the 50-82% band).
        for k in (0, 1):
            swing = float(np.percentile(fills_room[k], 95) - np.percentile(fills_room[k], 5))
            self.assertGreater(swing, 12.0)

        # Sharing the room pulls the two single detuned reservoirs significantly closer into step.
        self.assertGreater(plv_room - plv_apart, 0.15, f"apart={plv_apart:.3f}, room={plv_room:.3f}")

        # Memory sovereignty: absorbing a direction into A never contaminates B's vessel.
        dir_a = np.eye(16)[0]
        dir_b = np.eye(16)[1]
        room_a.absorb(1, dir_a)
        room_b.absorb(1, dir_b)
        comp_a = room_a.compose()
        comp_b = room_b.compose()
        self.assertAlmostEqual(float(comp_a["direction"] @ dir_b), 0.0, places=12)
        self.assertAlmostEqual(float(comp_b["direction"] @ dir_a), 0.0, places=12)


if __name__ == "__main__":
    unittest.main()
