"""Checks of 3-D Reservoir Josephson junctions, Dyson pinhole Green's solver, topological
ring supercurrents, and the Two-Chamber Gemma-4 31B supercurrent memory valve in josephson_flow.py.

    python -m unittest discover -s lock_solve/tests -v
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

try:
    import numpy as np
except ImportError:
    np = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@unittest.skipIf(np is None, "numpy is not installed")
class JosephsonFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import cube3d
        import josephson_flow
        import llm_hippocampus

        cls.C3 = cube3d
        cls.JF = josephson_flow
        cls.LH = llm_hippocampus

    def test_ast_locality_forbids_direct_neural_wires(self):
        self.assertTrue(self.JF.assert_no_pairwise_reservoir_forces())

    def test_dyson_3d_pinhole_solver_matches_brute_force_3d_gauge_lattice(self):
        pos = self.JF.two_chamber_positions()
        pins = self.JF.circular_pinhole_coords(2)
        junc = self.JF.PinholeJunction3D.build(pos, pins, reach=0.1635, relax_sweeps=220)

        u_pin = complex(np.exp(0.95j))
        z_src = np.exp(1j * np.linspace(-1.2, 2.1, len(pos)))
        felt_dyson, j_dyson = junc.step_field(z_src, u_pin=u_pin)

        # Brute-force 3-D lattice propagation with Peierls gauge link across x=8 <-> x=9 pinhole
        src3 = np.einsum("k,kzyx->zyx", z_src, junc.masks)
        psi = np.zeros((19, 19, 19), dtype=np.complex128)
        for _ in range(220):
            nb = self.C3.spread3d(psi * junc.open_mask)
            for z_p, y_p in pins:
                nb[z_p, y_p, 9] += (u_pin - 1.0) * psi[z_p, y_p, 8]
                nb[z_p, y_p, 8] += (np.conj(u_pin) - 1.0) * psi[z_p, y_p, 9]
            psi = np.where(junc.open_mask, 0.1635 * nb + src3, 0.0)

        felt_bf = np.einsum("kzyx,zyx->k", junc.masks, psi) - junc.g_self * z_src
        j_bf = float(sum(np.imag(np.conj(psi[z_p, y_p, 8]) * np.conj(u_pin) * psi[z_p, y_p, 9]) for z_p, y_p in pins))

        self.assertLess(float(np.max(np.abs(felt_dyson - felt_bf))), 2e-5)
        self.assertLess(abs(j_dyson - j_bf), 2e-5)

    def test_dc_josephson_sinusoidal_law_and_sealed_zero_current(self):
        dc = self.JF.measure_dc_josephson(copies=2, seed=101)
        self.assertGreater(dc["dc_sin_correlation_r"], 0.995)
        self.assertEqual(dc["sealed_max_abs_current"], 0.0)
        self.assertLess(dc["free_relax_open_final_abs_dphi_rad"], 0.25)
        self.assertGreater(dc["free_relax_sealed_final_abs_dphi_rad"], 1.0)

    def test_topological_ring_supercurrent_holds_winding_and_sign_parity(self):
        ring = self.JF.measure_topological_ring_supercurrent(copies=2, steps=1600, seed=331)
        s_neg = ring["sectors"]["W=-1"]
        s_zero = ring["sectors"]["W=+0"]
        s_pos = ring["sectors"]["W=+1"]
        self.assertEqual(s_neg["winding_preserved"], "2/2")
        self.assertEqual(s_zero["winding_preserved"], "2/2")
        self.assertEqual(s_pos["winding_preserved"], "2/2")
        self.assertGreater(s_pos["j_theta_late"], 1e-4)
        self.assertLess(s_neg["j_theta_late"], -1e-4)
        self.assertLess(abs(s_zero["j_theta_late"]), 0.25 * s_pos["j_theta_late"])

    def test_two_chamber_josephson_memory_valve_protects_real_31b_episodes(self):
        data_root = self.LH.default_data_root()
        if not (data_root / "reservoir-31b-2026-12-17").is_dir():
            self.skipTest("Gemma-4 31B saved capture directory not present")
        d31 = self.LH.load_gemma31b_regimes(data_root)
        valve = self.JF.measure_josephson_memory_valve_31b(d31, copies=2, seed=441)
        self.assertEqual(valve["sealed_wall_transmitted_norm"], 0.0)
        arms = valve["arms"]
        self.assertGreaterEqual(arms["josephson_valve"]["mean_top1"], 0.90)
        self.assertGreater(
            arms["josephson_valve"]["mean_top1"] - arms["single_pond_no_baffle"]["mean_top1"],
            0.40,
        )
        self.assertGreater(
            arms["josephson_valve"]["mean_top1"] - arms["sealed_baffle_no_pinhole"]["mean_top1"],
            0.40,
        )
        self.assertGreater(
            arms["josephson_valve"]["mean_top1"] - arms["wrong_sign_valve"]["mean_top1"],
            0.40,
        )


if __name__ == "__main__":
    unittest.main()
