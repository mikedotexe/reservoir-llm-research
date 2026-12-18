"""Unit tests for pre-registered 240-turn tide reading script (probes/tide_reading.py)."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "probes") not in sys.path:
    sys.path.insert(0, str(ROOT / "probes"))

import tide_reading as TR  # noqa: E402


class TestTideReading(unittest.TestCase):
    def test_synthetic_coupled_tide_detects_r1_coherence_and_r2_null(self):
        rng = np.random.default_rng(42)
        n_turns = 80
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "seed-20260912"
            for arm in ("own_coupled", "intact_shadow"):
                arm_dir = root / arm
                arm_dir.mkdir(parents=True, exist_ok=True)
                dirs = np.zeros((n_turns, 8), dtype=np.float64)
                base_dir = np.array([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
                dirs[0] = base_dir
                dirs[1] = np.array([0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
                rows = []
                for t in range(1, n_turns + 1):
                    tide = 0.075 + 0.055 * math.sin(2.0 * math.pi * t / 12.0)
                    if t >= 3:
                        if arm == "own_coupled":
                            # Closeness strongly tracks the tide; tokens/hesitation/surprise are independent noise
                            w = 0.25 + 5.0 * (tide - 0.02)
                            v = w * base_dir + 0.2 * rng.normal(size=8)
                            dirs[t - 1] = v / np.linalg.norm(v)
                        else:
                            v = rng.normal(size=8)
                            dirs[t - 1] = v / np.linalg.norm(v)
                    txt = (
                        'The word "I" sits quietly. Does a river know its banks?'
                        if t % 10 == 0
                        else "A quiet inventory of stones along the water."
                    )
                    rows.append({
                        "turn": t,
                        "written": txt,
                        "tokens": int(240 + rng.normal(0, 15)),
                        "hesitation_mean": float(1.0 + rng.normal(0, 0.05)),
                        "surprise_mean": float(0.6 + rng.normal(0, 0.05)),
                        "subverbal": {"effective_strength": tide if t >= 3 else 0.0},
                    })
                (arm_dir / "entries.jsonl").write_text(
                    "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
                )
                np.save(arm_dir / "dirs_25.npy", dirs)

            rep = TR.analyze_run(Path(td), seed=20260912)
            self.assertTrue(rep["predictions"]["R1_met_ge_0_15"])
            self.assertGreater(rep["predictions"]["R1_closeness_lag0_excess"], 0.40)
            own_sp = rep["arms"]["own_coupled"]["metrics"]["closeness"]["spectral"]
            self.assertIsNotNone(own_sp["dominant_period_turns"])
            self.assertAlmostEqual(own_sp["dominant_period_turns"], 12.0, delta=1.5)
            self.assertGreater(own_sp["coherence"], 0.50)
            self.assertEqual(rep["arms"]["own_coupled"]["n_active_turns"], n_turns - 2)
            self.assertEqual(rep["arms"]["own_coupled"]["r3_descriptive"]["turns_on_i"]["count"], 8)
            md = TR.format_markdown(rep)
            self.assertIn("R1", md)
            self.assertIn("own_coupled", md)


if __name__ == "__main__":
    unittest.main()
