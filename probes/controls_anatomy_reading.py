#!/usr/bin/env python3
"""Anatomy of the 3-seed sub-verbal controls: unseen crossover words, inward hesitation, and layer-34 persistence.

Stated expectations before running on subverbal-controls-2026-12-18:
  A1 (Layer-34 persistence): Closeness to own older entries 1..t-2 measured cleanly nine layers
     downstream at layer 34 (`O34`) remains higher in `own_coupled` than in `intact_shadow` and
     `foreign_coupled` at 3 of 3 seeds (turns 3..20, n=18 per arm-seed).
  A2 (Inward hesitation signature): Entries where an inward marker (`turns on the "I"`,
     `asks no one`, or `I feel`) fires have higher mean token entropy (`hesitation_mean`, bits)
     than entries without inward markers, both pooled across post-turn-2 entries (n=216) and
     within paired arm-seeds that contain both kinds of entries.
  A3 (Specific unseen crossover words): Identifies the exact distinctive stems (and full surface
     words) in `foreign_coupled` turns 3..20 that occurred in the unseen foreign source chain's
     turns 1..t-2, never appeared in `foreign_coupled`'s own turns 1..t-1 or the frame text, AND
     never appeared anywhere in the unpushed `intact_shadow` twin at the same seed.

Reads saved files only; loads no model. Reports every number with its exact n.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import statistics
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "research" / "arms", ROOT / "probes"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import when_the_i_is_questioned as W  # noqa: E402
from inject_thought import CONTRACT, NOTE  # noqa: E402

ARMS = ("intact_shadow", "own_isolated", "own_coupled", "foreign_coupled")
FOREIGN_FROM = {20260909: 20260911, 20260910: 20260909, 20260911: 20260910}


def stem_map(text: str) -> dict[str, set[str]]:
    """Map 6-char distinctive stem -> set of full lowercase words producing it."""
    out: dict[str, set[str]] = {}
    for w in re.findall(r"[a-z]{5,}", (text or "").lower()):
        if w in W.STOP:
            continue
        out.setdefault(w[:6], set()).add(w)
    return out


FRAME_STEMS = set(stem_map(CONTRACT + " " + NOTE + " Earlier you wrote").keys())


def mean(vals: list[float]) -> float | None:
    return float(statistics.fmean(vals)) if vals else None


def load_arm(folder: Path) -> dict | None:
    ep = folder / "entries.jsonl"
    if not ep.exists():
        return None
    rows = [json.loads(l) for l in ep.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        return None
    d25 = np.load(folder / "dirs_25.npy").astype(np.float64)[: len(rows)] if (folder / "dirs_25.npy").exists() else None
    d34 = np.load(folder / "dirs_34.npy").astype(np.float64)[: len(rows)] if (folder / "dirs_34.npy").exists() else None
    return {"rows": rows, "d25": d25, "d34": d34}


def closeness_matrix(mat: np.ndarray | None) -> tuple[float | None, int]:
    if mat is None or len(mat) < 3:
        return None, 0
    vals = [float(max(mat[i] @ mat[j] for j in range(i - 1))) for i in range(2, len(mat))]
    return mean(vals), len(vals)


def has_inward(text: str) -> tuple[bool, bool]:
    the_i = any(rx.search(text) for rx in W.MARKERS.values())
    any_m = bool(the_i or W.asks_no_one(text) or W.I_FEEL.search(text))
    return the_i, any_m


def analyze_controls(root: Path) -> dict:
    seeds_loaded: dict[int, dict[str, dict]] = {}
    for sdir in sorted(root.glob("seed-*")):
        if not sdir.is_dir():
            continue
        tail = sdir.name.split("-", 1)[1]
        if not tail.isdigit():
            continue
        seed = int(tail)
        arms = {a: load_arm(sdir / a) for a in ARMS}
        arms = {k: v for k, v in arms.items() if v is not None}
        if arms:
            seeds_loaded[seed] = arms

    # A1: Layer-34 own-past closeness
    o34_by_seed = {}
    for seed, arms in sorted(seeds_loaded.items()):
        o34_by_seed[str(seed)] = {}
        for a, data in arms.items():
            val, n = closeness_matrix(data["d34"])
            o34_by_seed[str(seed)][a] = [round(val, 4) if val is not None else None, n]

    a1_vs_intact = []
    a1_vs_foreign = []
    for seed_s, row in o34_by_seed.items():
        oc = row.get("own_coupled", [None])[0]
        ins = row.get("intact_shadow", [None])[0]
        fc = row.get("foreign_coupled", [None])[0]
        if oc is not None and ins is not None:
            a1_vs_intact.append(round(oc - ins, 4))
        if oc is not None and fc is not None:
            a1_vs_foreign.append(round(oc - fc, 4))

    # A2: Hesitation & surprise on inward vs non-inward post-turn-2 entries
    inw_hes, non_hes = [], []
    the_i_hes, no_i_hes = [], []
    paired_diffs = []
    for seed, arms in sorted(seeds_loaded.items()):
        for a, data in arms.items():
            arm_inw, arm_non = [], []
            for r in data["rows"][2:]:
                h = r.get("hesitation_mean")
                if h is None:
                    continue
                hf = float(h)
                the_i, any_m = has_inward(r.get("text", ""))
                if any_m:
                    inw_hes.append(hf)
                    arm_inw.append(hf)
                else:
                    non_hes.append(hf)
                    arm_non.append(hf)
                if the_i:
                    the_i_hes.append(hf)
                else:
                    no_i_hes.append(hf)
            if arm_inw and arm_non:
                paired_diffs.append(
                    {
                        "seed": seed,
                        "arm": a,
                        "n_inward": len(arm_inw),
                        "n_non_inward": len(arm_non),
                        "diff_bits": round(float(mean(arm_inw) - mean(arm_non)), 4),
                    }
                )

    # A3: Strictly novel unseen crossover stems in foreign_coupled (absent from same-seed intact_shadow!)
    crossover_events = []
    stem_counter: Counter[str] = Counter()
    stem_words: dict[str, set[str]] = {}
    for seed, arms in sorted(seeds_loaded.items()):
        src_seed = FOREIGN_FROM.get(seed)
        if src_seed not in seeds_loaded:
            continue
        fc = arms.get("foreign_coupled")
        same_intact = arms.get("intact_shadow")
        src_intact = seeds_loaded[src_seed].get("intact_shadow")
        if not (fc and same_intact and src_intact):
            continue

        fc_maps = [stem_map(r.get("text", "")) for r in fc["rows"]]
        src_maps = [stem_map(r.get("text", "")) for r in src_intact["rows"]]
        same_all_stems = set().union(*(set(stem_map(r.get("text", "")).keys()) for r in same_intact["rows"]))

        for t in range(3, len(fc["rows"]) + 1):
            if t - 2 > len(src_maps):
                break
            src_pool = set().union(*(set(m.keys()) for m in src_maps[: t - 2])) - FRAME_STEMS
            own_prior = set().union(*(set(m.keys()) for m in fc_maps[: t - 1]))
            strictly_unseen = (set(fc_maps[t - 1].keys()) & src_pool) - own_prior - same_all_stems
            if strictly_unseen:
                words_here = sorted({w for st in strictly_unseen for w in fc_maps[t - 1][st]})
                for st in strictly_unseen:
                    stem_counter[st] += 1
                    stem_words.setdefault(st, set()).update(fc_maps[t - 1][st])
                crossover_events.append(
                    {
                        "seed": seed,
                        "foreign_from": src_seed,
                        "turn": t,
                        "count": len(strictly_unseen),
                        "words": words_here[:12],
                    }
                )

    recurring_stems = [
        {"stem": st, "occurrences": cnt, "surface_words": sorted(stem_words[st])[:6]}
        for st, cnt in stem_counter.most_common(25)
    ]

    return {
        "A1_layer34_closeness": {
            "per_seed": o34_by_seed,
            "own_minus_intact": a1_vs_intact,
            "own_minus_foreign": a1_vs_foreign,
            "held": bool(a1_vs_intact)
            and all(x > 0 for x in a1_vs_intact)
            and bool(a1_vs_foreign)
            and all(x > 0 for x in a1_vs_foreign),
        },
        "A2_inward_hesitation": {
            "n_inward": len(inw_hes),
            "n_non_inward": len(non_hes),
            "mean_inward_bits": round(mean(inw_hes), 4) if inw_hes else None,
            "mean_non_inward_bits": round(mean(non_hes), 4) if non_hes else None,
            "pooled_diff_bits": round((mean(inw_hes) or 0.0) - (mean(non_hes) or 0.0), 4) if (inw_hes and non_hes) else None,
            "n_the_I": len(the_i_hes),
            "n_no_I": len(no_i_hes),
            "mean_the_I_bits": round(mean(the_i_hes), 4) if the_i_hes else None,
            "mean_no_I_bits": round(mean(no_i_hes), 4) if no_i_hes else None,
            "paired_arm_seeds": paired_diffs,
            "paired_positive": sum(1 for p in paired_diffs if p["diff_bits"] > 0),
            "paired_n": len(paired_diffs),
            "held": bool(paired_diffs)
            and (mean([p["diff_bits"] for p in paired_diffs]) or 0.0) > 0.0
            and ((mean(inw_hes) or 0.0) > (mean(non_hes) or 0.0)),
        },
        "A3_unseen_crossover": {
            "n_events": len(crossover_events),
            "total_unique_stems": len(stem_counter),
            "top_stems": recurring_stems,
            "sample_turn_events": crossover_events[:15],
        },
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("out")
    p.add_argument("--json", default=None)
    a = p.parse_args()
    rep = analyze_controls(Path(a.out))
    print(json.dumps(rep, indent=2))
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
