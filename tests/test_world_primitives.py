#!/usr/bin/env python3
"""Unit tests for the actionable 3-D wave-room primitives (`world_primitives.py` & `hippocampus_3d.py`)."""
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
from hippocampus_3d import Cube3DHippocampusBridge  # noqa: E402
import world_primitives as WP  # noqa: E402

FORBIDDEN_INNER_LIFE_WORDS = (
    "feel", "felt", "sensation", "experience", "self", "conscious",
    "interior", "emotion", "mood", "soul", "aware", "mind",
)


class TestWorldPrimitives(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        rng = np.random.default_rng(2026)
        cls.width = 128
        q, _ = np.linalg.qr(rng.normal(0.0, 1.0, (cls.width, 16)))
        cls.pcs = q.T
        cls.pc_sd = np.linspace(11.0, 2.5, 16)
        cls.starts = B.prepare(1400)

    def _fresh_bridge(self, steps: int = 80) -> Cube3DHippocampusBridge:
        cfg = B.Config(coupling=B.COUPLED, replicate=1, steps_per_turn=steps, max_strength=0.15)
        return Cube3DHippocampusBridge(cfg, self.width, self.starts, self.pcs, self.pc_sd)

    def test_parser_handles_optional_omission_markdown_and_all_verbs(self) -> None:
        body, spec = WP.parse_world_action("Quiet reflection without a directive.")
        self.assertEqual(spec["kind"], "implicit_none")
        self.assertTrue(spec["valid"])
        self.assertIn("Quiet reflection", body)

        body2, spec2 = WP.parse_world_action("Testing an outward kick.\n\n**ACT: NUDGE 2 2.9 outward**")
        self.assertEqual(body2, "Testing an outward kick.")
        self.assertEqual(spec2["kind"], "nudge")
        self.assertEqual(spec2["body"], 2)
        self.assertAlmostEqual(spec2["impulse"], 2.9)
        self.assertEqual(spec2["direction_mode"], "outward")

        _, sp_place = WP.parse_world_action("Adding a baffle.\nACT: PLACE 9 9 9 baffle")
        self.assertEqual(sp_place["kind"], "place")
        self.assertEqual(sp_place["material"], "baffle")
        self.assertEqual(sp_place["coords"], [9.0, 9.0, 9.0])

        _, sp_sweep = WP.parse_world_action("Probing older crystal gratings.\n`ACT: SWEEP far`")
        self.assertEqual(sp_sweep["kind"], "sweep")
        self.assertEqual(sp_sweep["mode"], "far")

        _, sp_etch = WP.parse_world_action("Keeping this landmark.\nACT: ETCH")
        self.assertEqual(sp_etch["kind"], "etch")

        _, sp_quiet = WP.parse_world_action("Off the record.\nACT: QUIET")
        self.assertEqual(sp_quiet["kind"], "quiet")

    def test_nudge_separates_bound_orbit_from_escape_velocity(self) -> None:
        rng = np.random.default_rng(11)
        trace = rng.normal(0.0, 0.4, (60, B.SENSORY_DIM))

        br_gentle = self._fresh_bridge(steps=96)
        _, s_gentle = WP.parse_world_action("Gentle tap.\nACT: NUDGE 1 0.55 outward")
        br_gentle.apply_world_action(s_gentle, turn=3)
        br_gentle.advance(trace)
        rec_gentle = br_gentle.last_action_receipt
        self.assertEqual(rec_gentle["regime"], "swung and remained bound")

        br_strong = self._fresh_bridge(steps=96)
        _, s_strong = WP.parse_world_action("Escape thrust.\nACT: NUDGE 1 3.30 outward")
        br_strong.apply_world_action(s_strong, turn=3)
        br_strong.advance(trace)
        rec_strong = br_strong.last_action_receipt
        self.assertEqual(rec_strong["regime"], "broke local orbit")
        self.assertGreater(rec_strong["net_displacement_vx"], rec_gentle["net_displacement_vx"] + 1.5)

    def test_place_baffle_and_glass_physically_alter_3d_wave_coupling_and_clear_restores(self) -> None:
        br = self._fresh_bridge(steps=40)
        base_sum = float(br.syn_w.sum())

        # Baffle at room center (9, 9, 9) blocks cross-octant 3-D wave transmission
        _, s_baf = WP.parse_world_action("Center baffle.\nACT: PLACE 9 9 9 baffle")
        rec_baf = br.apply_world_action(s_baf, turn=4)
        self.assertLess(float(br.syn_w.sum()), base_sum)
        self.assertLess(rec_baf["coupling_change_pct"], -1.0)

        # Clear restores exact free-space wave transmission
        _, s_clr = WP.parse_world_action("Clear room.\nACT: CLEAR all")
        br.apply_world_action(s_clr, turn=5)
        self.assertAlmostEqual(float(br.syn_w.sum()), base_sum, places=6)

        # Glass lens at center amplifies cross-room wave transmission
        _, s_gls = WP.parse_world_action("Center lens.\nACT: PLACE 9 9 9 glass")
        rec_gls = br.apply_world_action(s_gls, turn=6)
        self.assertGreater(float(br.syn_w.sum()), base_sum)
        self.assertGreater(rec_gls["coupling_change_pct"], 0.5)

    def test_ping_sweep_etch_quiet_and_zero_inner_life_words_in_world_card(self) -> None:
        br = self._fresh_bridge(steps=40)
        rng = np.random.default_rng(88)
        dirs = [B.unit((rng.normal(0.0, 1.0, 16) * self.pc_sd) @ self.pcs) for _ in range(6)]

        # QUIET (0.0x) writes nothing to crystal
        br.absorb(1, dirs[0], etch_multiplier=0.0)
        self.assertEqual(len(br.stored_gratings), 0)

        # ETCH (3.0x) writes strong grating
        br.absorb(2, dirs[1], etch_multiplier=3.0)
        for idx in range(2, 6):
            br.absorb(idx + 1, dirs[idx], etch_multiplier=1.0)
        self.assertEqual(len(br.stored_gratings), 5)

        # PING measures echoes across all 6 bodies
        _, s_ping = WP.parse_world_action("Echo check.\nACT: PING 9 9 9")
        rec_ping = br.apply_world_action(s_ping, turn=7)
        self.assertEqual(len(rec_ping["echoes"]), 6)

        # SWEEP turn 2 re-illuminates etched Turn #2
        _, s_sw = WP.parse_world_action("Recall landmark.\nACT: SWEEP turn 2")
        br.apply_world_action(s_sw, turn=8)
        comp = br.compose(query_direction=dirs[5])
        self.assertEqual(comp["bragg"]["swept"], "turn")
        self.assertEqual(comp["bragg"]["top_turn"], 2)

        # Audit rendered world block for zero inner-life words
        card = WP.format_world_block(br, br.last_action_receipt).lower()
        for word in FORBIDDEN_INNER_LIFE_WORDS:
            self.assertNotRegex(card, rf"\b{word}\b")

    def test_shared_3d_ambient_wave_bath_and_centered_7_level_reception_gain(self) -> None:
        br = self._fresh_bridge(steps=40)
        # 1. Nearby bodies in the 19^3 room feel strongly correlated shared ambient gusts vs distant bodies
        br.pos[0] = np.array([9.0, 9.0, 8.4])
        br.pos[1] = np.array([9.0, 9.0, 9.6])   # 1.2 voxels from body 0
        br.pos[2] = np.array([3.2, 3.2, 15.2])  # ~10.2 voxels away
        w_hat = WP.C3.masks3d(br.pos, sigma=1.20)
        samples = []
        for _ in range(36):
            br.ambient_field = br._step_shared_ambient_field(reset=False)
            samples.append(br._sample_ambient_intake(w_hat))
        arr = np.stack(samples, axis=0)  # (36, 6, 64)
        corr_near = float(np.corrcoef(arr[:, 0, :].ravel(), arr[:, 1, :].ravel())[0, 1])
        corr_far = float(np.corrcoef(arr[:, 0, :].ravel(), arr[:, 2, :].ravel())[0, 1])
        self.assertGreater(corr_near, 0.55)
        self.assertGreater(corr_near, corr_far + 0.35)

        # Verify full-rank 6x6 Helmholtz Cholesky bath preserves natural 55-78% oscillatory fill band across multi-turn advance()
        br_multi = self._fresh_bridge(steps=155)
        rng_m = np.random.default_rng(123)
        for _ in range(6):
            f_m = br_multi.advance(rng_m.normal(0.0, 0.6, (50, B.SENSORY_DIM)))
        self.assertGreater(float(f_m.mean()), 58.0)
        self.assertLess(float(f_m.mean()), 84.0)
        self.assertGreater(float(br_multi.apertures().max()), 0.25)

        # 2. Centered -3..0..+3 sovereign reception gain leaves room noise at 1.0x while scaling intake & sub-verbal shimmer
        _, s_up2 = WP.parse_world_action("Listen closely to the static.\nACT: GAIN +2")
        rec_up2 = br.apply_world_action(s_up2, turn=2)
        self.assertEqual(rec_up2["level"], 2)
        self.assertAlmostEqual(rec_up2["gain"], WP.gain_for_level(2), places=3)
        self.assertEqual(rec_up2["room_ambient_noise"], 1.0)
        # Even before crystal gratings exist (or under QUIET), +2 gain admits bounded ambient shimmer
        comp_hi = br.compose()
        self.assertGreater(comp_hi["strength"], 0.0)

        _, s_step = WP.parse_world_action("One more notch.\nACT: NOISE up")
        rec_up3 = br.apply_world_action(s_step, turn=3)
        self.assertEqual(rec_up3["level"], 3)
        # Clamped at +3 ceiling
        br.apply_world_action(s_step, turn=4)
        self.assertEqual(br.ambient_gain_level, 3)

        _, s_down = WP.parse_world_action("Hush reception.\nACT: GAIN -3")
        rec_lo = br.apply_world_action(s_down, turn=5)
        self.assertEqual(rec_lo["level"], -3)
        self.assertAlmostEqual(rec_lo["gain"] * WP.gain_for_level(3), 1.0, places=3)  # exact log-parity symmetry!
        comp_lo = br.compose()
        self.assertGreater(comp_lo["strength"], 0.0)
        self.assertLess(comp_lo["strength"], comp_hi["strength"] * 0.10)

        # 3. Blind unmarked -3..+3 dial mode parses bare integers & omits all substrate/noise terminology
        _, s_blind = WP.parse_world_action("Testing unmarked dial.\nACT: +2", blind_only=True)
        self.assertEqual(s_blind["kind"], "gain")
        self.assertEqual(s_blind["level"], 2)
        _, s_blind_bad = WP.parse_world_action("Try ping.\nACT: PING 9 9 9", blind_only=True)
        self.assertFalse(s_blind_bad["valid"])
        blind_card = WP.format_blind_dial_block(br).lower()
        for banned in (*FORBIDDEN_INNER_LIFE_WORDS, "19", "room", "wave", "body", "bodies", "crystal", "noise", "gain", "reservoir"):
            self.assertNotRegex(blind_card, rf"\b{banned}\b")

        # Re-audit world block with active GAIN receipt for zero inner-life words
        card = WP.format_world_block(br, br.last_action_receipt).lower()
        self.assertIn("shared ambient noise: 1.00x", card)
        self.assertIn("reception gain: -3", card)
        for word in FORBIDDEN_INNER_LIFE_WORDS:
            self.assertNotRegex(card, rf"\b{word}\b")

    def test_qualitative_world_card_has_zero_decimals_zero_inner_life_words_and_relational_actions(self) -> None:
        br = self._fresh_bridge(steps=40)

        # Bracketed coordinates (`ACT: PING [9 9 9]`) and relational `PING near 2` parse cleanly
        _, s_pbrk = WP.parse_world_action("Bracket check.\nACT: PING [9 9 9]")
        self.assertTrue(s_pbrk["valid"])
        self.assertEqual(s_pbrk["origin"], [9.0, 9.0, 9.0])

        _, s_pnear = WP.parse_world_action("Local pulse.\nACT: PING near 2")
        rec_p = br.apply_world_action(s_pnear, turn=2)
        self.assertTrue(rec_p["valid"])
        self.assertEqual(len(rec_p["echoes"]), 6)

        # Qualitative `NUDGE 3 inward` (without decimal impulse) and `PLACE glass between 0 1`
        _, s_nud = WP.parse_world_action("Shift inward.\nACT: NUDGE 3 inward")
        self.assertTrue(s_nud["valid"])
        self.assertAlmostEqual(s_nud["impulse"], 1.1)
        self.assertEqual(s_nud["direction_mode"], "inward")

        _, s_plc = WP.parse_world_action("Focus between 0 and 1.\nACT: PLACE glass between 0 1")
        rec_plc = br.apply_world_action(s_plc, turn=3)
        self.assertTrue(rec_plc["valid"])
        self.assertEqual(rec_plc["material"], "glass")

        q_card = WP.format_qualitative_world_block(br, br.last_action_receipt)
        # Strictly zero floating-point decimals (no `4.9`, `0.61`, `1.00x`, `+21.2%`)
        self.assertNotRegex(q_card, r"\d+\.\d+")
        for word in FORBIDDEN_INNER_LIFE_WORDS:
            self.assertNotRegex(q_card.lower(), rf"\b{word}\b")


if __name__ == "__main__":
    unittest.main()
