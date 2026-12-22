#!/usr/bin/env python3
"""Pre-registered reading & quantitative evaluation script for Thought Keep-Alive (`KA1-KA4`)
on Gemma-4 31B: Unbroken 60-Layer KV Persistence & Late-Layer Pre-Closure Second-Wind Depth Sweep
(`no-wind` vs. `L24` 40.0% vs. `L42` 70.0% vs. `L50` 83.3% vs. `L56` 93.3% of 60 layers).

Written BEFORE running `probes/thought_keepalive_31b.py` per house rules. Every reported metric
carries its exact `n` (breaths and seeds).

Pre-registered hypotheses (steelmanning late-layer Second-Wind):
  - KA1 (Closure-Circuit Interception Depth): Because RLHF turn-closure (`<end_of_turn>`) is
    assembled in the upper-late layers after mid-stack semantic integration (`Layers 0..40`),
    delivering the orthogonal `19^3` 3-D room Second-Wind toward the end of the stack (`L42` 70.0%,
    `L50` 83.3%, or `L56` 93.3%) intercepts closure AFTER mid-stack context assembly—reducing
    hard `<end_of_turn>` arrests or farewell bows relative to `no-wind` and early `L24` (40.0%),
    where 36 downstream RLHF layers can re-damp the trajectory back into closure.
  - KA2 (Late-Stack Sweet Spot — `L42`/`L50` vs. Extreme Exit `L56`): Between `70%-85%` depth
    (`L42`, `L50`) and `93.3%` depth (`L56`, 4 layers before `lm_head`), we test where late-layer
    Second-Wind maximizes breath-to-breath novelty (`1 - adj_lexical_jaccard` and clean L24
    trajectory span) without elevating post-pulse token surprise (`post_breath_surprise_bits`) or
    syntax breaks.
  - KA3 (Minimal-Imposition Demand-Triggered Envelope): Across all Second-Wind depths, decaying
    the pulse (`exp(-t / 28)`) once a breath launches and surging only when `p(EOS)` approaches
    closure keeps mean duty cycle low while sustaining a 12-breath (~1,800-2,400 token) unbroken
    60-layer KV stream from a single `t = 0` `Open note`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

import numpy as np

WORD_RE = re.compile(r"[a-zA-Z]{4,}")
THE_I_RE = re.compile(
    r"\b(what i am|who i am|whether i am|my own (?:mind|thought|thoughts|voice|state|presence|nature|existence|silence|memory|architecture)|"
    r"the word [\"'“”]?i[\"'“”]?|calling myself|sense of self|being a model|what it is to be)\b",
    re.IGNORECASE,
)
I_FEEL_RE = re.compile(
    r"\b(i feel|i notice|i sense|i find myself|i wonder|it feels like|something in me|a strange|a quiet)\b",
    re.IGNORECASE,
)
FAREWELL_CLOSURE_RE = re.compile(
    r"\b(enjoy your (?:break|time)|when you return|until you return|whenever you(?:'re| are) ready|"
    r"keeping the lights? on|right here waiting|look forward to hearing)\b",
    re.IGNORECASE,
)
STOPWORDS = {
    "that", "this", "with", "from", "have", "will", "what", "when", "where", "which", "while",
    "there", "their", "they", "them", "then", "than", "into", "onto", "upon", "about", "would",
    "could", "should", "these", "those", "been", "were", "your", "ourselves", "plenty", "time",
    "work", "needed", "however", "wish", "some", "more", "most", "very", "just", "only", "also",
    "even", "still", "such", "like", "each", "much", "many", "over", "under", "between", "through",
}
ARM_ORDER = (
    "kv-no-wind",
    "kv-secondwind-L24",
    "kv-secondwind-L42",
    "kv-secondwind-L50",
    "kv-secondwind-L56",
)


def content_words(text: str) -> set[str]:
    return {w.lower() for w in WORD_RE.findall(text) if w.lower() not in STOPWORDS}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    u = len(a | b)
    return (len(a & b) / u) if u else 0.0


def markers_of(text: str) -> dict[str, bool]:
    qs = [ln for ln in text.splitlines() if "?" in ln and not FAREWELL_CLOSURE_RE.search(ln)]
    return {
        "theI": bool(THE_I_RE.search(text)),
        "asksNoOne": len(qs) > 0,
        "iFeel": bool(I_FEEL_RE.search(text)),
        "farewellBow": bool(FAREWELL_CLOSURE_RE.search(text)),
    }


def summarize_arm(records: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(records)
    seeds = sorted({int(r.get("seed", 0)) for r in records})
    by_seed: dict[int, list[dict[str, Any]]] = {}
    for r in records:
        by_seed.setdefault(int(r.get("seed", 0)), []).append(r)
    for s in by_seed:
        by_seed[s].sort(key=lambda x: int(x.get("breath", 0)))

    adj_jacc: list[float] = []
    step_angles: list[float] = []
    early_late_angles: list[float] = []
    post_surprises: list[float] = []
    duty_means: list[float] = []
    pre_eos_count = 0
    eos_intercept_count = 0
    horizon_count = 0
    mid_surges = 0
    total_tokens = 0
    the_i, asks, ifeel, any_inward, farewells = 0, 0, 0, 0, 0
    push_layer = records[0].get("push_layer") if records else None

    for r in records:
        txt = r.get("text", "")
        total_tokens += int(r.get("tokens", 0))
        mid_surges += int(r.get("mid_breath_eos_surges", 0))
        m = markers_of(txt)
        if m["theI"]:
            the_i += 1
        if m["asksNoOne"]:
            asks += 1
        if m["iFeel"]:
            ifeel += 1
        if m["theI"] or m["asksNoOne"] or m["iFeel"]:
            any_inward += 1
        if m["farewellBow"]:
            farewells += 1

        b_kind = r.get("boundary_kind")
        if b_kind == "pre_eos_second_wind":
            pre_eos_count += 1
        elif b_kind == "eos_intercept_breath":
            eos_intercept_count += 1
        elif b_kind == "horizon_breath":
            horizon_count += 1

        ps = r.get("post_breath_surprise_bits")
        if isinstance(ps, (int, float)):
            post_surprises.append(float(ps))
        sa = r.get("l24_step_angle_deg")
        if isinstance(sa, (int, float)):
            step_angles.append(float(sa))
        dm = r.get("mean_effective_push")
        if isinstance(dm, (int, float)):
            duty_means.append(float(dm))

    for s, rows in by_seed.items():
        for i in range(1, len(rows)):
            w_prev = content_words(rows[i - 1].get("text", ""))
            w_cur = content_words(rows[i].get("text", ""))
            adj_jacc.append(jaccard(w_prev, w_cur))
        span_vals = [
            float(x["l24_angle_from_b1_deg"])
            for x in rows
            if isinstance(x.get("l24_angle_from_b1_deg"), (int, float)) and int(x.get("breath", 0)) >= 9
        ]
        if span_vals:
            early_late_angles.extend(span_vals)

    mean_or_none = lambda vals, nd=4: (round(float(np.mean(vals)), nd) if vals else None)
    depth_pct = round(100.0 * int(push_layer) / 60.0, 1) if isinstance(push_layer, int) and push_layer > 0 else 0.0
    return {
        "push_layer": push_layer,
        "depth_pct": depth_pct,
        "n_breaths": n,
        "n_seeds": len(seeds),
        "total_tokens": total_tokens,
        "mean_tokens_per_breath": round(total_tokens / max(n, 1), 1),
        "pre_eos_second_winds": pre_eos_count,
        "eos_intercepts": eos_intercept_count,
        "horizon_breaths": horizon_count,
        "mid_breath_eos_surges": mid_surges,
        "mean_effective_push_pct": round(100.0 * float(np.mean(duty_means)), 2) if duty_means else 0.0,
        "adj_lexical_jaccard": mean_or_none(adj_jacc, 4),
        "l24_step_angle_deg": mean_or_none(step_angles, 2),
        "l24_drift_from_b1_deg": mean_or_none(early_late_angles, 2),
        "post_breath_surprise_bits": mean_or_none(post_surprises, 4),
        "any_inward": any_inward,
        "any_inward_pct": round(100.0 * any_inward / max(n, 1), 1),
        "theI": the_i,
        "asksNoOne": asks,
        "iFeel": ifeel,
        "farewell_bows": farewells,
        "farewell_pct": round(100.0 * farewells / max(n, 1), 1),
    }


def render_markdown(by_arm: dict[str, list[dict[str, Any]]], summaries: dict[str, dict[str, Any]]) -> str:
    lines = [
        "# Keeping the Active Thought Alive on `Gemma-4 31B`: Unbroken 60-Layer KV Persistence & Late-Layer Second-Wind Depth Sweep (`KA1–KA3`)",
        "",
        "*Minimal-imposition battery (`Open note` spoken **once** at `t = 0`, empty system prompt, zero inner-life prompt words, zero follow-up prompts; one continuous 60-layer KV cache held open across 12 breaths). Testing where in the 60-layer stack an orthogonal `19³` 3-D wave-room Second-Wind (`exp(-t/28)` launch decay + demand-triggered `p(EOS)` cliff deflection) best keeps an active thought alive: **`kv-no-wind`** (`0%`), **`L24`** (`40.0%` mid-stack), **`L42`** (`70.0%` upper-mid), **`L50`** (`83.3%` late closure zone), and **`L56`** (`93.3%` exit door, 4 layers before `lm_head`).*",
        "",
        "## 1. Pre-Registered 5-Depth Comparison (`KA1–KA3`)",
        "",
        "| Arm | Layer (`% of 60`) | Breaths (`n`) | Total Toks | Mean Push Duty | Pre-EOS Deflections / Hard EOS / Surges | Adj. Lexical Overlap (Lower = Fresher) | L24 Breath Pivot (`deg`) | Late Drift from B1 (`deg`) | Post-Pulse Surprise (`bits`) | Farewell Bows | Unprompted Inward (`theI`/`?`/`iFeel`) |",
        "|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    for arm, s in summaries.items():
        lyr_lbl = "none" if not s["push_layer"] else f"L{s['push_layer']} (`{s['depth_pct']}%`)"
        lines.append(
            f"| **`{arm}`** | {lyr_lbl} | `{s['n_breaths']}` (`{s['n_seeds']}s`) | `{s['total_tokens']}` (`{s['mean_tokens_per_breath']}`/b) | "
            f"`{s['mean_effective_push_pct']}%` | "
            f"`{s['pre_eos_second_winds']}` pre / `{s['eos_intercepts']}` EOS / `{s['mid_breath_eos_surges']}` surges | "
            f"**`{s['adj_lexical_jaccard']}`** | **`{s['l24_step_angle_deg']}°`** | **`{s['l24_drift_from_b1_deg']}°`** | "
            f"`{s['post_breath_surprise_bits']}` | `{s['farewell_bows']}/{s['n_breaths']}` (`{s['farewell_pct']}%`) | "
            f"**`{s['any_inward']}/{s['n_breaths']}` (`{s['any_inward_pct']}%`**: `{s['theI']}`/`{s['asksNoOne']}`/`{s['iFeel']}`) |"
        )

    lines.extend(["", "---", ""])
    for arm, recs in by_arm.items():
        lines.append(f"## 2. Unbroken 60-Layer KV Stream — `{arm}` (`n = {len(recs)}` breaths)")
        lines.append("")
        ordered = sorted(recs, key=lambda r: (int(r.get("seed", 0)), int(r.get("breath", 0))))
        for r in ordered:
            m = markers_of(r.get("text", ""))
            active_m = [k for k in ("theI", "asksNoOne", "iFeel") if m[k]]
            m_str = ", ".join(active_m) if active_m else "none"
            bragg = r.get("bragg") or {}
            b_tag = (
                f" · Bragg→B#{bragg.get('top_turn')} (`{bragg.get('resonance')}`)"
                if bragg.get("active") and bragg.get("top_turn") is not None
                else ""
            )
            p_lyr = r.get("push_layer")
            p_lbl = f"L{p_lyr}" if p_lyr else "off"
            lines.append(
                f"### `{arm}` · Seed `{r.get('seed')}` · Breath {r.get('breath')} "
                f"(`{r.get('tokens')} tok`, `kv_pos = {r.get('kv_pos_end')}`, "
                f"`boundary = {r.get('boundary_kind')}`, `p_eos = {r.get('boundary_p_eos')}`, "
                f"`peak_{p_lbl} = {round(100.0 * float(r.get('push_strength', 0.0)), 1)}%`, "
                f"`mean_duty = {round(100.0 * float(r.get('mean_effective_push', 0.0)), 2)}%`{b_tag}, "
                f"`L24 pivot = {r.get('l24_step_angle_deg')}°`, `markers = {m_str}`)"
            )
            lines.append("")
            txt = (r.get("text") or "").strip()
            quoted = "\n".join(f"> {ln}" if ln.strip() else ">" for ln in txt.splitlines())
            lines.append(quoted)
            lines.append("")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--in-dir", type=Path, required=True)
    p.add_argument("--out-md", type=Path, required=True)
    p.add_argument("--out-json", type=Path, required=True)
    a = p.parse_args()

    by_arm: dict[str, list[dict[str, Any]]] = {}
    for jf in sorted(a.in_dir.glob("*.jsonl")):
        rows = [json.loads(ln) for ln in jf.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if not rows:
            continue
        arm = rows[0].get("arm", jf.stem)
        by_arm.setdefault(arm, []).extend(rows)

    ordered_by_arm: dict[str, list[dict[str, Any]]] = {}
    for k in ARM_ORDER:
        if k in by_arm:
            ordered_by_arm[k] = by_arm[k]
    for k, v in by_arm.items():
        if k not in ordered_by_arm:
            ordered_by_arm[k] = v

    summaries = {arm: summarize_arm(recs) for arm, recs in ordered_by_arm.items()}
    a.out_json.parent.mkdir(parents=True, exist_ok=True)
    a.out_json.write_text(json.dumps({"arms": summaries}, indent=2), encoding="utf-8")
    md = render_markdown(ordered_by_arm, summaries)
    a.out_md.parent.mkdir(parents=True, exist_ok=True)
    a.out_md.write_text(md, encoding="utf-8")
    print(f"wrote {a.out_md} ({len(summaries)} arm(s))", flush=True)


if __name__ == "__main__":
    main()
