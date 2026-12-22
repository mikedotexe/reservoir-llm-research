#!/usr/bin/env python3
"""Unit tests for the Full-Rank `336 x 19^3` (`5,376`-D) Spin-(1+3) `lm_head` Crystal Bank."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for _p in (
    str(ROOT / "desktop" / "ReservoirScope" / "layer_writer"),
    str(ROOT / "lock_solve"),
    str(ROOT / "research" / "arms"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fullrank_crystal_3d import FullRankSpinCrystal3D, unit_np  # noqa: E402


class TestFullRankSpinCrystal3D(unittest.TestCase):
    def test_single_memory_full_5376_rank_unity_fidelity(self) -> None:
        crystal = FullRankSpinCrystal3D(width=5376, port_dim=16, key_ports=48, episodic_spin=3, use_mlx=False)
        self.assertEqual(crystal.n_banks, 336)
        self.assertEqual(crystal.n_open, 6384)
        self.assertAlmostEqual(crystal.memory_megabytes(), 32.73, places=1)

        rng = np.random.default_rng(101)
        k = unit_np(rng.normal(size=5376))
        v = unit_np(rng.normal(size=5376))
        receipt = crystal.write_episodic_h6(k, v, gain=1.0)
        self.assertEqual(receipt["episodes"], 1)

        v_hat, amp = crystal.query_episodic_h6(k)
        cos = float(np.dot(unit_np(v_hat), v))
        self.assertGreater(amp, 0.999)
        self.assertGreater(cos, 0.99999)

    def test_multi_episode_top1_recall_and_speckle_suppression(self) -> None:
        crystal = FullRankSpinCrystal3D(width=5376, port_dim=16, key_ports=48, episodic_spin=3, use_mlx=False)
        rng = np.random.default_rng(202)
        n_mem = 48
        keys = np.array([unit_np(rng.normal(size=5376)) for _ in range(n_mem)], dtype=np.float32)
        vals = np.array([unit_np(rng.normal(size=5376)) for _ in range(n_mem)], dtype=np.float32)

        for i in range(n_mem):
            crystal.write_episodic_h6(keys[i], vals[i], gain=1.0)

        hits = 0
        true_peaks = []
        for i in range(n_mem):
            v_hat, _ = crystal.query_episodic_h6(keys[i])
            sims = vals @ v_hat
            if int(np.argmax(sims)) == i:
                hits += 1
            true_peaks.append(float(sims[i]))
        self.assertEqual(hits, n_mem)

        # Unrelated key query suppresses speckle by ~1 / sqrt(5376) across vocabulary directions
        k_unrelated = unit_np(rng.normal(size=5376))
        v_noise, _ = crystal.query_episodic_h6(k_unrelated)
        noise_peak = float(np.max(np.abs(vals @ v_noise)))
        self.assertGreater(float(np.mean(true_peaks)), 8.0 * max(noise_peak, 1e-4))

    def test_paraphrase_resilience_and_h1_habit_accumulation(self) -> None:
        crystal = FullRankSpinCrystal3D(width=5376, port_dim=16, key_ports=48, episodic_spin=3, use_mlx=False)
        rng = np.random.default_rng(303)
        k_orig = unit_np(rng.normal(size=5376))
        v_target = unit_np(rng.normal(size=5376))
        crystal.write_episodic_h6(k_orig, v_target, gain=1.0)

        # Paraphrased key at ~0.85 cosine similarity still constructively diffracts Spin-+3 grating
        ortho = rng.normal(size=5376).astype(np.float32)
        ortho -= float(np.dot(ortho, k_orig)) * k_orig
        ortho = unit_np(ortho)
        k_paraphrase = unit_np(0.85 * k_orig + np.sqrt(1.0 - 0.85**2) * ortho)
        v_para, _ = crystal.query_episodic_h6(k_paraphrase)
        self.assertGreater(float(np.dot(unit_np(v_para), v_target)), 0.45)

        # Spin-+1 H_1 habit accumulation tracks repeated semantic unembedding neighborhood
        v_habit = unit_np(rng.normal(size=5376))
        for _ in range(4):
            crystal.write_habit_h1(k_orig, v_habit, weight=0.35)
        h1_out, h1_amp = crystal.query_habit_h1(k_orig)
        self.assertGreater(h1_amp, 0.25)
        self.assertGreater(float(np.dot(unit_np(h1_out), v_habit)), 0.90)

        crystal.reset_all()
        self.assertEqual(crystal.episodes_written, 0)
        self.assertEqual(crystal.habit_writes, 0)
        _, amp_after = crystal.query_habit_h1(k_orig)
        self.assertEqual(amp_after, 0.0)


if __name__ == "__main__":
    unittest.main()
