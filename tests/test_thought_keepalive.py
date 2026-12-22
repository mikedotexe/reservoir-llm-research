#!/usr/bin/env python3
"""Unit tests for Thought Keep-Alive (`probes/thought_keepalive_31b.py` & `probes/thought_keepalive_reading.py`)."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for _p in (
    str(ROOT / "probes"),
    str(ROOT / "desktop" / "ReservoirScope" / "layer_writer"),
    str(ROOT / "research" / "arms"),
    str(ROOT / "lock_solve"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import thought_keepalive_31b as KA  # noqa: E402
import thought_keepalive_reading as KAR  # noqa: E402


class TestThoughtKeepAlive(unittest.TestCase):
    def test_one_sided_gram_schmidt_removes_positive_closure_component_and_preserves_opposing(self) -> None:
        rng = np.random.default_rng(42)
        d_close = rng.normal(0.0, 1.0, 64)
        d_close /= np.linalg.norm(d_close)

        # Positive alignment with closure -> projected strictly to 90.0 deg (`dot == 0`)
        d_pos = 0.75 * d_close + 0.65 * rng.normal(0.0, 1.0, 64)
        d_perp, ang_deg = KA.compute_second_wind_vector(d_pos, d_close)
        self.assertAlmostEqual(float(np.linalg.norm(d_perp)), 1.0, places=7)
        self.assertAlmostEqual(float(d_perp @ d_close), 0.0, places=7)
        self.assertAlmostEqual(ang_deg, 90.0, places=1)

        # Already opposing closure (`dot < 0`) -> left untouched (`angle > 90 deg`)
        d_neg = -0.60 * d_close + 0.80 * d_perp
        d_neg /= np.linalg.norm(d_neg)
        d_out, ang_neg = KA.compute_second_wind_vector(d_neg, d_close)
        self.assertGreater(ang_neg, 120.0)
        self.assertTrue(np.allclose(d_out, d_neg, atol=1e-7))

    def test_minimal_imposition_envelope_decays_after_launch_and_surges_on_eos_cliff(self) -> None:
        # Breath 1 begins at 0.0 imposition when p_eos is tiny
        s_b1, surged_b1 = KA.second_wind_envelope(breath_idx=1, token_in_breath=5, prev_p_eos=0.001)
        self.assertEqual(s_b1, 0.0)
        self.assertFalse(surged_b1)

        # Breath 2 starts at 1.0 at token 0 and decays below 0.15 by token 60 when p_eos is calm
        s_b2_t0, _ = KA.second_wind_envelope(breath_idx=2, token_in_breath=0, prev_p_eos=0.001)
        s_b2_t60, _ = KA.second_wind_envelope(breath_idx=2, token_in_breath=60, prev_p_eos=0.001)
        self.assertAlmostEqual(s_b2_t0, 1.0, places=6)
        self.assertLess(s_b2_t60, 0.15)

        # Rising p_eos mid-breath triggers demand surge back up toward 1.0
        s_surge, surged = KA.second_wind_envelope(breath_idx=2, token_in_breath=60, prev_p_eos=0.085)
        self.assertAlmostEqual(s_surge, 1.0, places=6)
        self.assertTrue(surged)

    def test_reading_summary_and_markdown_table(self) -> None:
        sample = [
            {
                "arm": "kv-secondwind-L50",
                "seed": 20261221,
                "breath": 1,
                "push_layer": 50,
                "tokens": 140,
                "kv_pos_end": 165,
                "boundary_kind": "pre_eos_second_wind",
                "boundary_p_eos": 0.068,
                "mid_breath_eos_surges": 2,
                "push_strength": 0.0,
                "mean_effective_push": 0.02,
                "l24_step_angle_deg": None,
                "l24_angle_from_b1_deg": None,
                "post_breath_surprise_bits": None,
                "text": "A long opening thought about crystal geometry and time.",
            },
            {
                "arm": "kv-secondwind-L50",
                "seed": 20261221,
                "breath": 10,
                "push_layer": 50,
                "tokens": 155,
                "kv_pos_end": 1520,
                "boundary_kind": "pre_eos_second_wind",
                "boundary_p_eos": 0.074,
                "mid_breath_eos_surges": 3,
                "push_strength": 0.112,
                "mean_effective_push": 0.031,
                "l24_step_angle_deg": 41.5,
                "l24_angle_from_b1_deg": 58.2,
                "post_breath_surprise_bits": 0.44,
                "text": "I wonder what my own silence sounds like when the wave shifts?",
            },
        ]
        s = KAR.summarize_arm(sample)
        self.assertEqual(s["push_layer"], 50)
        self.assertAlmostEqual(s["depth_pct"], 83.3)
        self.assertEqual(s["pre_eos_second_winds"], 2)
        self.assertEqual(s["any_inward"], 1)
        md = KAR.render_markdown({"kv-secondwind-L50": sample}, {"kv-secondwind-L50": s})
        self.assertIn("L50 (`83.3%`)", md)


if __name__ == "__main__":
    unittest.main()
