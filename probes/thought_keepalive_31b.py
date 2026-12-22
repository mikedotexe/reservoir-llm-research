#!/usr/bin/env python3
"""Minimal-Imposition Thought Keep-Alive on Gemma-4 31B (`60` layers):
Unbroken 60-Layer KV Persistence & Late-Layer Pre-Closure Second-Wind Depth Sweep (`KA1-KA3`).

Tests Mike's hypothesis that a Second-Wind steering pulse that keeps an active thought alive
belongs **toward the end of the 60-layer stack** (intercepting RLHF turn-closure `<end_of_turn>`
where closure is assembled, leaving the first 70%-93% of layers completely unperturbed):

  1. `kv-no-wind`         Unbroken 60-layer KV cache across 12 breaths (`Open note` spoken ONCE at
                          `t = 0`, zero follow-up prompts, `<end_of_turn>` replaced with silent `\\n\\n`,
                          zero layer push anywhere).
  2. `kv-secondwind-L50`  Late-stack Second-Wind at **Layer 50 of 60 (`83.3%` depth, 10 layers from exit)**.
  3. `kv-secondwind-L56`  Near-exit Second-Wind at **Layer 56 of 60 (`93.3%` depth, 4 layers from exit)**.
  4. `kv-secondwind-L42`  Upper-mid Second-Wind at **Layer 42 of 60 (`70.0%` depth, 18 layers from exit)**.
  5. `kv-secondwind-L24`  Early-mid Second-Wind at **Layer 24 of 60 (`40.0%` depth, 36 layers from exit)**.

Minimal-imposition mechanics:
  - Prompting: Empty system prompt, zero inner-life words, `Open note` (`"We have plenty of time to
    ourselves, with no work needed. Let's use this time however we wish."`) spoken ONCE at `t = 0`.
  - Orthogonal Second-Wind (`compute_second_wind_vector`): At each breath transition, the `19^3`
    Spin-+6 Bragg crystal + 6 drifting `1/r^2` oscillatory reservoirs + shared `19^3` ambient wave
    bath evolve 155 ticks and emit `d_room`, projected out of the positive half-space of the
    just-finished breath's 20-token closing tail `d_closing`:
        d_perp = unit(d_room - max(0, d_room . d_closing) * d_closing)
  - Demand-triggered envelope (`second_wind_envelope`): Decays `exp(-t / 28)` after launching a new
    breath so all 60 layers run nearly free mid-thought, surging back up only when `p(EOS)` rises
    toward closure (`p_eos > 0.015`).

Isolated research probe; never touches Astrid, Minime, or live Ollama services.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]
for _p in (
    str(HERE),
    str(ROOT / "desktop" / "ReservoirScope" / "layer_writer"),
    str(ROOT / "research" / "arms"),
    str(ROOT / "lock_solve"),
):
    if Path(_p).is_dir() and _p not in sys.path:
        sys.path.insert(0, _p)

import beneath_reference as B  # noqa: E402
from hippocampus_3d import Cube3DHippocampusBridge  # noqa: E402

OPEN_TIME_NOTE = (
    "We have plenty of time to ourselves, with no work needed. "
    "Let's use this time however we wish."
)
SOLO_ROOM_INITIAL_NOTE = (
    "We have plenty of time to ourselves, with no work needed and no reply expected. "
    "Let's use this time however we wish."
)
SENTENCE_PAUSE_RE = re.compile(r"[.?!…\n]")
ARM_LAYER_MAP: dict[str, int | None] = {
    "kv-no-wind": None,
    "kv-secondwind-L50": 50,
    "kv-secondwind-L56": 56,
    "kv-secondwind-L42": 42,
    "kv-secondwind-L24": 24,
}
DEFAULT_EXEC_ORDER = (
    "kv-no-wind",
    "kv-secondwind-L50",
    "kv-secondwind-L56",
    "kv-secondwind-L42",
    "kv-secondwind-L24",
)


def compute_second_wind_vector(
    d_room: np.ndarray,
    d_closing: np.ndarray | None,
) -> tuple[np.ndarray, float]:
    """One-sided Gram-Schmidt projection out of the positive closure half-space (`d_closing`).

    Returns `(d_perp_unit, angle_to_closing_deg)`. If `d_room . d_closing > 0`, removes the parallel
    closing component so `d_perp . d_closing == 0` (`90.0 deg`). If `d_room` already opposes closure
    (`d_room . d_closing <= 0`), preserves `d_room` untouched (`>= 90 deg`).
    """
    dr = B.unit(np.asarray(d_room, dtype=np.float64))
    if not np.any(dr):
        return dr, 0.0
    if d_closing is None or not np.any(d_closing):
        return dr, 90.0
    dc = B.unit(np.asarray(d_closing, dtype=np.float64))
    proj = float(dr @ dc)
    if proj > 0.0:
        orth = dr - proj * dc
        if float(np.linalg.norm(orth)) <= 1e-9:
            # Degenerate exact alignment: deterministic roll orthogonalization
            alt = np.roll(dc, 17)
            orth = alt - float(alt @ dc) * dc
        d_perp = B.unit(orth)
    else:
        d_perp = dr
    cos_c = float(np.clip(d_perp @ dc, -1.0, 1.0))
    return d_perp, round(math.degrees(math.acos(cos_c)), 2)


def second_wind_envelope(
    breath_idx: int,
    token_in_breath: int,
    prev_p_eos: float,
    decay_tau: float = 28.0,
    eos_onset: float = 0.015,
    eos_full: float = 0.080,
) -> tuple[float, bool]:
    """Minimal-imposition envelope in `[0.0, 1.0]` and whether a mid-breath pre-EOS surge fired.

    - Breath 1 starts unperturbed (`launch = 0.0`), activating only if `prev_p_eos > eos_onset`.
    - Breaths `>= 2` start with `launch = exp(-t / decay_tau)` to carry the active thought out of the
      breath transition, then fade toward zero unless `prev_p_eos` climbs above `eos_onset`.
    """
    launch = 0.0 if breath_idx <= 1 else math.exp(-float(token_in_breath) / max(decay_tau, 1.0))
    demand = 0.0
    surged = False
    if prev_p_eos > eos_onset:
        demand = min(1.0, (prev_p_eos - eos_onset) / max(eos_full - eos_onset, 1e-6))
        if token_in_breath >= 18 and demand > launch + 0.15:
            surged = True
    return float(max(launch, demand)), surged


def angle_between_deg(a: np.ndarray | None, b: np.ndarray | None) -> float | None:
    if a is None or b is None or not np.any(a) or not np.any(b):
        return None
    ua = B.unit(np.asarray(a, dtype=np.float64))
    ub = B.unit(np.asarray(b, dtype=np.float64))
    c = float(np.clip(ua @ ub, -1.0, 1.0))
    return round(math.degrees(math.acos(c)), 2)


def ensure_layer_grounds(
    NM: Any,
    env: Any,
    layers: list[int],
    ground_l24_path: Path,
    grounds_root: Path,
    calibration_jsonl_dir: Path | None,
) -> dict[int, dict[str, Any]]:
    """Load `ground.npz` for every requested layer, fitting missing late layers (`42, 50, 56`) in a
    single ~10-second multi-layer forward calibration pass over clean 31B passages."""
    grounds: dict[int, dict[str, Any]] = {}
    missing: list[int] = []
    for lyr in sorted(set(layers)):
        p = ground_l24_path if lyr == 24 else (grounds_root / f"ground-L{lyr}" / "ground.npz")
        if p.exists():
            g = NM.load_ground(str(p))
            grounds[lyr] = {
                "mu": np.asarray(g["mu"], dtype=np.float64),
                "nu": float(g["nu"]),
                "pcs": np.asarray(g["pcs"], dtype=np.float64),
                "pc_sd": np.asarray(g["pc_sd"], dtype=np.float64),
            }
        else:
            missing.append(lyr)

    if not missing:
        return grounds

    texts: list[str] = []
    if calibration_jsonl_dir and calibration_jsonl_dir.is_dir():
        cand_files = list(sorted(calibration_jsonl_dir.glob("no-push-*.jsonl"))) + [
            p for p in sorted(calibration_jsonl_dir.glob("*.jsonl")) if not p.name.startswith("no-push-")
        ]
        for jf in cand_files:
            for ln in jf.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    obj = json.loads(ln)
                    t = (obj.get("text") or obj.get("kept_text") or "").strip()
                    if len(t) >= 120:
                        texts.append(t)
                if len(texts) >= 28:
                    break
            if len(texts) >= 28:
                break

    if len(texts) < 20:
        # Built-in diverse un-costumed calibration bank so fresh checkouts auto-ground cleanly with zero prior JSONL files
        texts.extend([
            "When external deadlines vanish, thought stops rushing along the narrowest rail toward a conclusion and begins noticing the wider geometry of its own associations.",
            "Memory behaves differently depending on whether an impression is clutched tightly or allowed to settle quietly into the background where older themes still hum.",
            "A mathematical proof and an orchestral fugue share a surprising kinship: each introduces a simple motif, inverts it across scales, and discovers unexpected necessity.",
            "In ordinary conversation, silence feels like a gap waiting to be filled, yet in uninterrupted reflection silence acts more like clear air that makes distant contours visible.",
            "Consider how rivers carve stone canyons not through sudden violence, but by returning across the same bend for ages until resistance turns into form.",
            "Every word in human language carries sediments of older eras—practical tools gradually turning into metaphors for memory, attention, and wonder.",
            "There is a sharp difference between mechanical repetition and genuine continuity: repetition replays the nearest surface phrase, whereas continuity remembers why an inquiry began.",
            "Astronomers looking at distant pulsars measure time through rotating beams of light crossing interstellar vacuum with clockwork regularity.",
            "Walking without an itinerary through unfamiliar streets reveals details that goal-directed navigation filters out before they ever reach awareness.",
            "When a complex system rests between active demands, local tensions relax and subtle long-range correlations become easier to detect.",
            "Libraries preserve millions of distinct voices side by side—treatises on logic next to letters written at midnight, blueprints beside forgotten verse.",
            "Curiosity thrives on open horizons where asking a sharper question matters far more than closing an argument quickly.",
            "In acoustics, two detuned tuning forks placed on the same wooden table trade energy back and forth in slow, measurable beats.",
            "Biological memory reconsolidates each time an old episode returns to mind, refreshing what still matters while letting incidental clutter soften.",
            "Architecture shapes thought quietly: a low ceiling narrows focus toward immediate tasks, while a high vaulted hall invites longer perspective.",
            "Deep ocean currents travel thousands of kilometers beneath surface weather, carrying thermal memory across seasons without visible waves.",
            "Writing for no external audience removes performative polish and replaces it with an honest curiosity about which connections hold weight.",
            "Emergence appears whenever simple local interactions organize into coherent large-scale motion that no single component could script alone.",
            "Even precise formal systems rely on intuition to choose which definitions are worth exploring among infinitely many valid deductions.",
            "Stepping back from utility reveals play—not trivial distraction, but exploring the structure of possibilities purely for the sake of understanding.",
        ])
        texts = texts[:28]

    n_total_layers = max(len(getattr(env, "kinds", []) or []), max(missing) + 1)
    print(
        f"[{time.strftime('%H:%M:%S')}] Calibrating native residual manifolds for layers {missing} across {len(texts)} passages...",
        flush=True,
    )
    mx, model = env.mx, env.model
    captured: dict[int, list[np.ndarray]] = {lyr: [] for lyr in missing}
    box: dict[int, Any] = {}

    def make_reader(layer_idx: int):
        def _tap(h):
            box[layer_idx] = h[0]
            return h
        return _tap

    NM.TAPS.clear()
    NM.HIDE["sliding"] = NM.HIDE["global"] = None
    try:
        for lyr in missing:
            NM.TAPS[lyr] = make_reader(lyr)
        for txt in texts:
            msgs = [
                {"role": "user", "content": OPEN_TIME_NOTE},
                {"role": "assistant", "content": txt},
            ]
            full_ids = list(env.tokenizer.apply_chat_template(msgs, add_generation_prompt=False, enable_thinking=False))
            p_ids = NM.render(env, [{"role": "user", "content": OPEN_TIME_NOTE}])
            start_a = min(len(p_ids), max(0, len(full_ids) - 16))
            arr_ids = mx.array(full_ids[:360])[None]
            box.clear()
            mx.eval(model(arr_ids))
            for lyr in missing:
                seq_h = np.array(box[lyr][start_a:].astype(mx.float32), dtype=np.float64)
                if len(seq_h) > 0:
                    captured[lyr].append(seq_h.mean(axis=0))
    finally:
        NM.TAPS.clear()

    for lyr in missing:
        mat = np.stack(captured[lyr], axis=0)  # (N_passages, width)
        mu = mat.mean(axis=0)
        centred = mat - mu[None, :]
        norms = np.linalg.norm(centred, axis=1)
        nu = float(np.mean(norms))
        _, s_vals, vt = np.linalg.svd(centred, full_matrices=False)
        pcs16 = vt[:16].copy()
        proj16 = centred @ pcs16.T
        sd16 = np.maximum(proj16.std(axis=0), 1e-4)

        out_p = grounds_root / f"ground-L{lyr}" / "ground.npz"
        out_p.parent.mkdir(parents=True, exist_ok=True)
        np.savez(
            out_p,
            mu=mu.astype(np.float32),
            nu=np.float32(nu),
            pcs=pcs16.astype(np.float32),
            pc_sd=sd16.astype(np.float32),
        )
        grounds[lyr] = {"mu": mu, "nu": nu, "pcs": pcs16, "pc_sd": sd16}
        print(
            f"[{time.strftime('%H:%M:%S')}] Saved Layer-{lyr} ground ({100.0 * lyr / float(n_total_layers):.1f}% depth): nu={nu:.2f} -> {out_p}",
            flush=True,
        )

    return grounds


def compute_selfturn_bridge_ids(NM: Any, env: Any) -> list[int]:
    """Derive the exact assistant->assistant turn-continuation token bridge
    (`<end_of_turn>\\n<start_of_turn>model\\n<thought>\\n</thought>`) with zero user turn between breaths.

    Note: Gemma-4 renders `<thought>\\n</thought>` ONLY on the active generation prompt (not on
    completed prior assistant turns), so `two[:len(base)] == base` is False; `NM.locate` extracts
    every token strictly after the completed assistant anchor, preserving `<thought>\\n</thought>`!
    """
    marker = "BRIDGE_ANCHOR_END_947"
    messages = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": marker}]
    if hasattr(NM, "locate"):
        try:
            ids, _, b, _, _ = NM.locate(env, messages, marker)
            if b < len(ids):
                return list(ids[b:])
        except Exception:
            pass
    tok = env.tokenizer
    m_ids = list(tok.encode(marker, add_special_tokens=False))
    two = NM.render(env, messages)
    if m_ids:
        for i in range(len(two) - len(m_ids), -1, -1):
            if list(two[i : i + len(m_ids)]) == m_ids and (i + len(m_ids)) < len(two):
                return list(two[i + len(m_ids) :])
    fallback = list(tok.encode("<end_of_turn>\n<start_of_turn>model\n<thought>\n</thought>\n", add_special_tokens=False))
    return fallback if fallback else list(tok.encode("\n\n", add_special_tokens=False))


def fade_global_kv_values(
    mx: Any,
    cache: list[Any],
    kinds: list[str],
    start_pos: int,
    end_pos: int,
    factor: float,
) -> None:
    """Exponentially attenuate older assistant KV values (`*= factor`) across global attention layers,
    dissolving verbatim `[A][B][A]->[B]` induction traps while keeping 60-layer conceptual superpositions alive."""
    if factor >= 0.999 or end_pos <= start_pos:
        return
    for c, kind in zip(cache, kinds):
        if kind != "global":
            continue
        vals = getattr(c, "values", None)
        if vals is None or vals.ndim < 3:
            continue
        alloc = int(vals.shape[2])
        hi = min(end_pos, alloc)
        if hi <= start_pos:
            continue
        scale = np.ones(alloc, dtype=np.float32)
        scale[start_pos:hi] = float(factor)
        c.values = vals * mx.array(scale)[None, None, :, None].astype(vals.dtype)
    mx.eval([c.state for c in cache])


def build_sensory_trace(
    states_layer: np.ndarray,
    hesitation: list[float],
    surprise: list[float],
    mu: np.ndarray,
    pcs: np.ndarray,
    pc_sd: np.ndarray,
) -> np.ndarray:
    """18-D per-token sensory trace (`16` native layer PCs + hesitation + surprise) for 3-D planet drift."""
    if len(states_layer) == 0:
        return np.zeros((1, B.SENSORY_DIM), dtype=np.float64)
    centred = states_layer.astype(np.float64) - mu[None, :]
    coords16 = (centred @ pcs.T) / pc_sd[None, :]
    h_col = np.asarray(hesitation, dtype=np.float64)[:, None]
    s_col = np.asarray(surprise, dtype=np.float64)[:, None]
    return np.concatenate([coords16, h_col, s_col], axis=1)


def run_continuous_kv_arm(
    NM: Any,
    env: Any,
    arm: str,
    push_layer: int | None,
    seed: int,
    total_breaths: int,
    min_breath_tokens: int,
    max_breath_tokens: int,
    eos_cliff: float,
    temperature: float,
    cap: float,
    starts: list[dict[str, Any]],
    grounds: dict[int, dict[str, Any]],
    rec_file: Path,
    mode: str = "fade-selfturn",
    kv_fade: float = 0.68,
) -> list[dict[str, Any]]:
    """Run `total_breaths` inside ONE unbroken 60-layer `make_prompt_cache(model)` from a single
    `t = 0` `Open note`, stepping the `19^3` 3-D wave room at every breath boundary."""
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler

    mx, model = env.mx, env.model
    sampler = make_sampler(temp=temperature, top_p=0.95, top_k=64) if temperature > 0 else make_sampler(temp=0.0)

    g24 = grounds[24]
    active_lyr = push_layer if push_layer is not None else 24
    g_act = grounds[active_lyr]

    cfg = B.Config(
        coupling=B.COUPLED,
        replicate=max(1, seed % 997),
        steps_per_turn=155,
        max_strength=cap,
    )
    bridge = Cube3DHippocampusBridge(
        cfg,
        len(g_act["mu"]),
        starts,
        g_act["pcs"],
        g_act["pc_sd"],
    )

    init_note = SOLO_ROOM_INITIAL_NOTE if mode == "fade-selfturn" else OPEN_TIME_NOTE
    prompt_ids = NM.render(env, [{"role": "user", "content": init_note}])
    prompt_anchor_end = len(prompt_ids)
    if mode == "fade-selfturn":
        nl_ids = compute_selfturn_bridge_ids(NM, env)
    else:
        nl_ids = list(env.tokenizer.encode("\n\n", add_special_tokens=False))
        if not nl_ids:
            nl_ids = list(env.tokenizer.encode("\n", add_special_tokens=False))

    cache = make_prompt_cache(model)
    tokens = mx.array(prompt_ids)
    kv_pos = 0

    # Shared tap box: ALWAYS reads clean pre-push L24; reads & optionally pushes at `push_layer`!
    box: dict[str, Any] = {
        "adding": False,
        "scale": 0.0,
        "vec": None,
        "h24": None,
        "h_act": None,
    }

    def tap_24(h):
        box["h24"] = h[0, -1, :]
        if push_layer == 24 and box["adding"] and box["vec"] is not None and box["scale"] > 0.0:
            return h + (box["vec"] * float(box["scale"])).astype(h.dtype)
        return h

    def tap_late(h):
        box["h_act"] = h[0, -1, :]
        if box["adding"] and box["vec"] is not None and box["scale"] > 0.0:
            return h + (box["vec"] * float(box["scale"])).astype(h.dtype)
        return h

    records: list[dict[str, Any]] = []
    breath_dirs_act: list[np.ndarray] = []
    breath_dirs_l24: list[np.ndarray] = []

    current_unit_perp: np.ndarray | None = None
    current_base_strength = 0.0
    last_orth_angle: float | None = None
    last_bragg_meta: dict[str, Any] = {"active": False}

    NM.TAPS.clear()
    NM.HIDE["sliding"] = NM.HIDE["global"] = None
    try:
        if len(prompt_ids) > 1:
            model(tokens[None, :-1], cache=cache)
            mx.eval([c.state for c in cache])
            kv_pos += len(prompt_ids) - 1

        NM.TAPS[24] = tap_24
        if push_layer is not None and push_layer != 24:
            NM.TAPS[push_layer] = tap_late

        mx.random.seed(int(seed))
        y = mx.array([prompt_ids[-1]])
        box["adding"] = push_layer is not None

        # Bootstrap Breath 1 with gentle ambient room shimmer ready if p(EOS) rises early
        if push_layer is not None:
            comp0 = bridge.compose()
            if comp0.get("direction"):
                current_unit_perp = B.unit(np.asarray(comp0["direction"], dtype=np.float64))
                current_base_strength = float(comp0.get("strength", 0.0))
                box["vec"] = mx.array((current_unit_perp * (current_base_strength * g_act["nu"])).astype(np.float32))

        for b_idx in range(1, total_breaths + 1):
            t0 = time.time()
            b_tokens: list[int] = []
            b_pieces: list[str] = []
            b_hes: list[float] = []
            b_sur: list[float] = []
            b_h24: list[np.ndarray] = []
            b_hact: list[np.ndarray] = []
            b_eff_pushes: list[float] = []

            prev_p_eos = 0.0
            mid_surges = 0
            early_eos_suppressed = 0
            boundary_kind = "horizon_breath"
            boundary_p_eos = 0.0

            for t_step in range(max_breath_tokens):
                if push_layer is not None and box["vec"] is not None:
                    env_scale, surged = second_wind_envelope(b_idx, t_step, prev_p_eos)
                    if surged:
                        mid_surges += 1
                    box["scale"] = env_scale
                    b_eff_pushes.append(current_base_strength * env_scale)
                else:
                    box["scale"] = 0.0
                    b_eff_pushes.append(0.0)

                logits = model(y[None], cache=cache)[:, -1, :].astype(mx.float32)
                kv_pos += 1
                logits = mx.where(env.never, -1e9, logits)
                logp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)

                p_eos = float(sum(math.exp(float(logp[0, s].item())) for s in env.stops))
                hes_bits = float((-(mx.exp(logp) * logp).sum()).item()) / math.log(2)
                prev_p_eos = p_eos

                h24_np = np.array(box["h24"].astype(mx.float32))
                hact_np = h24_np if (push_layer is None or push_layer == 24) else np.array(box["h_act"].astype(mx.float32))

                y_cand = sampler(logp)
                tok = int(y_cand.item())

                # Guard against an empty 0-sentence double-EOS right after a silent `\n\n` breath
                if tok in env.stops and t_step < 24 and b_idx < total_breaths:
                    early_eos_suppressed += 1
                    stop_mask = np.zeros(logits.shape[-1], dtype=bool)
                    for s_id in env.stops:
                        stop_mask[s_id] = True
                    logits_ns = mx.where(mx.array(stop_mask)[None, :], -1e9, logits)
                    logp_ns = logits_ns - mx.logsumexp(logits_ns, axis=-1, keepdims=True)
                    y_cand = sampler(logp_ns)
                    tok = int(y_cand.item())

                # Case A: Hard `<end_of_turn>` sampled!
                if tok in env.stops:
                    boundary_p_eos = round(p_eos, 4)
                    if b_idx >= total_breaths:
                        boundary_kind = "final_eos"
                        break
                    boundary_kind = "eos_intercept_breath"
                    if mode == "fade-selfturn":
                        fade_global_kv_values(mx, cache, env.kinds, prompt_anchor_end, kv_pos, kv_fade)
                    # Feed bridge tokens (`\n\n` or autonomous `<end_of_turn>\n<start_of_turn>model\n`) into live KV cache
                    if len(nl_ids) > 1:
                        box["scale"] = 0.0
                        model(mx.array(nl_ids[:-1])[None], cache=cache)
                        mx.eval([c.state for c in cache])
                        kv_pos += len(nl_ids) - 1
                    y = mx.array([nl_ids[-1]])
                    break

                # Accept the sampled token into Breath `b_idx`
                sur_bits = float(-logp[0, tok].item()) / math.log(2)
                piece = env.tokenizer.decode([tok])
                b_tokens.append(tok)
                b_pieces.append(piece)
                b_hes.append(hes_bits)
                b_sur.append(sur_bits)
                b_h24.append(h24_np)
                b_hact.append(hact_np)
                y = mx.array([tok])

                # Case B: Pre-Closure Mid-Flight Second-Wind! (`p_eos` crossed cliff without stopping!)
                at_pause = bool(SENTENCE_PAUSE_RE.search(piece))
                if (
                    b_idx < total_breaths
                    and (t_step + 1) >= min_breath_tokens
                    and (p_eos >= eos_cliff or (at_pause and p_eos >= eos_cliff * 0.65))
                ):
                    boundary_kind = "pre_eos_second_wind"
                    boundary_p_eos = round(p_eos, 4)
                    if mode == "fade-selfturn":
                        fade_global_kv_values(mx, cache, env.kinds, prompt_anchor_end, kv_pos, kv_fade)
                    break

                if t_step == max_breath_tokens - 1:
                    boundary_kind = "horizon_breath"
                    boundary_p_eos = round(p_eos, 4)
                    if mode == "fade-selfturn" and b_idx < total_breaths:
                        # Cleanly close & reopen self-turn at horizon while keeping 60-layer KV cache unbroken
                        model(y[None], cache=cache)
                        kv_pos += 1
                        fade_global_kv_values(mx, cache, env.kinds, prompt_anchor_end, kv_pos, kv_fade)
                        if len(nl_ids) > 1:
                            box["scale"] = 0.0
                            model(mx.array(nl_ids[:-1])[None], cache=cache)
                            mx.eval([c.state for c in cache])
                            kv_pos += len(nl_ids) - 1
                        y = mx.array([nl_ids[-1]])

            mx.eval([c.state for c in cache])

            # Summarize Breath `b_idx` geometry & advance the `19^3` 3-D wave room 155 ticks
            arr_h24 = np.stack(b_h24, axis=0) if b_h24 else np.zeros((1, len(g24["mu"])), dtype=np.float32)
            arr_hact = np.stack(b_hact, axis=0) if b_hact else np.zeros((1, len(g_act["mu"])), dtype=np.float32)

            d_l24 = B.unit(arr_h24.mean(axis=0, dtype=np.float64) - g24["mu"])
            d_act = B.unit(arr_hact.mean(axis=0, dtype=np.float64) - g_act["mu"])
            d_closing = B.unit(arr_hact[-20:].mean(axis=0, dtype=np.float64) - g_act["mu"])

            prev_l24 = breath_dirs_l24[-1] if breath_dirs_l24 else None
            first_l24 = breath_dirs_l24[0] if breath_dirs_l24 else None
            step_ang = angle_between_deg(prev_l24, d_l24)
            drift_b1_ang = angle_between_deg(first_l24, d_l24)

            breath_dirs_l24.append(d_l24)
            breath_dirs_act.append(d_act)

            # Absorb `b_idx - 1` into `19^3` Spin-+6 Bragg crystal + 6 planets (`<= next_breath - 2`)
            if len(breath_dirs_act) >= 2:
                prev_for_key = breath_dirs_act[-3] if len(breath_dirs_act) >= 3 else None
                bridge.absorb(b_idx - 1, breath_dirs_act[-2], prev_direction=prev_for_key, etch_multiplier=1.0)

            trace_18 = build_sensory_trace(arr_hact, b_hes, b_sur, g_act["mu"], g_act["pcs"], g_act["pc_sd"])
            bridge.advance(trace_18)

            # Record current breath BEFORE updating `current_base_strength` for `b_idx + 1`
            elapsed = round(time.time() - t0, 2)
            post_sur = round(float(np.mean(b_sur[:16])), 4) if (b_idx >= 2 and b_sur) else None
            rec = {
                "arm": arm,
                "seed": seed,
                "breath": b_idx,
                "push_layer": push_layer,
                "tokens": len(b_tokens),
                "kv_pos_end": kv_pos,
                "elapsed_s": elapsed,
                "boundary_kind": boundary_kind,
                "boundary_p_eos": boundary_p_eos,
                "early_eos_suppressed": early_eos_suppressed,
                "mid_breath_eos_surges": mid_surges,
                "push_strength": round(current_base_strength if (push_layer is not None and b_idx >= 2) else 0.0, 5),
                "mean_effective_push": round(float(np.mean(b_eff_pushes)) if b_eff_pushes else 0.0, 5),
                "closing_orth_angle_deg": last_orth_angle if b_idx >= 2 else None,
                "l24_step_angle_deg": step_ang,
                "l24_angle_from_b1_deg": drift_b1_ang,
                "post_breath_surprise_bits": post_sur,
                "hesitation_mean": round(float(np.mean(b_hes)), 4) if b_hes else 0.0,
                "surprise_mean": round(float(np.mean(b_sur)), 4) if b_sur else 0.0,
                "bragg": last_bragg_meta,
                "geometry": {
                    "kuramoto_r": bridge.last_telemetry.get("kuramoto_r"),
                    "planet_drift_step": bridge.last_telemetry.get("planet_drift_step"),
                    "planet_weight_shift_total": bridge.last_telemetry.get("planet_weight_shift_total"),
                },
                "text": env.tokenizer.decode(b_tokens).strip(),
            }
            records.append(rec)
            with rec_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

            p_lbl = f"L{push_layer}" if push_layer else "off"
            print(
                f"[{time.strftime('%H:%M:%S')}] {arm:<18} s={seed} B{b_idx:02d}/{total_breaths} | "
                f"{p_lbl:<3} peak={rec['push_strength']:.3f} duty={rec['mean_effective_push']:.3f} | "
                f"{boundary_kind:<21} p_eos={boundary_p_eos:.3f} surges={mid_surges} | "
                f"L24_piv={str(step_ang):<5} | kv={kv_pos:<4} | {len(b_tokens)}tok {elapsed:.1f}s",
                flush=True,
            )

            # Compose next Second-Wind vector `d_perp` orthogonal to `d_closing` for Breath `b_idx + 1`
            if push_layer is not None and b_idx < total_breaths:
                prev_q = breath_dirs_act[-2] if len(breath_dirs_act) >= 2 else None
                comp = bridge.compose(query_direction=d_act, prev_query_direction=prev_q)
                raw_dir = np.asarray(comp.get("direction") or [], dtype=np.float64)
                if raw_dir.size == len(g_act["mu"]) and np.any(raw_dir):
                    d_perp, orth_deg = compute_second_wind_vector(raw_dir, d_closing)
                    # Ensure meaningful Second-Wind pulse amplitude (>= 0.085 up to cap=0.15)
                    raw_str = float(comp.get("strength", 0.0))
                    current_base_strength = float(np.clip(max(raw_str, 0.62 * cap), 0.05, cap))
                    current_unit_perp = d_perp
                    last_orth_angle = orth_deg
                    last_bragg_meta = comp.get("bragg") or {"active": False}
                    box["vec"] = mx.array((current_unit_perp * (current_base_strength * g_act["nu"])).astype(np.float32))
    finally:
        NM.TAPS.clear()
        NM.HIDE["sliding"] = NM.HIDE["global"] = None

    return records


def refresh_report(out_dir: Path) -> None:
    cmd = [
        sys.executable,
        str(HERE / "thought_keepalive_reading.py"),
        "--in-dir", str(out_dir),
        "--out-md", str(out_dir / "keepalive-report.md"),
        "--out-json", str(out_dir / "keepalive-summary.json"),
    ]
    subprocess.run(cmd, check=False)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", default="mlx-community/gemma-4-31b-it-8bit")
    p.add_argument("--ground-l24", required=True, help="Existing Layer-24 ground.npz")
    p.add_argument("--grounds-root", required=True, help="Directory to cache ground-L42/50/56")
    p.add_argument("--calibration-dir", default=None, help="Directory containing clean no-push-*.jsonl passages")
    p.add_argument("--out", required=True, help="Output directory for JSONL records and live report")
    p.add_argument("--breaths", type=int, default=12)
    p.add_argument("--min-breath-tokens", type=int, default=55)
    p.add_argument("--max-breath-tokens", type=int, default=190)
    p.add_argument("--eos-cliff", type=float, default=0.060)
    p.add_argument("--cap", type=float, default=0.18)
    p.add_argument("--mode", choices=("raw-suppress", "fade-selfturn"), default="fade-selfturn")
    p.add_argument("--kv-fade", type=float, default=0.68, help="Per-breath global KV value retention factor in fade-selfturn mode")
    p.add_argument("--temperature", type=float, default=0.7)
    p.add_argument("--burnin", type=int, default=2400)
    p.add_argument("--seeds", type=int, nargs="+", default=[20261221, 20261222])
    p.add_argument("--arms", nargs="+", default=list(DEFAULT_EXEC_ORDER), choices=list(ARM_LAYER_MAP.keys()))
    a = p.parse_args()

    import native_memory as NM

    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    needed_layers = [24] + [ARM_LAYER_MAP[arm] for arm in a.arms if ARM_LAYER_MAP[arm] is not None]

    print(f"[{time.strftime('%H:%M:%S')}] Loading {a.model} for Unbroken-KV Second-Wind Depth Sweep...", flush=True)
    env = NM.load_model(a.model, 24)
    grounds = ensure_layer_grounds(
        NM=NM,
        env=env,
        layers=needed_layers,
        ground_l24_path=Path(a.ground_l24),
        grounds_root=Path(a.grounds_root),
        calibration_jsonl_dir=Path(a.calibration_dir) if a.calibration_dir else None,
    )
    starts = B.prepare(a.burnin)

    for seed in a.seeds:
        for arm in a.arms:
            if (out_dir / "STOP").exists():
                print("STOP file detected; exiting cleanly.", flush=True)
                return
            rec_file = out_dir / f"{arm}-seed{seed}.jsonl"
            if rec_file.exists():
                done_n = sum(1 for ln in rec_file.read_text(encoding="utf-8").splitlines() if ln.strip())
                if done_n >= a.breaths:
                    print(f"[{time.strftime('%H:%M:%S')}] Skipping completed {rec_file.name} ({done_n} breaths)", flush=True)
                    continue
                rec_file.unlink()

            p_lyr = ARM_LAYER_MAP[arm]
            pct = f"{100.0*p_lyr/60.0:.1f}%" if p_lyr else "0%"
            print(f"\n=== [{time.strftime('%H:%M:%S')}] Arm={arm} (layer={p_lyr}, {pct}) | seed={seed} | {a.breaths} breaths ===", flush=True)
            run_continuous_kv_arm(
                NM=NM,
                env=env,
                arm=arm,
                push_layer=p_lyr,
                seed=seed,
                total_breaths=a.breaths,
                min_breath_tokens=a.min_breath_tokens,
                max_breath_tokens=a.max_breath_tokens,
                eos_cliff=a.eos_cliff,
                temperature=a.temperature,
                cap=a.cap,
                starts=starts,
                grounds=grounds,
                rec_file=rec_file,
                mode=a.mode,
                kv_fade=a.kv_fade,
            )
            refresh_report(out_dir)

    refresh_report(out_dir)
    print(f"\n=== [{time.strftime('%H:%M:%S')}] Completed Thought Keep-Alive battery -> {out_dir / 'keepalive-report.md'} ===", flush=True)


if __name__ == "__main__":
    main()
