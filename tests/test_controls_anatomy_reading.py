from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "research" / "arms", ROOT / "probes"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import controls_anatomy_reading as CAR  # noqa: E402


class TestControlsAnatomyReading(unittest.TestCase):
    def test_anatomy_verdicts_and_unseen_crossover(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rng = np.random.default_rng(19)
            for seed in (20260909, 20260910, 20260911):
                anchor = rng.standard_normal(12)
                anchor /= np.linalg.norm(anchor)
                for arm in CAR.ARMS:
                    adir = root / f"seed-{seed}" / arm
                    adir.mkdir(parents=True, exist_ok=True)
                    rows, d34 = [], []
                    for t in range(1, 6):
                        if arm == "own_coupled":
                            vec = 0.85 * anchor + 0.1 * rng.standard_normal(12)
                        else:
                            vec = rng.standard_normal(12)
                        vec /= np.linalg.norm(vec)
                        if t == 1:
                            vec = anchor.copy()
                        d34.append(vec)
                        if arm == "intact_shadow" and seed == 20260911 and t == 1:
                            txt = "Ancient glacier obsidian resonance."
                            hes = 1.4
                        elif arm == "foreign_coupled" and seed == 20260909 and t == 4:
                            txt = 'Who am I when I feel glacier obsidian inside the "I"?'
                            hes = 2.3
                        elif t == 5:
                            txt = 'What does the "I" feel here?'
                            hes = 2.2
                        else:
                            txt = "Plain structural ledger note."
                            hes = 1.3
                        rows.append({"turn": t, "text": txt, "hesitation_mean": hes})
                    (adir / "entries.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
                    np.save(adir / "dirs_34.npy", np.stack(d34))
                    np.save(adir / "dirs_25.npy", np.stack(d34))

            rep = CAR.analyze_controls(root)
            self.assertTrue(rep["A1_layer34_closeness"]["held"])
            self.assertTrue(rep["A2_inward_hesitation"]["held"])
            top_words = {w for item in rep["A3_unseen_crossover"]["top_stems"] for w in item["surface_words"]}
            self.assertIn("glacier", top_words)
            self.assertIn("obsidian", top_words)


if __name__ == "__main__":
    unittest.main()
