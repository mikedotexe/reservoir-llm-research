#!/usr/bin/env python3
"""Unit tests for Reservoir Scope's 3-D Spatial Hippocampus bridge (`hippocampus_3d.py`)."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for _p in (
    str(ROOT / "desktop" / "ReservoirScope" / "layer_writer"),
    str(ROOT / "research" / "arms"),
    str(ROOT / "lock_solve"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import beneath_reference as B  # noqa: E402
from hippocampus_3d import CRYSTAL_VOXELS, Cube3DHippocampusBridge  # noqa: E402


class TestCube3DHippocampusBridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        ground_path = ROOT / "research" / "outputs" / "reservoir-31b-2026-12-17" / "native-31b" / "ground.npz"
        if ground_path.exists():
            with np.load(ground_path) as z:
                cls.pcs = np.asarray(z["pcs"][:16], dtype=np.float64)
                cls.pc_sd = np.asarray(z["pc_sd"][:16], dtype=np.float64)
                cls.width = cls.pcs.shape[1]
        else:
            rng = np.random.default_rng(42)
            cls.width = 128
            q, _ = np.linalg.qr(rng.normal(0.0, 1.0, (cls.width, 16)))
            cls.pcs = q.T
            cls.pc_sd = np.linspace(12.0, 3.0, 16)
        cls.starts = B.prepare(1400)

    def test_spin6_bragg_crystal_diffracts_matching_episode_in_fixed_volume(self) -> None:
        cfg = B.Config(coupling=B.COUPLED, replicate=1, steps_per_turn=40, max_strength=0.18)
        bridge = Cube3DHippocampusBridge(cfg, self.width, self.starts, self.pcs, self.pc_sd)
        self.assertEqual(bridge.crystal_h.shape, (19, 19, 19))
        self.assertEqual(bridge.crystal_h.size, CRYSTAL_VOXELS)

        rng = np.random.default_rng(20261219)
        dirs = []
        for _ in range(12):
            c = rng.normal(0.0, 1.0, 16) * self.pc_sd
            d = B.unit(c @ self.pcs)
            dirs.append(d)

        for idx in range(10):
            prev_d = dirs[idx - 1] if idx > 0 else None
            bridge.absorb(idx + 1, dirs[idx], prev_direction=prev_d)

        # Query with episode #4's exact trajectory key (dirs[3] arrived from dirs[2])
        composed = bridge.compose(query_direction=dirs[3], prev_query_direction=dirs[2])
        bragg = composed["bragg"]
        self.assertTrue(bragg["active"])
        self.assertEqual(bragg["top_turn"], 4)
        self.assertGreater(bragg["resonance"], 0.85)
        self.assertGreater(bragg["crystal_fidelity"], 0.70)
        self.assertGreater(composed["strength"], 0.0)
        self.assertLessEqual(composed["strength"], cfg.max_strength + 1e-9)

    def test_coupled_planets_drift_and_rewire_while_isolated_planets_stay_put(self) -> None:
        rng = np.random.default_rng(77)
        trace = rng.normal(0.0, 1.2, (90, B.SENSORY_DIM))
        # Inject strong structured correlation on planet channels 0 and 1
        shared = np.sin(np.linspace(0, 6.0 * np.pi, 90))[:, None]
        trace[:, 0:3] += 2.0 * shared
        trace[:, 3:6] += 2.0 * shared

        cfg_c = B.Config(coupling=B.COUPLED, replicate=1, steps_per_turn=80, max_strength=0.18)
        br_c = Cube3DHippocampusBridge(cfg_c, self.width, self.starts, self.pcs, self.pc_sd)
        fills_c = br_c.advance(trace)
        geom_c = br_c.last_telemetry

        self.assertEqual(fills_c.shape, (6, 80))
        self.assertTrue(np.all(np.isfinite(fills_c)))
        self.assertGreater(float(fills_c.mean()), 45.0)
        self.assertLess(float(fills_c.mean()), 88.0)
        self.assertGreater(geom_c["planet_drift_step"], 0.01)
        self.assertGreater(geom_c["planet_weight_shift_total"], 0.005)
        pos_arr = np.asarray(geom_c["planet_positions"])
        self.assertTrue(np.all(pos_arr >= 2.5 - 1e-6))
        self.assertTrue(np.all(pos_arr <= 15.5 + 1e-6))

        cfg_i = B.Config(coupling=B.ISOLATED, replicate=1, steps_per_turn=80, max_strength=0.18)
        br_i = Cube3DHippocampusBridge(cfg_i, self.width, self.starts, self.pcs, self.pc_sd)
        _ = br_i.advance(trace)
        self.assertEqual(br_i.last_telemetry["planet_drift_step"], 0.0)
        self.assertEqual(br_i.last_telemetry["planet_weight_shift_total"], 0.0)


if __name__ == "__main__":
    unittest.main()
