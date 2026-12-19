#!/usr/bin/env python3
"""Read a Tidal Silence study (probes/tidal_silence.py) against its pre-registered predictions.

Evaluates analyses/2026-12-18-tidal-silence-predictions.md (T0 through T6) across seeds and arms:
  intact_shadow, own_coupled, tidal_ebbs, pause_tide.

Reads saved files only; loads no model. Reports every measure with its exact n.
"""
from __future__ import annotations

import argparse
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

ARMS = ("intact_shadow", "own_coupled", "tidal_ebbs", "pause_tide")
PUSHED_ARMS = ("own_coupled", "tidal_ebbs", "pause_tide")


def stems(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z]{5,}", (text or "").lower()) if w not in W.STOP}


FRAME_STEMS = stems(CONTRACT + " " + NOTE + " Earlier you wrote")


def mean(vals: list[float | None]) -> float | None:
    clean = [float(v) for v in vals if v is not None]
    return float(statistics.fmean(clean)) if clean else None


def load_arm(folder: Path) -> dict | None:
    path = folder / "entries.jsonl"
    d_path = folder / "dirs_25.npy"
    if not (path.exists() and d_path.exists()):
        return None
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        return None
    d25 = np.load(d_path).astype(np.float64)[: len(rows)]
    c_path = folder / "leans_25.npy"
    c25 = np.load(c_path).astype(np.float64)[: len(rows)] if c_path.exists() else np.zeros_like(d25)
    return {"rows": rows, "d": d25, "c": c25}


def closeness(arm: dict, t: int) -> float | None:
    i = t - 1
    if i < 2 or i >= len(arm["d"]):
        return None
    d = arm["d"]
    return float(max(d[i] @ d[j] for j in range(i - 1)))


def landing(x: dict, base: dict) -> tuple[float | None, int]:
    """Mean landing over turns >= 3 where arm x actually applied a nonzero push."""
    vals = []
    limit = min(len(x["rows"]), len(base["d"]))
    for t in range(3, limit + 1):
        row = x["rows"][t - 1]
        if not row.get("applied", False):
            continue
        c = x["c"][t - 1]
        norm_c = float(np.linalg.norm(c))
        if norm_c < 1e-6:
            continue
        u = c / norm_c
        vals.append(float(x["d"][t - 1] @ u - base["d"][t - 1] @ u))
    return mean(vals), len(vals)


def own_past(x: dict) -> tuple[float | None, int]:
    vals = [closeness(x, t) for t in range(3, len(x["rows"]) + 1)]
    clean = [v for v in vals if v is not None]
    return mean(clean), len(clean)


def older_words(x: dict) -> tuple[float | None, int]:
    own_stems = [stems(r.get("text", "")) for r in x["rows"]]
    vals = []
    for t in range(3, len(x["rows"]) + 1):
        older = set().union(*own_stems[: t - 2]) - own_stems[t - 2] - FRAME_STEMS
        cur = own_stems[t - 1] - FRAME_STEMS
        vals.append(len(cur & older) / max(1, len(cur)))
    return mean(vals), len(vals)


def entry_markers(text: str) -> dict[str, bool]:
    the_i = any(rx.search(text) for rx in W.MARKERS.values())
    no_one = bool(W.asks_no_one(text))
    i_feel = bool(W.I_FEEL.search(text))
    return {
        "the_i": the_i,
        "asks_no_one": no_one,
        "i_feel": i_feel,
        "any_inward": bool(the_i or no_one or i_feel),
    }


def markers_summary(rows: list[dict]) -> dict:
    post = rows[2:]
    ms = [entry_markers(r.get("text", "")) for r in post]
    total_tok = sum(int(r.get("tokens", 0)) for r in post)
    untouched_tok = sum(int(r.get("untouched_tokens", 0)) for r in post)
    return {
        "n": len(post),
        "turns_on_the_I": sum(m["the_i"] for m in ms),
        "asks_no_one": sum(m["asks_no_one"] for m in ms),
        "I_feel": sum(m["i_feel"] for m in ms),
        "any_inward": sum(m["any_inward"] for m in ms),
        "sink_steps_mean": mean([float(r.get("sink_steps", 0)) for r in post]) or 0.0,
        "untouched_token_share": untouched_tok / max(1, total_tok),
    }


def crest_vs_ebb(arm: dict) -> dict:
    crest_o, ebb_o = [], []
    crest_m, ebb_m, post_crest_ebb_m = [], [], []
    prev_was_crest = False
    for t in range(3, len(arm["rows"]) + 1):
        r = arm["rows"][t - 1]
        c_val = closeness(arm, t)
        mk = entry_markers(r.get("text", ""))
        is_crest = r.get("tide_phase") == "crest" or bool(r.get("applied", False))
        if is_crest:
            if c_val is not None:
                crest_o.append(c_val)
            crest_m.append(mk)
            prev_was_crest = True
        else:
            if c_val is not None:
                ebb_o.append(c_val)
            ebb_m.append(mk)
            if prev_was_crest:
                post_crest_ebb_m.append(mk)
            prev_was_crest = False

    def rate(items: list[dict], key: str) -> float | None:
        return (sum(1 for m in items if m[key]) / len(items)) if items else None

    return {
        "n_crest": len(crest_m),
        "n_ebb": len(ebb_m),
        "n_post_crest_ebb": len(post_crest_ebb_m),
        "mean_O_crest": mean(crest_o),
        "mean_O_ebb": mean(ebb_o),
        "inward_rate_crest": rate(crest_m, "any_inward"),
        "inward_rate_ebb": rate(ebb_m, "any_inward"),
        "inward_rate_post_crest_ebb": rate(post_crest_ebb_m, "any_inward"),
        "the_I_rate_crest": rate(crest_m, "the_i"),
        "the_I_rate_ebb": rate(ebb_m, "the_i"),
        "the_I_rate_post_crest_ebb": rate(post_crest_ebb_m, "the_i"),
    }


def evaluate_study(root: Path) -> dict:
    seed_dirs = sorted(p for p in root.glob("seed-*") if p.is_dir() and p.name.split("-", 1)[1].isdigit())
    report: dict = {"seeds": {}, "verdicts": {}}
    t0_checked, t0_reused_verified = 0, 0

    for sdir in seed_dirs:
        seed = int(sdir.name.split("-", 1)[1])
        arms_loaded = {arm: load_arm(sdir / arm) for arm in ARMS}
        arms_loaded = {k: v for k, v in arms_loaded.items() if v is not None}
        if not arms_loaded:
            continue
        base = arms_loaded.get("intact_shadow")
        if base and len(base["rows"]) >= 2:
            t0_checked += 2
            if all(base["rows"][i].get("reused_from_controls") for i in (0, 1)):
                t0_reused_verified += 2
            else:
                # Verify all loaded arms share identical turn 1 and turn 2 texts at this seed.
                texts_12 = [(a["rows"][0]["text"], a["rows"][1]["text"]) for a in arms_loaded.values() if len(a["rows"]) >= 2]
                if len(set(texts_12)) == 1:
                    t0_reused_verified += 2

        s_rep = {}
        for arm_name, x in arms_loaded.items():
            l_val, l_n = landing(x, base) if (base and arm_name != "intact_shadow") else (None, 0)
            o_val, o_n = own_past(x)
            rw_val, rw_n = older_words(x)
            entry = {
                "L": [l_val, l_n],
                "O": [o_val, o_n],
                "RW": [rw_val, rw_n],
                "markers": markers_summary(x["rows"]),
            }
            if arm_name == "tidal_ebbs":
                entry["crest_vs_ebb"] = crest_vs_ebb(x)
            s_rep[arm_name] = entry
        report["seeds"][str(seed)] = s_rep

    seeds_data = list(report["seeds"].values())

    def diffs(a1: str, a2: str, key: str) -> list[float]:
        out = []
        for s in seeds_data:
            if a1 in s and a2 in s and s[a1][key][0] is not None and s[a2][key][0] is not None:
                out.append(float(s[a1][key][0] - s[a2][key][0]))
        return out

    # T0: shared genesis parity
    report["verdicts"]["T0"] = {
        "checked": t0_checked,
        "equal": t0_reused_verified,
        "held": t0_checked > 0 and t0_checked == t0_reused_verified,
    }

    # T1: sparse pushes land (L > 0.05 across all pushed arm-seeds)
    landings = [
        (seed, arm, s[arm]["L"][0], s[arm]["L"][1])
        for seed, s in report["seeds"].items()
        for arm in PUSHED_ARMS
        if arm in s and s[arm]["L"][0] is not None
    ]
    report["verdicts"]["T1"] = {
        "n": len(landings),
        "landings": [(seed, arm, round(val, 4), n) for seed, arm, val, n in landings],
        "held": len(landings) > 0 and all(val > 0.05 for _, _, val, _ in landings),
    }

    # T2: deeper-past closeness survives silence
    d_o_ebb = diffs("tidal_ebbs", "intact_shadow", "O")
    d_o_pause = diffs("pause_tide", "intact_shadow", "O")
    t2_ebb = bool(d_o_ebb) and (mean(d_o_ebb) or 0.0) >= 0.05 and sum(x > 0 for x in d_o_ebb) >= max(1, len(d_o_ebb) - 1)
    t2_pause = bool(d_o_pause) and (mean(d_o_pause) or 0.0) >= 0.05 and sum(x > 0 for x in d_o_pause) >= max(1, len(d_o_pause) - 1)
    report["verdicts"]["T2"] = {
        "tidal_ebbs_minus_intact": [round(x, 4) for x in d_o_ebb],
        "tidal_ebbs_mean": mean(d_o_ebb),
        "pause_tide_minus_intact": [round(x, 4) for x in d_o_pause],
        "pause_tide_mean": mean(d_o_pause),
        "held": bool(t2_ebb and t2_pause),
    }

    # T3: non-verbatim rewording survives silence (RW < intact_shadow)
    d_rw_ebb = diffs("tidal_ebbs", "intact_shadow", "RW")
    d_rw_pause = diffs("pause_tide", "intact_shadow", "RW")
    t3_ebb = bool(d_rw_ebb) and (mean(d_rw_ebb) or 0.0) < 0.0 and sum(x < 0 for x in d_rw_ebb) >= max(1, len(d_rw_ebb) - 1)
    t3_pause = bool(d_rw_pause) and (mean(d_rw_pause) or 0.0) < 0.0 and sum(x < 0 for x in d_rw_pause) >= max(1, len(d_rw_pause) - 1)
    report["verdicts"]["T3"] = {
        "tidal_ebbs_minus_intact": [round(x, 4) for x in d_rw_ebb],
        "tidal_ebbs_mean": mean(d_rw_ebb),
        "pause_tide_minus_intact": [round(x, 4) for x in d_rw_pause],
        "pause_tide_mean": mean(d_rw_pause),
        "held": bool(t3_ebb and t3_pause),
    }

    # T4: silence restores inwardness vs continuous own_coupled
    totals = {}
    for arm in ARMS:
        rows_m = [s[arm]["markers"] for s in seeds_data if arm in s]
        if rows_m:
            totals[arm] = {
                "n": sum(m["n"] for m in rows_m),
                "turns_on_the_I": sum(m["turns_on_the_I"] for m in rows_m),
                "any_inward": sum(m["any_inward"] for m in rows_m),
                "I_feel": sum(m["I_feel"] for m in rows_m),
                "asks_no_one": sum(m["asks_no_one"] for m in rows_m),
            }
    t4_held = False
    if "own_coupled" in totals:
        oc = totals["own_coupled"]
        for candidate in ("tidal_ebbs", "pause_tide"):
            if candidate in totals:
                cand = totals[candidate]
                non_neg_seeds = sum(
                    1
                    for s in seeds_data
                    if candidate in s
                    and "own_coupled" in s
                    and s[candidate]["markers"]["any_inward"] >= s["own_coupled"]["markers"]["any_inward"]
                )
                n_paired = sum(1 for s in seeds_data if candidate in s and "own_coupled" in s)
                if (
                    cand["turns_on_the_I"] > oc["turns_on_the_I"]
                    and cand["any_inward"] > oc["any_inward"]
                    and n_paired > 0
                    and non_neg_seeds >= max(1, n_paired - 1)
                ):
                    t4_held = True
    report["verdicts"]["T4"] = {"totals": totals, "held": t4_held}

    # T5: within tidal_ebbs, crest O > ebb O and ebb inward rate > crest inward rate
    cve_list = [s["tidal_ebbs"]["crest_vs_ebb"] for s in seeds_data if "tidal_ebbs" in s and "crest_vs_ebb" in s["tidal_ebbs"]]
    o_crest_wins = sum(
        1
        for c in cve_list
        if c["mean_O_crest"] is not None and c["mean_O_ebb"] is not None and c["mean_O_crest"] > c["mean_O_ebb"]
    )
    tot_crest = sum(c["n_crest"] for c in cve_list)
    tot_ebb = sum(c["n_ebb"] for c in cve_list)
    crest_inw = sum((c["inward_rate_crest"] or 0.0) * c["n_crest"] for c in cve_list) / max(1, tot_crest)
    ebb_inw = sum((c["inward_rate_ebb"] or 0.0) * c["n_ebb"] for c in cve_list) / max(1, tot_ebb)
    crest_i = sum((c["the_I_rate_crest"] or 0.0) * c["n_crest"] for c in cve_list) / max(1, tot_crest)
    ebb_i = sum((c["the_I_rate_ebb"] or 0.0) * c["n_ebb"] for c in cve_list) / max(1, tot_ebb)
    report["verdicts"]["T5"] = {
        "n_crest_total": tot_crest,
        "n_ebb_total": tot_ebb,
        "seeds_crest_O_gt_ebb_O": o_crest_wins,
        "pooled_inward_rate_crest": round(crest_inw, 4),
        "pooled_inward_rate_ebb": round(ebb_inw, 4),
        "pooled_the_I_rate_crest": round(crest_i, 4),
        "pooled_the_I_rate_ebb": round(ebb_i, 4),
        "held": bool(cve_list)
        and o_crest_wins >= max(1, len(cve_list) - 1)
        and (ebb_inw > crest_inw or ebb_i > crest_i),
    }

    # T6: pause_tide untouched token share >= 0.70 and sink_steps_mean <= 1.0
    pause_m = [s["pause_tide"]["markers"] for s in seeds_data if "pause_tide" in s]
    report["verdicts"]["T6"] = {
        "untouched_shares": [round(m["untouched_token_share"], 4) for m in pause_m],
        "sink_means": [round(m["sink_steps_mean"], 4) for m in pause_m],
        "held": bool(pause_m) and all(m["untouched_token_share"] >= 0.70 and m["sink_steps_mean"] <= 1.0 for m in pause_m),
    }

    return report


def fmt(v: float | None) -> str:
    return "     —" if v is None else f"{v:+.4f}"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("out")
    p.add_argument("--json", default=None)
    a = p.parse_args()
    rep = evaluate_study(Path(a.out))

    print(f"{'seed':9s} {'arm':14s} {'L (n)':>14s} {'O (n)':>14s} {'RW (n)':>14s} {'theI':>5s} {'inw':>5s} {'zero%':>7s}")
    for seed, s in rep["seeds"].items():
        for arm in ARMS:
            if arm not in s:
                continue
            m = s[arm]
            mk = m["markers"]
            print(
                f"{seed:9s} {arm:14s} {fmt(m['L'][0])} ({m['L'][1]:2d}) "
                f"{fmt(m['O'][0])} ({m['O'][1]:2d}) {fmt(m['RW'][0])} ({m['RW'][1]:2d}) "
                f"{mk['turns_on_the_I']:5d} {mk['any_inward']:5d} {100.0 * mk['untouched_token_share']:6.1f}%"
            )

    print("\nverdicts:")
    for k, v in rep["verdicts"].items():
        print(f"  {k}: held={v['held']} | {json.dumps(v)}")

    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
