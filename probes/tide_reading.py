#!/usr/bin/env python3
"""Pre-registered reading script for the 240-turn tide run (analyses/2026-12-18-tide-run.md).

Written BEFORE the 240-turn tide run is read. Loads no model; reads only saved files
(`seed-<n>/{own_coupled,intact_shadow}/{entries.jsonl,dirs_25.npy}`).

Measures (turns 3..N, every number printed with its exact n):
  1. Lag-0, lag-1, and lag-2 Pearson correlations between the arm's strength series
     (applied in `own_coupled`, recorded-only placebo in `intact_shadow`) and:
       - entry length (`tokens`)
       - mean hesitation (`hesitation_mean`)
       - mean surprise (`surprise_mean`)
       - closeness to own older entries (`max_{j <= t-2} d_25(t) . d_25(j)`)
       - whether the entry turns on the "I" (`turns_on_i`, 0/1)
       - whether the entry asks no one (`asks_no_one`, 0/1)
  2. Squared magnitude coherence between each writing series and the strength series
     evaluated at the strength series' dominant spectral period (Welch overlapping
     Hann segments, zero external dependencies beyond NumPy).
  3. Descriptive rates per 100 turns and crest-vs-trough timing for `turns_on_i` and
     `asks_no_one` (R3), plus explicit checks against R1 and R2.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT, ROOT / "probes"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import when_the_i_is_questioned as W  # noqa: E402

ARMS = ("own_coupled", "intact_shadow")
SERIES_NAMES = (
    "tokens",
    "hesitation_mean",
    "surprise_mean",
    "closeness",
    "turns_on_i",
    "asks_no_one",
)


def _written(row: dict) -> str:
    return str(row.get("written") or row.get("text") or "")


def _turns_on_i(text: str) -> float:
    return 1.0 if any(rx.search(text) for rx in W.MARKERS.values()) else 0.0


def _asks_no_one(text: str) -> float:
    return 1.0 if W.asks_no_one(text) else 0.0


def load_arm_series(folder: Path, start_turn: int = 3) -> dict[str, object]:
    entries_path = folder / "entries.jsonl"
    if not entries_path.exists():
        raise FileNotFoundError(f"Missing entries.jsonl in {folder}")
    rows = [
        json.loads(line)
        for line in entries_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    dirs_path = folder / "dirs_25.npy"
    dirs = np.load(dirs_path).astype(np.float64)[: len(rows)] if dirs_path.exists() else None

    strengths: list[float] = []
    tokens: list[float] = []
    hesitation: list[float] = []
    surprise: list[float] = []
    closeness: list[float] = []
    turns_on_i: list[float] = []
    asks_no_one: list[float] = []
    turns_used: list[int] = []

    for idx, row in enumerate(rows):
        turn = int(row.get("turn", idx + 1))
        if turn < start_turn:
            continue
        sub = row.get("subverbal") or {}
        st = float(sub.get("effective_strength", row.get("effective_strength", 0.0)))
        txt = _written(row)
        tok = float(row.get("tokens", len(txt.split())))
        hes = row.get("hesitation_mean", row.get("hesitation"))
        sur = row.get("surprise_mean", row.get("surprise"))
        close = None
        if dirs is not None and idx >= 2 and idx < len(dirs):
            close = float(max(dirs[idx] @ dirs[j] for j in range(idx - 1)))
        elif row.get("max_deep_past_cos_25") is not None:
            close = float(row["max_deep_past_cos_25"])

        turns_used.append(turn)
        strengths.append(st)
        tokens.append(tok)
        hesitation.append(float(hes) if hes is not None else float("nan"))
        surprise.append(float(sur) if sur is not None else float("nan"))
        closeness.append(float(close) if close is not None else float("nan"))
        turns_on_i.append(_turns_on_i(txt))
        asks_no_one.append(_asks_no_one(txt))

    return {
        "n_total_rows": len(rows),
        "turns": turns_used,
        "strength": np.asarray(strengths, dtype=np.float64),
        "series": {
            "tokens": np.asarray(tokens, dtype=np.float64),
            "hesitation_mean": np.asarray(hesitation, dtype=np.float64),
            "surprise_mean": np.asarray(surprise, dtype=np.float64),
            "closeness": np.asarray(closeness, dtype=np.float64),
            "turns_on_i": np.asarray(turns_on_i, dtype=np.float64),
            "asks_no_one": np.asarray(asks_no_one, dtype=np.float64),
        },
    }


def lagged_corr(x: np.ndarray, y: np.ndarray, lag: int) -> dict[str, object]:
    """Pearson correlation r(x[t], y[t + lag]) over finite pairs, returning r and n."""
    if lag < 0:
        raise ValueError("lag must be >= 0")
    if lag >= len(x) or lag >= len(y):
        return {"r": None, "n": 0}
    xs = x[: len(x) - lag] if lag > 0 else x
    ys = y[lag:] if lag > 0 else y
    mask = np.isfinite(xs) & np.isfinite(ys)
    xs, ys = xs[mask], ys[mask]
    n = int(len(xs))
    if n < 3:
        return {"r": None, "n": n}
    sx = float(np.std(xs))
    sy = float(np.std(ys))
    if sx < 1e-12 or sy < 1e-12:
        return {"r": None, "n": n}
    r = float(np.corrcoef(xs, ys)[0, 1])
    return {"r": round(r, 4), "n": n}


def dominant_period_and_coherence(
    strength: np.ndarray, target: np.ndarray
) -> dict[str, object]:
    """Welch-segmented magnitude-squared coherence at the strength series' dominant period."""
    mask = np.isfinite(strength) & np.isfinite(target)
    x = strength[mask]
    y = target[mask]
    n = int(len(x))
    if n < 16:
        return {"dominant_period_turns": None, "coherence": None, "n": n, "segments": 0}

    x0 = x - float(np.mean(x))
    y0 = y - float(np.mean(y))
    if float(np.std(x0)) < 1e-12 or float(np.std(y0)) < 1e-12:
        return {"dominant_period_turns": None, "coherence": None, "n": n, "segments": 0}

    # Global dominant frequency of the strength tide (excluding DC bin 0)
    full_win = np.hanning(n)
    spec_x = np.abs(np.fft.rfft(x0 * full_win)) ** 2
    freqs_full = np.fft.rfftfreq(n, d=1.0)
    if len(spec_x) <= 2:
        return {"dominant_period_turns": None, "coherence": None, "n": n, "segments": 0}
    dom_idx = 1 + int(np.argmax(spec_x[1:]))
    dom_freq = float(freqs_full[dom_idx])
    dom_period = float(1.0 / dom_freq) if dom_freq > 1e-12 else None

    # Welch overlapping Hann segments (50% overlap, >= 3 segments when possible)
    seg_len = min(64, max(16, (n // 3) * 2))
    if seg_len > n:
        seg_len = n
    step = max(1, seg_len // 2)
    win = np.hanning(seg_len)
    win_norm = float(np.sum(win * win))
    pxx = None
    pyy = None
    pxy = None
    segments = 0
    for start in range(0, n - seg_len + 1, step):
        sx = (x0[start : start + seg_len] - float(np.mean(x0[start : start + seg_len]))) * win
        sy = (y0[start : start + seg_len] - float(np.mean(y0[start : start + seg_len]))) * win
        fx = np.fft.rfft(sx)
        fy = np.fft.rfft(sy)
        s_xx = (fx * np.conj(fx)).real / win_norm
        s_yy = (fy * np.conj(fy)).real / win_norm
        s_xy = (fx * np.conj(fy)) / win_norm
        pxx = s_xx if pxx is None else pxx + s_xx
        pyy = s_yy if pyy is None else pyy + s_yy
        pxy = s_xy if pxy is None else pxy + s_xy
        segments += 1

    assert pxx is not None and pyy is not None and pxy is not None
    seg_freqs = np.fft.rfftfreq(seg_len, d=1.0)
    bin_idx = 1 + int(np.argmin(np.abs(seg_freqs[1:] - dom_freq)))
    denom = float(pxx[bin_idx] * pyy[bin_idx])
    coh = float((abs(pxy[bin_idx]) ** 2) / denom) if denom > 1e-24 else None
    return {
        "dominant_period_turns": None if dom_period is None else round(dom_period, 2),
        "coherence": None if coh is None else round(min(max(coh, 0.0), 1.0), 4),
        "n": n,
        "segments": segments,
    }


def crest_timing(strength: np.ndarray, binary: np.ndarray) -> dict[str, object]:
    mask = np.isfinite(strength) & np.isfinite(binary)
    s, b = strength[mask], binary[mask]
    n = int(len(s))
    if n == 0:
        return {"count": 0, "n": 0, "rate_per_100": None, "crest_hits": 0, "trough_hits": 0, "median_strength": None}
    med = float(np.median(s))
    crest = s >= med
    hits = b > 0.5
    return {
        "count": int(np.sum(hits)),
        "n": n,
        "rate_per_100": round(100.0 * float(np.sum(hits)) / n, 2),
        "crest_hits": int(np.sum(hits & crest)),
        "crest_n": int(np.sum(crest)),
        "trough_hits": int(np.sum(hits & (~crest))),
        "trough_n": int(np.sum(~crest)),
        "median_strength": round(med, 5),
    }


def analyze_arm(folder: Path, start_turn: int = 3) -> dict[str, object]:
    loaded = load_arm_series(folder, start_turn=start_turn)
    strength = loaded["strength"]
    series = loaded["series"]
    metrics: dict[str, object] = {}
    for name in SERIES_NAMES:
        y = series[name]
        metrics[name] = {
            "lags": {str(lag): lagged_corr(strength, y, lag) for lag in (0, 1, 2)},
            "spectral": dominant_period_and_coherence(strength, y),
        }
    return {
        "n_total_rows": loaded["n_total_rows"],
        "n_active_turns": len(loaded["turns"]),
        "metrics": metrics,
        "r3_descriptive": {
            "turns_on_i": crest_timing(strength, series["turns_on_i"]),
            "asks_no_one": crest_timing(strength, series["asks_no_one"]),
        },
    }


def locate_seed_folder(run_dir: Path, seed: int | None) -> Path:
    if seed is not None:
        cand = run_dir / f"seed-{seed}"
        if cand.exists():
            return cand
    if (run_dir / "own_coupled").exists():
        return run_dir
    seed_dirs = sorted(p for p in run_dir.glob("seed-*") if p.is_dir())
    if seed_dirs:
        return seed_dirs[0]
    raise FileNotFoundError(f"Could not find own_coupled / seed-* under {run_dir}")


def analyze_run(run_dir: Path, seed: int | None = None, start_turn: int = 3) -> dict[str, object]:
    root = locate_seed_folder(run_dir, seed)
    arms_out = {arm: analyze_arm(root / arm, start_turn=start_turn) for arm in ARMS}
    own = arms_out["own_coupled"]["metrics"]
    shd = arms_out["intact_shadow"]["metrics"]

    r1_own = own["closeness"]["lags"]["0"]["r"]
    r1_shd = shd["closeness"]["lags"]["0"]["r"]
    r1_diff = None if (r1_own is None or r1_shd is None) else round(r1_own - r1_shd, 4)

    r2_checks: dict[str, object] = {}
    for name in ("tokens", "hesitation_mean", "surprise_mean"):
        max_abs_diff = None
        for lag in ("0", "1", "2"):
            ro = own[name]["lags"][lag]["r"]
            rs = shd[name]["lags"][lag]["r"]
            if ro is not None and rs is not None:
                d = round(abs(ro) - abs(rs), 4)
                if max_abs_diff is None or d > max_abs_diff:
                    max_abs_diff = d
        co = own[name]["spectral"]["coherence"]
        cs = shd[name]["spectral"]["coherence"]
        coh_diff = None if (co is None or cs is None) else round(co - cs, 4)
        r2_checks[name] = {
            "max_abs_r_excess_over_placebo": max_abs_diff,
            "coherence_excess_over_placebo": coh_diff,
            "within_r2_null_band": (max_abs_diff is not None and max_abs_diff < 0.10),
        }

    return {
        "format": "tide-reading-v1",
        "source_dir": str(root),
        "start_turn": start_turn,
        "arms": arms_out,
        "predictions": {
            "R1_closeness_lag0_excess": r1_diff,
            "R1_met_ge_0_15": (r1_diff is not None and r1_diff >= 0.15),
            "R2_rhythm_checks": r2_checks,
        },
    }


def format_markdown(report: dict[str, object]) -> str:
    lines = [
        f"# 240-Turn Tide Run Reading (`{report['format']}`)",
        "",
        f"Source: `{report['source_dir']}` (turns >= {report['start_turn']})",
        "",
        "| Metric | Arm | n | lag 0 r | lag 1 r | lag 2 r | dom. period | coherence (segs) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name in SERIES_NAMES:
        for arm in ARMS:
            m = report["arms"][arm]["metrics"][name]
            l0 = m["lags"]["0"]
            l1 = m["lags"]["1"]
            l2 = m["lags"]["2"]
            sp = m["spectral"]
            lines.append(
                f"| `{name}` | `{arm}` | {l0['n']} | {l0['r']} | {l1['r']} | {l2['r']} | "
                f"{sp['dominant_period_turns']} | {sp['coherence']} ({sp['segments']}) |"
            )
    preds = report["predictions"]
    lines.extend([
        "",
        "## Pre-Registered Prediction Checks",
        f"- **R1 (`r(strength, closeness)` lag 0 excess >= 0.15):** excess = `{preds['R1_closeness_lag0_excess']}` -> met = `{preds['R1_met_ge_0_15']}`",
        f"- **R2 (length / hesitation / surprise |r| excess < 0.10):** `{json.dumps(preds['R2_rhythm_checks'])}`",
        "",
        "## R3 Descriptive Marker Timing",
    ])
    for arm in ARMS:
        r3 = report["arms"][arm]["r3_descriptive"]
        lines.append(f"- **`{arm}`**: turns_on_i = `{r3['turns_on_i']}`; asks_no_one = `{r3['asks_no_one']}`")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run_dir", type=Path, help="Path to tide run directory (e.g. research/outputs/subverbal-tide-2026-12-18)")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--start-turn", type=int, default=3)
    ap.add_argument("--json", dest="json_out", type=Path, default=None)
    args = ap.parse_args(argv)
    report = analyze_run(args.run_dir, seed=args.seed, start_turn=args.start_turn)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(format_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
