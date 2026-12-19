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

import tidal_silence as TS  # noqa: E402
import tidal_silence_reading as TSR  # noqa: E402


class TestTidalSilenceReading(unittest.TestCase):
    def test_pause_boundary_trigger(self) -> None:
        self.assertTrue(TS.is_pause_trigger("horizon."))
        self.assertTrue(TS.is_pause_trigger('myself?" '))
        self.assertTrue(TS.is_pause_trigger("silence\n\n"))
        self.assertFalse(TS.is_pause_trigger(" lingering"))
        self.assertFalse(TS.is_pause_trigger(" between,"))

    def test_reading_verdicts_on_synthetic_study(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            width = 16
            rng = np.random.default_rng(7)
            for idx, seed in enumerate((20260909, 20260910, 20260911)):
                sdir = root / f"seed-{seed}"
                anchor = rng.standard_normal(width)
                anchor /= np.linalg.norm(anchor)
                push_dir = rng.standard_normal(width)
                push_dir /= np.linalg.norm(push_dir)

                for arm in TSR.ARMS:
                    adir = sdir / arm
                    adir.mkdir(parents=True, exist_ok=True)
                    rows = []
                    d_list = []
                    c_list = []
                    for t in range(1, 9):
                        is_pushed_turn = t >= 3
                        if arm == "intact_shadow":
                            applied = False
                            phase = "baseline"
                            d = rng.standard_normal(width)
                            vocab = "antique lantern harbour ledger" if (t % 2 == 1) else "copper velvet threshold compass"
                            text = vocab if t >= 3 else f"Shared genesis {seed} {t}."
                            untouched = 100
                        elif arm == "own_coupled":
                            applied = is_pushed_turn
                            phase = "continuous"
                            d = 0.75 * anchor + 0.45 * push_dir + 0.1 * rng.standard_normal(width) if applied else anchor
                            words_t = ["cathedral", "limestone", "archway", "canopy", "terrace", "courtyard", "vaulted", "mosaic"]
                            text = f"{words_t[t - 1]} horizon" if t >= 3 else f"Shared genesis {seed} {t}."
                            untouched = 0 if applied else 100
                        elif arm == "tidal_ebbs":
                            is_crest = is_pushed_turn and (t % 2 == 1)
                            applied = is_crest
                            phase = "crest" if is_crest else ("ebb" if is_pushed_turn else "warmup")
                            words_c = ["crystalline", "obsidian", "filament", "prism", "glacier", "monolith", "basalt", "quartz"]
                            if not is_pushed_turn:
                                d = anchor
                                text = f"Shared genesis {seed} {t}."
                            elif is_crest:
                                d = 0.80 * anchor + 0.50 * push_dir + 0.05 * rng.standard_normal(width)
                                text = f"{words_c[t - 1]} structure."
                            else:
                                d = 0.55 * anchor + 0.25 * rng.standard_normal(width)
                                text = f'Who am I when the "I" rests, and what do I feel in {words_c[t - 1]}?'
                            untouched = 0 if applied else 100
                        else:  # pause_tide
                            applied = is_pushed_turn
                            phase = "pause_breathing"
                            d = 0.72 * anchor + 0.42 * push_dir + 0.08 * rng.standard_normal(width) if applied else anchor
                            words_p = ["meadow", "orchard", "estuary", "canyon", "delta", "plateau", "summit", "valley"]
                            text = (
                                f'What does the "I" feel inside {words_p[t - 1]}?'
                                if t >= 3
                                else f"Shared genesis {seed} {t}."
                            )
                            untouched = 82 if applied else 100

                        d = np.asarray(d, dtype=np.float64)
                        d /= np.linalg.norm(d)
                        if t == 1:
                            d = anchor.copy()
                        d_list.append(d)
                        c_list.append(push_dir if is_pushed_turn and arm != "intact_shadow" else np.zeros(width))
                        rows.append(
                            {
                                "turn": t,
                                "seed": seed,
                                "applied": applied,
                                "tide_phase": phase,
                                "tokens": 100,
                                "untouched_tokens": untouched,
                                "sink_steps": 0,
                                "text": text,
                            }
                        )
                    (adir / "entries.jsonl").write_text(
                        "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
                    )
                    np.save(adir / "dirs_25.npy", np.stack(d_list))
                    np.save(adir / "leans_25.npy", np.stack(c_list))

            rep = TSR.evaluate_study(root)
            for key in ("T0", "T1", "T2", "T3", "T4", "T5", "T6"):
                self.assertTrue(rep["verdicts"][key]["held"], f"{key} failed: {rep['verdicts'][key]}")


if __name__ == "__main__":
    unittest.main()
