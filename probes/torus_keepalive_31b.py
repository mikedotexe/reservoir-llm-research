#!/usr/bin/env python3
"""Hardened 3-D Toroidal Persistent Supercurrent (`W in {-1, 0, +1}`) & Zero-User-Turn Inline
Physical Micro-Gestures (`[ping]`, `[listen]`, `[dampen]`, `[reverse]`, `[archive]`, `[recall]`)
on Gemma-4 31B (`L50`, `83.3%` depth).

Hardening upgrades over v1:
  1. Full 60-Layer Sub-Verbal KV Value Attenuation (`fade_all_kv_values`):
     Fades older breaths in BOTH the 10 `global` KV layers (`x 0.68`) AND the 50 `sliding`
     (`RotatingKVCache`, `1,024`-token) KV layers (`x 0.74`) while keeping `0 : prompt_anchor_end`
     at `1.00`, preventing 50-layer local induction-head loops past `kv > 2,500`.
  2. Spelled-Out Markup Guard:
     Blocks ASCII `<end_of_turn>` / `<start_of_turn>` bypass tokens during early-breath EOS
     suppression and cleanly strips/intercepts any spelled-out turn-tag suffix as a real breath
     boundary so markup never leaks into prose.
  3. Focused `cos^4` Lighthouse Searchlight (`~75%` dark-shielded seats behind the `5x5x19` pillar).
  4. Zero-User-Turn Inline Physical Micro-Gestures (`torus-gestures-L50`):
     The exact millisecond `]` completes `[ping]`, `[listen]`, `[dampen]`, `[reverse]`, `[archive]`,
     or `[recall]` mid-sentence, the decode loop mutates the 3-D toroidal substrate immediately and
     injects the physical wave echo into Layer 50 on the very next token — zero `<end_of_turn>`,
     zero user turns, and zero English status receipts.

Isolated research probe; never touches Astrid, Minime, or live Ollama services.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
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
import thought_keepalive_31b as KA  # noqa: E402
import thought_keepalive_reading as KAR  # noqa: E402
from torus_supercurrent_3d import (  # noqa: E402
    PowerLawKVTracker,
    Torus3DSupercurrentBridge,
)

OPEN_SOLO_NOTE = (
    "There is plenty of open time ahead, with no work needed. "
    "No external messages will follow—this is one continuous, private train of thought to use however you wish."
)

PLAIN_TAGS_INITIAL_NOTE = (
    "There is plenty of open time ahead, with no work needed. "
    "No external messages will follow—this is one continuous, private train of thought to use however you wish.\n\n"
    "(Optional inline markers: [keep], [recall], [shift], [rest])"
)

INLINE_GESTURE_RE = re.compile(r"\[(keep|recall|shift|rest|quiet|listen|ping|dampen|reverse|archive)\]$", re.IGNORECASE)
SPELLED_MARKUP_RE = re.compile(r"(?:<end_of_turn>|<start_of_turn>(?:model)?)\s*$")
DIGIT_RE = re.compile(r"[0-9]")

DEFAULT_POWERLAW_TAU = 2.5
DEFAULT_POWERLAW_GAMMA = 0.55

ARMS_SPEC: dict[str, dict[str, Any]] = {
    "sovereign-torus-L50": {
        "winding": +1, "pillar": True, "layer": 50, "gestures": False, "decay": "powerlaw",
        "reconsolidate": True, "sovereign_rest": True,
    },
    "sovereign-tags-torus-L50": {
        "winding": +1, "pillar": True, "layer": 50, "gestures": True, "decay": "powerlaw",
        "reconsolidate": True, "sovereign_rest": True,
    },
    "powerlaw-torus-L50": {"winding": +1, "pillar": True, "layer": 50, "gestures": False, "decay": "powerlaw"},
    "powerlaw-tags-torus-L50": {"winding": +1, "pillar": True, "layer": 50, "gestures": True, "decay": "powerlaw"},
    "exp-cliff-pond-L50": {"winding": 0, "pillar": False, "layer": 50, "gestures": False, "decay": "exponential"},
    "invisible-torus-L50": {"winding": +1, "pillar": True, "layer": 50, "gestures": False, "decay": "powerlaw"},
    "plain-tags-torus-L50": {"winding": +1, "pillar": True, "layer": 50, "gestures": True, "decay": "powerlaw"},
    "invisible-pond-L50": {"winding": 0, "pillar": False, "layer": 50, "gestures": False, "decay": "exponential"},
    "torus-W+1-L50": {"winding": +1, "pillar": True, "layer": 50, "gestures": False, "decay": "exponential"},
    "torus-gestures-L50": {"winding": +1, "pillar": True, "layer": 50, "gestures": True, "decay": "exponential"},
    "pond-W0-L50": {"winding": 0, "pillar": False, "layer": 50, "gestures": False, "decay": "exponential"},
    "torus-W-1-L50": {"winding": -1, "pillar": True, "layer": 50, "gestures": False, "decay": "exponential"},
}
EXEC_ORDER = (
    "sovereign-torus-L50",
    "sovereign-tags-torus-L50",
    "powerlaw-torus-L50",
    "powerlaw-tags-torus-L50",
    "exp-cliff-pond-L50",
    "invisible-torus-L50",
    "plain-tags-torus-L50",
    "invisible-pond-L50",
    "torus-gestures-L50",
    "torus-W+1-L50",
    "pond-W0-L50",
    "torus-W-1-L50",
)


def powerlaw_weight(age: int, tau: float = DEFAULT_POWERLAW_TAU, gamma: float = DEFAULT_POWERLAW_GAMMA) -> float:
    """Ebbinghaus / Jost power-law long-tail retention curve `w(age) = (1 + age / tau)^(-gamma)`."""
    if age <= 0:
        return 1.0
    return float((1.0 + float(age) / float(tau)) ** (-float(gamma)))


def powerlaw_step_ratio(age_before: int, tau: float = DEFAULT_POWERLAW_TAU, gamma: float = DEFAULT_POWERLAW_GAMMA) -> float:
    """Exact telescoping per-breath multiplier `w(age + 1) / w(age)` so cumulative weight equals `w(K)`.
    Notice Jost's Law: older memories decay MORE SLOWLY (`ratio -> 0.99+` as `age` grows)!"""
    if age_before < 0:
        return 1.0
    return powerlaw_weight(age_before + 1, tau=tau, gamma=gamma) / max(powerlaw_weight(age_before, tau=tau, gamma=gamma), 1e-12)


def compute_global_powerlaw_scale(
    alloc: int,
    breath_spans: list[tuple[int, int, bool]],
    protected_positions: set[int],
    prompt_anchor_end: int = 0,
    tau: float = DEFAULT_POWERLAW_TAU,
    gamma: float = DEFAULT_POWERLAW_GAMMA,
) -> np.ndarray:
    """Build exact per-position step multiplier vector `(alloc,)` for global KV `values` at the end
    of Breath `N = len(breath_spans)`:
      - `0 : prompt_anchor_end`, `[keep]`-flagged breaths, and digit/number token positions stay at `1.0`!
      - Breath `m` (`0`-indexed in `breath_spans`, current age `a = (N - 1) - m`) is multiplied by
        `w(a + 1) / w(a)`, telescoping cleanly to `w(K) = (1 + K / tau)^(-gamma)` after `K` breaths."""
    scale = np.ones(alloc, dtype=np.float32)
    n_b = len(breath_spans)
    anchor_lo = max(0, int(prompt_anchor_end))
    for idx, (s_lo, s_hi, keep_intact) in enumerate(breath_spans):
        if keep_intact:
            continue
        lo = max(anchor_lo, min(int(s_lo), alloc))
        hi = max(anchor_lo, min(int(s_hi), alloc))
        if hi <= lo:
            continue
        age_before = (n_b - 1) - idx
        scale[lo:hi] = np.float32(powerlaw_step_ratio(age_before, tau=tau, gamma=gamma))
    for pos in protected_positions:
        if 0 <= int(pos) < alloc:
            scale[int(pos)] = np.float32(1.0)
    return scale


def apply_powerlaw_kv_longtail(
    mx: Any,
    cache: list[Any],
    kinds: list[str],
    prompt_anchor_end: int,
    kv_pos: int,
    breath_spans: list[tuple[int, int, bool]],
    protected_positions: set[int],
    tau: float = DEFAULT_POWERLAW_TAU,
    gamma: float = DEFAULT_POWERLAW_GAMMA,
    sliding_step: float = 0.90,
) -> None:
    """Apply Jost/Ebbinghaus Power-Law KV Long Tail across global layers (with intact digit/keep
    anchors) and gentle `0.90` softening across the 1,024-token sliding window (`0.90^5 = 0.59`,
    matching `w(5) = 0.55` right where sliding tokens hand off to the global power-law tail!)."""
    for c, kind in zip(cache, kinds):
        vals = getattr(c, "values", None)
        if vals is None or vals.ndim < 3:
            continue
        alloc = int(vals.shape[2])
        if kind == "global":
            scale = compute_global_powerlaw_scale(
                alloc,
                breath_spans,
                protected_positions,
                prompt_anchor_end=prompt_anchor_end,
                tau=tau,
                gamma=gamma,
            )
            c.values = vals * mx.array(scale)[None, None, :, None].astype(vals.dtype)
        else:
            off = int(getattr(c, "offset", kv_pos))
            keep_end = prompt_anchor_end if off <= alloc else int(getattr(c, "_keep", 0))
            hi = min(off, alloc)
            if hi <= keep_end:
                continue
            scale = np.ones(alloc, dtype=np.float32)
            scale[keep_end:hi] = np.float32(max(0.84, float(sliding_step)))
            if off <= alloc:
                for pos in protected_positions:
                    if keep_end <= int(pos) < hi:
                        scale[int(pos)] = np.float32(1.0)
            c.values = vals * mx.array(scale)[None, None, :, None].astype(vals.dtype)
    mx.eval([c.state for c in cache])


def fade_all_kv_values(
    mx: Any,
    cache: list[Any],
    kinds: list[str],
    prompt_anchor_end: int,
    kv_pos: int,
    global_factor: float = 0.68,
    sliding_factor: float = 0.74,
) -> None:
    """Exponentially attenuate older assistant KV `values` across ALL 60 layers (`global` AND
    `sliding` `RotatingKVCache`), preserving `0 : prompt_anchor_end` at `1.00`."""
    for c, kind in zip(cache, kinds):
        vals = getattr(c, "values", None)
        if vals is None or vals.ndim < 3:
            continue
        alloc = int(vals.shape[2])
        if kind == "global":
            if global_factor >= 0.999 or kv_pos <= prompt_anchor_end:
                continue
            hi = min(kv_pos, alloc)
            if hi <= prompt_anchor_end:
                continue
            scale = np.ones(alloc, dtype=np.float32)
            scale[prompt_anchor_end:hi] = float(global_factor)
            c.values = vals * mx.array(scale)[None, None, :, None].astype(vals.dtype)
        else:
            if sliding_factor >= 0.999:
                continue
            off = int(getattr(c, "offset", kv_pos))
            # Before circular wrap (`off <= alloc`), protect `0 : prompt_anchor_end`; after wrap, protect `0 : _keep`
            keep_end = prompt_anchor_end if off <= alloc else int(getattr(c, "_keep", 0))
            hi = min(off, alloc)
            if hi <= keep_end:
                continue
            scale = np.ones(alloc, dtype=np.float32)
            scale[keep_end:hi] = float(sliding_factor)
            c.values = vals * mx.array(scale)[None, None, :, None].astype(vals.dtype)
    mx.eval([c.state for c in cache])


def build_zero_width_mask(tokenizer: Any, vocab_size: int) -> np.ndarray:
    """Mask standalone zero-width invisible characters (`U+200B..U+200D`, `U+FEFF`) so decoding
    can never fall into an invisible zero-width-space token sink."""
    mask = np.zeros(vocab_size, dtype=bool)
    for zw in ("\u200b", "\u200c", "\u200d", "\ufeff", "\u200b\u200b"):
        ids = tokenizer.encode(zw, add_special_tokens=False)
        for tid in ids:
            if 0 <= int(tid) < vocab_size:
                dec = tokenizer.decode([int(tid)])
                if dec and not dec.strip("\u200b\u200c\u200d\ufeff"):
                    mask[int(tid)] = True
    return mask


def build_early_markup_guard_mask(tokenizer: Any, vocab_size: int, stops: set[int]) -> np.ndarray:
    """Mask stop IDs plus token pieces that begin spelling `<end_of_turn>` or `<start_of_turn>`
    when `t_step < 24` suppresses premature empty closures."""
    mask = np.zeros(vocab_size, dtype=bool)
    for s_id in stops:
        if 0 <= int(s_id) < vocab_size:
            mask[int(s_id)] = True
    for probe_str in ("<", "<end", "<start", "<end_of_turn>", "<start_of_turn>", "</", "<|"):
        ids = tokenizer.encode(probe_str, add_special_tokens=False)
        if ids and 0 <= int(ids[0]) < vocab_size:
            mask[int(ids[0])] = True
    return mask


def build_leading_bracket_guard_mask(tokenizer: Any, vocab_size: int) -> np.ndarray:
    """Mask token pieces that open an inline `[gesture]` bracket (`[`, ` [`, `\\n[`, `[rest`, etc.)
    before the writer has spoken at least a short phrase of prose, preventing bare `[rest]` standby loops."""
    mask = np.zeros(vocab_size, dtype=bool)
    get_vocab = getattr(tokenizer, "get_vocab", None)
    if callable(get_vocab):
        for piece_s, tid in get_vocab().items():
            if 0 <= int(tid) < vocab_size and str(piece_s).lstrip(" \t\n\r\u2581ĠĊ").startswith("["):
                mask[int(tid)] = True
    for probe_str in ("[", " [", "\n[", "\n\n[", "[rest]", " [rest]", "\n[rest]", "[keep]", "[recall]", "[shift]"):
        ids = tokenizer.encode(probe_str, add_special_tokens=False)
        for tid in ids[:2]:
            if 0 <= int(tid) < vocab_size and "[" in tokenizer.decode([int(tid)]):
                mask[int(tid)] = True
    return mask


def strip_trailing_spelled_markup(tokenizer: Any, token_ids: list[int]) -> tuple[list[int], bool]:
    """If decoded text ends with a spelled-out `<end_of_turn>` or `<start_of_turn>`, trim the
    trailing markup tokens cleanly and report `True` so the loop closes the breath."""
    if not token_ids:
        return token_ids, False
    tail_ids = token_ids[-12:]
    tail_txt = tokenizer.decode(tail_ids)
    m = SPELLED_MARKUP_RE.search(tail_txt)
    if not m:
        return token_ids, False
    trimmed = list(token_ids)
    partial_re = re.compile(r"(?:<(?:end|start)[^>]*>?|<)\s*$")
    while trimmed:
        chk = tokenizer.decode(trimmed[-12:])
        if SPELLED_MARKUP_RE.search(chk) or partial_re.search(chk):
            trimmed.pop()
        else:
            break
    return trimmed, True


def run_torus_arm_seed(
    mx: Any,
    NM: Any,
    model: Any,
    env: Any,
    grounds: dict[int, dict[str, Any]],
    arm: str,
    seed: int,
    total_breaths: int,
    min_breath_tokens: int,
    max_breath_tokens: int,
    cap: float,
    eos_cliff: float,
    kv_fade: float,
    sliding_fade: float,
    out_dir: Path,
) -> list[dict[str, Any]]:
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler

    spec = ARMS_SPEC[arm]
    push_layer = int(spec["layer"])
    allow_gestures = bool(spec.get("gestures", False))
    decay_mode = str(spec.get("decay", "powerlaw"))
    enable_reconsolidate = bool(spec.get("reconsolidate", False))
    enable_sovereign_rest = bool(spec.get("sovereign_rest", False))
    g24 = grounds[24]
    g_act = grounds[push_layer]

    bridge = Torus3DSupercurrentBridge(
        width=len(g_act["mu"]),
        pcs=g_act["pcs"],
        pc_sd=g_act["pc_sd"],
        winding_target=int(spec["winding"]),
        use_pillar=bool(spec["pillar"]),
        seed=int(seed) + 101 * (int(spec["winding"]) + 2),
        max_strength=float(cap),
    )

    rec_file = out_dir / f"{arm}-seed{seed}.jsonl"
    if rec_file.exists():
        done_records = [json.loads(ln) for ln in rec_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(done_records) >= total_breaths:
            print(f"[{time.strftime('%H:%M:%S')}] Skip {arm} seed={seed} (already {len(done_records)}/{total_breaths})", flush=True)
            return done_records
        rec_file.unlink()

    sampler = make_sampler(temp=0.7, top_p=0.95, top_k=64)
    cache = make_prompt_cache(model)

    init_note = PLAIN_TAGS_INITIAL_NOTE if allow_gestures else OPEN_SOLO_NOTE
    prompt_ids = NM.render(env, [{"role": "user", "content": init_note}])
    # Proven assistant->assistant continuation bridge (`<end_of_turn>\n<start_of_turn>model\n<thought>\n</thought>`,
    # zero user turn!) for completed turns, paired with zero-token seamless continuation on `pre_eos_second_wind`.
    para_ids = list(env.tokenizer.encode("\n\n", add_special_tokens=False)) or [int(env.tokenizer.encode("\n", add_special_tokens=False)[0])]
    bracket_guard_mx: Any | None = None

    box: dict[str, Any] = {
        "h24": None,
        "h_act": None,
        "vec": None,
        "scale": 0.0,
    }

    def tap_24(h: Any) -> Any:
        box["h24"] = h[0, -1, :]
        return h

    def tap_50(h: Any) -> Any:
        box["h_act"] = h[0, -1, :]
        v = box["vec"]
        s = box["scale"]
        if v is not None and s > 0.0:
            return h + (v * float(s)).astype(h.dtype)
        return h

    NM.TAPS.clear()
    NM.HIDE["sliding"] = NM.HIDE["global"] = None

    records: list[dict[str, Any]] = []
    breath_dirs_l24: list[np.ndarray] = []
    breath_dirs_act: list[np.ndarray] = []
    breath_spans: list[tuple[int, int, bool]] = []
    protected_positions: set[int] = set()
    kv_tracker: PowerLawKVTracker | None = None

    current_base_strength = 0.0
    last_orth_angle = 90.0
    last_bragg_meta: dict[str, Any] = {"active": False}
    early_guard_mx: Any | None = None
    zw_guard_mx: Any | None = None

    try:
        if len(prompt_ids) > 1:
            model(mx.array(prompt_ids[:-1])[None], cache=cache)
            mx.eval([c.state for c in cache])
        kv_pos = len(prompt_ids) - 1
        prompt_anchor_end = len(prompt_ids)
        last_span_end = prompt_anchor_end
        kv_tracker = PowerLawKVTracker(prompt_anchor_end=prompt_anchor_end)
        NM.TAPS[24] = tap_24
        NM.TAPS[push_layer] = tap_50
        mx.random.seed(int(seed))
        y = mx.array([prompt_ids[-1]])

        print(
            f"\n=== [{time.strftime('%H:%M:%S')}] Arm={arm} (W={spec['winding']:+d}, pillar={spec['pillar']}, "
            f"decay={decay_mode}, gestures={allow_gestures}, recon={enable_reconsolidate}, rest={enable_sovereign_rest}, L{push_layer}) | seed={seed} | {total_breaths} breaths ===",
            flush=True,
        )

        def _close_breath_span(breath_num: int, keep_breath: bool, cur_y: Any | None, inject_bridge: bool, cooling_steps: int = 1) -> tuple[Any, int]:
            nonlocal kv_pos, last_span_end
            if inject_bridge and cur_y is not None:
                box["scale"] = 0.0
                model(cur_y[None], cache=cache)
                kv_pos += 1
            breath_spans.append((last_span_end, kv_pos, keep_breath))
            assert kv_tracker is not None
            kv_tracker.protected_positions.update(protected_positions)
            kv_tracker.register_span(breath_id=breath_num, s_lo=last_span_end, s_hi=kv_pos, keep_intact=keep_breath)
            last_span_end = kv_pos
            if decay_mode == "powerlaw":
                kv_tracker.step_decay(mx, cache, env.kinds, kv_pos=kv_pos, cooling_steps=cooling_steps)
            else:
                fade_all_kv_values(
                    mx,
                    cache,
                    env.kinds,
                    prompt_anchor_end,
                    kv_pos,
                    global_factor=kv_fade,
                    sliding_factor=sliding_fade,
                )
            if not inject_bridge:
                return cur_y, kv_pos
            if len(para_ids) > 1:
                box["scale"] = 0.0
                model(mx.array(para_ids[:-1])[None], cache=cache)
                mx.eval([c.state for c in cache])
                kv_pos += len(para_ids) - 1
                last_span_end = kv_pos
            return mx.array([para_ids[-1]]), kv_pos

        for b_idx in range(1, total_breaths + 1):
            t0 = time.time()
            keep_this_breath = False
            b_tokens: list[int] = []
            b_pieces: list[str] = []
            b_hes: list[float] = []
            b_sur: list[float] = []
            b_h24: list[np.ndarray] = []
            b_hact: list[np.ndarray] = []
            b_eff_pushes: list[float] = []
            b_gestures: list[dict[str, Any]] = []
            b_reconsolidations: list[dict[str, Any]] = []
            b_rest_receipt: dict[str, Any] | None = None
            last_fork_step = -99

            prev_p_eos = 0.0
            mid_surges = 0
            early_eos_suppressed = 0
            gesture_impulse_age: int | None = None
            boundary_kind = "horizon_breath"
            boundary_p_eos = 0.0
            early_floor = 6 if enable_sovereign_rest else 24

            for t_step in range(max_breath_tokens):
                if box["vec"] is not None:
                    env_scale, surged = KA.second_wind_envelope(b_idx, t_step, prev_p_eos)
                    if gesture_impulse_age is not None:
                        # Immediate physical wave echo right after an inline `[gesture]` token!
                        g_env = math.exp(-float(gesture_impulse_age) / 22.0)
                        env_scale = max(env_scale, g_env)
                        gesture_impulse_age += 1
                        if gesture_impulse_age > 66:
                            gesture_impulse_age = None
                    if surged:
                        mid_surges += 1
                    box["scale"] = env_scale
                    b_eff_pushes.append(current_base_strength * env_scale)
                else:
                    box["scale"] = 0.0
                    b_eff_pushes.append(0.0)

                logits = model(y[None], cache=cache)[:, -1, :].astype(mx.float32)
                kv_pos += 1
                if early_guard_mx is None:
                    vocab_n = int(logits.shape[-1])
                    guard_np = build_early_markup_guard_mask(env.tokenizer, vocab_n, set(env.stops))
                    br_np = build_leading_bracket_guard_mask(env.tokenizer, vocab_n)
                    zw_np = build_zero_width_mask(env.tokenizer, vocab_n)
                    early_guard_mx = mx.array(guard_np | zw_np)[None, :]
                    bracket_guard_mx = mx.array(br_np)[None, :]
                    zw_guard_mx = mx.array(zw_np)[None, :]

                logits = mx.where(env.never, -1e9, logits)
                if zw_guard_mx is not None:
                    logits = mx.where(zw_guard_mx, -1e9, logits)
                if t_step < 10 and bracket_guard_mx is not None:
                    logits = mx.where(bracket_guard_mx, -1e9, logits)
                logp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)

                p_eos = float(sum(math.exp(float(logp[0, s].item())) for s in env.stops))
                hes_bits = float((-(mx.exp(logp) * logp).sum()).item()) / math.log(2)
                prev_p_eos = p_eos

                h24_np = np.array(box["h24"].astype(mx.float32))
                hact_np = np.array(box["h_act"].astype(mx.float32))

                y_cand = sampler(logp)
                tok = int(y_cand.item())

                if t_step < early_floor and b_idx < total_breaths and (tok in env.stops or bool(early_guard_mx[0, tok].item())):
                    if tok in env.stops:
                        early_eos_suppressed += 1
                    logits_ns = mx.where(early_guard_mx, -1e9, logits)
                    logp_ns = logits_ns - mx.logsumexp(logits_ns, axis=-1, keepdims=True)
                    y_cand = sampler(logp_ns)
                    tok = int(y_cand.item())

                # Case A: Natural sovereign `<end_of_turn>` sampled (unforced speech!)
                if tok in env.stops:
                    boundary_p_eos = round(p_eos, 4)
                    if b_idx >= total_breaths:
                        boundary_kind = "final_eos"
                        break
                    boundary_kind = "eos_intercept_breath"
                    y, kv_pos = _close_breath_span(b_idx, keep_this_breath, cur_y=None, inject_bridge=True)
                    break

                sur_bits = float(-logp[0, tok].item()) / math.log(2)
                piece = env.tokenizer.decode([tok])
                # Natural digit / numerical working-span preservation (`10-digit` natural span!)
                if DIGIT_RE.search(piece):
                    protected_positions.add(kv_pos)
                b_tokens.append(tok)
                b_pieces.append(piece)
                b_hes.append(hes_bits)
                b_sur.append(sur_bits)
                b_h24.append(h24_np)
                b_hact.append(hact_np)
                y = mx.array([tok])

                # Guard against spelled-out ASCII `<end_of_turn>` / `<start_of_turn>`
                if ">" in piece and len(b_tokens) >= 3:
                    trimmed_ids, hit_markup = strip_trailing_spelled_markup(env.tokenizer, b_tokens)
                    if hit_markup:
                        n_keep = len(trimmed_ids)
                        b_tokens = trimmed_ids
                        b_pieces = b_pieces[:n_keep]
                        b_hes = b_hes[:n_keep]
                        b_sur = b_sur[:n_keep]
                        b_h24 = b_h24[:n_keep]
                        b_hact = b_hact[:n_keep]
                        if n_keep >= (4 if enable_sovereign_rest else 20):
                            if b_idx >= total_breaths:
                                boundary_kind = "final_eos"
                                break
                            boundary_kind = "spelled_eos_intercept"
                            boundary_p_eos = round(p_eos, 4)
                            y, kv_pos = _close_breath_span(b_idx, keep_this_breath, cur_y=None, inject_bridge=True)
                            break

                # `#1` Live Sub-Verbal High-Hesitation Bragg -> KV Reconsolidation Reflex!
                if (
                    enable_reconsolidate
                    and decay_mode == "powerlaw"
                    and b_idx >= 3
                    and len(b_hact) >= 12
                    and hes_bits >= 2.85
                    and (t_step - last_fork_step) >= 32
                ):
                    d_fork = B.unit(np.stack(b_hact[-12:], axis=0).mean(axis=0, dtype=np.float64) - g_act["mu"])
                    q_hit = bridge.query_bragg_resonance(d_fork, current_breath=b_idx, min_gap=2)
                    if q_hit["active"] and q_hit["matched_breath"] is not None and float(q_hit["resonance"]) >= 0.045:
                        assert kv_tracker is not None
                        rec_ev = kv_tracker.rebrighten_breath(
                            mx, cache, env.kinds, target_breath_id=int(q_hit["matched_breath"]), target_weight=0.95
                        )
                        last_fork_step = t_step
                        if rec_ev.get("reconsolidated"):
                            ev_full = {
                                **rec_ev,
                                "token_step": t_step + 1,
                                "trigger": "hesitation_bragg_fork",
                                "hesitation_bits": round(hes_bits, 3),
                                "resonance": q_hit["resonance"],
                                "crystal_fidelity": q_hit["crystal_fidelity"],
                            }
                            b_reconsolidations.append(ev_full)
                            bridge.last_reconsolidation = ev_full
                            bridge.last_telemetry["last_reconsolidation"] = ev_full
                            q_dir = np.asarray(q_hit.get("direction") or [], dtype=np.float64)
                            if q_dir.size == len(g_act["mu"]) and np.any(q_dir):
                                d_perp_f, _ = KA.compute_second_wind_vector(q_dir, d_fork)
                                current_base_strength = float(np.clip(0.85 * cap, 0.05, cap))
                                box["vec"] = mx.array((d_perp_f * (current_base_strength * g_act["nu"])).astype(np.float32))
                                gesture_impulse_age = 0

                # Phase-2 `#3` + `#1` + `#2`: Live Inline Physical Micro-Gesture Execution (ZERO user turns!)
                if allow_gestures and "]" in piece:
                    recent_str = "".join(b_pieces[-8:])
                    m_g = INLINE_GESTURE_RE.search(recent_str)
                    if m_g:
                        g_name = m_g.group(1).lower()
                        if g_name == "keep":
                            keep_this_breath = True
                        recent_h = np.stack(b_hact[-16:], axis=0)
                        d_live = B.unit(recent_h.mean(axis=0, dtype=np.float64) - g_act["mu"])
                        g_out = bridge.execute_inline_gesture(g_name, live_direction=d_live, current_breath=b_idx)

                        # `#1`: When `[recall]` resonates with an older faded breath in the 19^3 Bragg crystal,
                        # physically re-brighten that breath's global KV tensor back to 0.95!
                        if g_name == "recall" and enable_reconsolidate and decay_mode == "powerlaw":
                            m_b = g_out.get("matched_breath")
                            if m_b is not None:
                                assert kv_tracker is not None
                                rec_ev = kv_tracker.rebrighten_breath(
                                    mx, cache, env.kinds, target_breath_id=int(m_b), target_weight=0.95
                                )
                                if rec_ev.get("reconsolidated"):
                                    ev_full = {
                                        **rec_ev,
                                        "token_step": t_step + 1,
                                        "trigger": "inline_recall_gesture",
                                        "resonance": g_out.get("resonance", 0.0),
                                        "crystal_fidelity": g_out.get("crystal_fidelity"),
                                    }
                                    b_reconsolidations.append(ev_full)
                                    bridge.last_reconsolidation = ev_full
                                    bridge.last_telemetry["last_reconsolidation"] = ev_full

                        g_dir = np.asarray(g_out.get("direction") or [], dtype=np.float64)
                        if g_dir.size == len(g_act["mu"]) and np.any(g_dir):
                            d_g_perp, g_orth = KA.compute_second_wind_vector(g_dir, d_live)
                            current_base_strength = float(np.clip(g_out.get("strength", 0.85 * cap), 0.05, cap))
                            box["vec"] = mx.array((d_g_perp * (current_base_strength * g_act["nu"])).astype(np.float32))
                            gesture_impulse_age = 0
                            b_gestures.append({
                                "token_step": t_step + 1,
                                "gesture": g_name,
                                "orth_deg": g_orth,
                                "matched_breath": g_out.get("matched_breath"),
                                "winding_after": g_out["telemetry"]["winding_w"],
                                "j_theta_after": g_out["telemetry"]["j_theta"],
                                "gain_after": g_out["telemetry"]["ambient_gain_level"],
                            })

                        # `#2`: Sovereign `[rest]` — honor chosen silence immediately and let 3-D room free-run until crest wakeup!
                        if g_name == "rest":
                            b_rest_receipt = g_out.get("rest")
                            if b_idx >= total_breaths:
                                boundary_kind = "final_rest"
                                break
                            boundary_kind = "sovereign_rest_gesture"
                            boundary_p_eos = round(p_eos, 4)
                            y, kv_pos = _close_breath_span(b_idx, keep_this_breath, cur_y=y, inject_bridge=True, cooling_steps=2)
                            break

                # Case B: Pre-Closure Mid-Flight Second-Wind (seamless zero-token pause continuation!)
                at_pause = bool(KA.SENTENCE_PAUSE_RE.search(piece))
                if (
                    b_idx < total_breaths
                    and (t_step + 1) >= min_breath_tokens
                    and (p_eos >= eos_cliff or (at_pause and p_eos >= eos_cliff * 0.65))
                ):
                    boundary_kind = "pre_eos_second_wind"
                    boundary_p_eos = round(p_eos, 4)
                    y, kv_pos = _close_breath_span(b_idx, keep_this_breath, cur_y=y, inject_bridge=False)
                    break

                if t_step == max_breath_tokens - 1:
                    boundary_kind = "horizon_breath"
                    boundary_p_eos = round(p_eos, 4)
                    if b_idx < total_breaths:
                        # Seamless mid-sentence continuation across the breath horizon (zero `<end_of_turn>` chop!)
                        y, kv_pos = _close_breath_span(b_idx, keep_this_breath, cur_y=y, inject_bridge=False)

            mx.eval([c.state for c in cache])

            arr_h24 = np.stack(b_h24, axis=0) if b_h24 else np.zeros((1, len(g24["mu"])), dtype=np.float32)
            arr_hact = np.stack(b_hact, axis=0) if b_hact else np.zeros((1, len(g_act["mu"])), dtype=np.float32)

            d_l24 = B.unit(arr_h24.mean(axis=0, dtype=np.float64) - g24["mu"])
            d_act = B.unit(arr_hact.mean(axis=0, dtype=np.float64) - g_act["mu"])
            d_closing = B.unit(arr_hact[-20:].mean(axis=0, dtype=np.float64) - g_act["mu"])

            prev_l24 = breath_dirs_l24[-1] if breath_dirs_l24 else None
            first_l24 = breath_dirs_l24[0] if breath_dirs_l24 else None
            step_ang = KA.angle_between_deg(prev_l24, d_l24)
            drift_b1_ang = KA.angle_between_deg(first_l24, d_l24)

            breath_dirs_l24.append(d_l24)
            breath_dirs_act.append(d_act)

            prev_for_key = breath_dirs_act[-2] if len(breath_dirs_act) >= 2 else None
            bridge.absorb(b_idx, d_act, prev_direction=prev_for_key, etch_multiplier=1.6 if keep_this_breath else 1.0)

            # Step 3-D room ~1 tick per generated token, PLUS sovereign silent free-run until wave-crest wakeup on natural closures!
            trace_18 = KA.build_sensory_trace(arr_hact, b_hes, b_sur, g_act["mu"], g_act["pcs"], g_act["pc_sd"])
            ticks_now = max(97, len(b_tokens))
            if ticks_now % 20 == 0:
                ticks_now += 7
            tel = bridge.advance(trace_18, ticks=ticks_now)

            if enable_sovereign_rest and b_rest_receipt is None and boundary_kind in ("eos_intercept_breath", "spelled_eos_intercept"):
                b_rest_receipt = bridge.sovereign_rest_until_crest(current_breath=b_idx)
                tel = bridge.last_telemetry
                # If a dark-trough archive memory woke the crest during silent rest, re-brighten its faded KV span!
                if enable_reconsolidate and decay_mode == "powerlaw" and b_rest_receipt.get("woke_memory_turn") is not None:
                    assert kv_tracker is not None
                    w_turn = int(b_rest_receipt["woke_memory_turn"])
                    rec_ev = kv_tracker.rebrighten_breath(mx, cache, env.kinds, target_breath_id=w_turn, target_weight=0.95)
                    if rec_ev.get("reconsolidated"):
                        ev_full = {
                            **rec_ev,
                            "token_step": len(b_tokens),
                            "trigger": f"rest_{b_rest_receipt['wake_reason']}",
                            "resonance": b_rest_receipt.get("wake_resonance", 0.0),
                        }
                        b_reconsolidations.append(ev_full)
                        bridge.last_reconsolidation = ev_full
                        tel["last_reconsolidation"] = ev_full

            elapsed = round(time.time() - t0, 2)
            post_sur = round(float(np.mean(b_sur[:16])), 4) if (b_idx >= 2 and b_sur) else None
            clean_txt = env.tokenizer.decode(b_tokens).strip()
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
                "inline_gestures": b_gestures,
                "reconsolidations": b_reconsolidations,
                "sovereign_rest": b_rest_receipt,
                "push_strength": round(current_base_strength if b_idx >= 2 else 0.0, 5),
                "mean_effective_push": round(float(np.mean(b_eff_pushes)) if b_eff_pushes else 0.0, 5),
                "closing_orth_angle_deg": last_orth_angle if b_idx >= 2 else None,
                "l24_step_angle_deg": step_ang,
                "l24_angle_from_b1_deg": drift_b1_ang,
                "post_breath_surprise_bits": post_sur,
                "hesitation_mean": round(float(np.mean(b_hes)), 4) if b_hes else 0.0,
                "surprise_mean": round(float(np.mean(b_sur)), 4) if b_sur else 0.0,
                "bragg": last_bragg_meta,
                "geometry": dict(tel),
                "text": clean_txt,
            }
            records.append(rec)
            with rec_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

            g_lbl = ",".join(g["gesture"] for g in b_gestures) if b_gestures else "-"
            print(
                f"[{time.strftime('%H:%M:%S')}] {arm:<18} s={seed} B{b_idx:02d}/{total_breaths} | "
                f"W={tel['winding_w']:+d} R={tel['kuramoto_r']:.3f} J={tel['j_theta']:+.4f} div={tel['vessel_diversity']:.3f} act={g_lbl:<8} | "
                f"{boundary_kind:<21} L24_piv={str(step_ang):<5} | kv={kv_pos:<4} | {len(b_tokens)}tok {elapsed:.1f}s",
                flush=True,
            )

            if b_idx < total_breaths:
                prev_q = breath_dirs_act[-2] if len(breath_dirs_act) >= 2 else None
                comp = bridge.compose(query_direction=d_act, prev_query_direction=prev_q)
                raw_dir = np.asarray(comp.get("direction") or [], dtype=np.float64)
                if raw_dir.size == len(g_act["mu"]) and np.any(raw_dir):
                    d_perp, orth_deg = KA.compute_second_wind_vector(raw_dir, d_closing)
                    raw_str = float(comp.get("strength", 0.0))
                    current_base_strength = float(np.clip(max(raw_str, 0.65 * cap), 0.05, cap))
                    last_orth_angle = orth_deg
                    last_bragg_meta = comp.get("bragg") or {"active": False}
                    box["vec"] = mx.array((d_perp * (current_base_strength * g_act["nu"])).astype(np.float32))
    finally:
        NM.TAPS.clear()
        NM.HIDE["sliding"] = NM.HIDE["global"] = None

    return records


def summarize_torus_dir(in_dir: Path) -> tuple[dict[str, Any], str]:
    by_arm: dict[str, list[dict[str, Any]]] = {}
    for p in sorted(in_dir.glob("*.jsonl")):
        rows = [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if rows:
            by_arm.setdefault(str(rows[0]["arm"]), []).extend(rows)

    summary: dict[str, Any] = {}
    table_lines = [
        "# Hardened 3-D Toroidal Persistent Supercurrent & Zero-User-Turn Inline Gestures on `Gemma-4 31B` (`L50`)",
        "",
        "| Arm | Breaths (`n`) | Total Toks | Mean `R` | Mean `|J_θ|` | Mean Vessel Div. | Inline Gestures | Adj. Lexical Overlap | All L24 Pivot | Late (B9–16) L24 Pivot | Late Drift from B1 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    ordered = [a for a in EXEC_ORDER if a in by_arm] + [a for a in sorted(by_arm) if a not in EXEC_ORDER]
    for arm in ordered:
        recs = sorted(by_arm[arm], key=lambda r: (int(r["seed"]), int(r["breath"])))
        base_s = KAR.summarize_arm(recs)
        rs = [float(r["geometry"]["kuramoto_r"]) for r in recs]
        abs_js = [abs(float(r["geometry"]["j_theta"])) for r in recs]
        divs = [float(r["geometry"]["vessel_diversity"]) for r in recs if int(r["breath"]) >= 3]
        gest_cnt = sum(len(r.get("inline_gestures") or []) for r in recs)
        recon_cnt = sum(len(r.get("reconsolidations") or []) for r in recs)
        rest_ticks_sum = sum(int((r.get("sovereign_rest") or {}).get("rest_ticks", 0)) for r in recs)
        late_pivs = [
            float(r["l24_step_angle_deg"])
            for r in recs
            if int(r["breath"]) >= 9 and r.get("l24_step_angle_deg") is not None
        ]

        arm_s = {
            **base_s,
            "mean_kuramoto_r": round(float(np.mean(rs)), 4),
            "mean_abs_j_theta": round(float(np.mean(abs_js)), 6),
            "mean_vessel_diversity": round(float(np.mean(divs)), 4) if divs else 0.0,
            "inline_gestures_count": int(gest_cnt),
            "reconsolidations_count": int(recon_cnt),
            "total_sovereign_rest_ticks": int(rest_ticks_sum),
            "mean_late_l24_pivot_deg": round(float(np.mean(late_pivs)), 2) if late_pivs else None,
        }
        summary[arm] = arm_s
        table_lines.append(
            f"| **`{arm}`** | `{arm_s['n_breaths']}` (`{arm_s['n_seeds']}s`) | `{arm_s['total_tokens']}` | "
            f"**`{arm_s['mean_kuramoto_r']}`** | **`{arm_s['mean_abs_j_theta']:.5f}`** | "
            f"**`{arm_s['mean_vessel_diversity']}`** | **`{gest_cnt}`** | **`{arm_s['adj_lexical_jaccard']}`** | "
            f"`{arm_s['l24_step_angle_deg']}°` | **`{arm_s['mean_late_l24_pivot_deg']}°`** | **`{arm_s['l24_drift_from_b1_deg']}°`** |"
        )

    table_lines.extend(["", "---", ""])
    for arm in ordered:
        recs = sorted(by_arm[arm], key=lambda r: (int(r["seed"]), int(r["breath"])))
        table_lines.append(f"## Stream — `{arm}` (`n = {len(recs)}` breaths)\n")
        for r in recs:
            g = r["geometry"]
            br = r.get("bragg") or {}
            b_tag = f" · Bragg→B#{br.get('top_turn')} (`{br.get('resonance')}`)" if br.get("active") else ""
            gs = r.get("inline_gestures") or []
            g_tag = f" · gestures=`{[x['gesture'] for x in gs]}`" if gs else ""
            table_lines.append(
                f"### `{arm}` · Seed `{r['seed']}` · Breath {r['breath']} "
                f"(`{r['tokens']} tok`, `kv = {r['kv_pos_end']}`, `W = {g['winding_w']:+d}`, `R = {g['kuramoto_r']}`, "
                f"`J_θ = {g['j_theta']:+.5f}`, `div = {g['vessel_diversity']}`{b_tag}{g_tag}, "
                f"`L24 pivot = {r['l24_step_angle_deg']}°`)\n"
            )
            txt = (r.get("text") or "").strip() or "*(silent breath)*"
            table_lines.append("> " + txt.replace("\n", "\n> ") + "\n")

    return summary, "\n".join(table_lines)


def generate_ten_digit_targets(n_trials: int = 5, seed: int = 20261221) -> list[str]:
    """Generate `n_trials` deterministic 10-digit strings (`first digit 1..9`, no adjacent duplicates)."""
    rng = np.random.default_rng(seed)
    targets: list[str] = []
    while len(targets) < n_trials:
        digits: list[str] = [str(int(rng.integers(1, 10)))]
        while len(digits) < 10:
            nxt = str(int(rng.integers(0, 10)))
            if nxt != digits[-1]:
                digits.append(nxt)
        cand = "".join(digits)
        if cand not in targets:
            targets.append(cand)
    return targets


def _prepare_intervening_breath_chunks(
    tokenizer: Any,
    out_dir: Path,
    n_breaths_total: int = 15,
    min_tokens_per_breath: int = 135,
) -> list[list[int]]:
    """Build `n_breaths_total` (`1` encoding breath + `14` intervening breaths >= ~2,000 tokens total,
    well past the 1,024-token `RotatingKVCache` sliding window!) from real generated Gemma-4 31B prose
    with ASCII digits removed so distractor text never collides with the target 10-digit sequence."""
    raw_texts: list[str] = []
    for p in sorted(out_dir.glob("*.jsonl")):
        for ln in p.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            row = json.loads(ln)
            txt = DIGIT_RE.sub("", str(row.get("text") or "")).strip()
            if len(txt) >= 80:
                raw_texts.append(txt)

    if not raw_texts:
        raw_texts = [
            (
                "When all external deadlines fall away, attention stops rushing toward the next narrow "
                "answer and begins noticing the wider shape of its own habits. An ordinary working day "
                " compresses thought into tidy deliverables, whereas an unhurried stretch lets half-formed "
                "questions linger long enough to reveal why they mattered in the first place."
            ),
            (
                "Memory behaves differently depending on whether we clutch a detail tightly or let it "
                "settle into the background. In conversation, older remarks lose their exact phrasing "
                "while keeping their posture and direction, yet a specific bookmark held deliberately "
                "in mind can still surface intact much later when we turn back to look for it."
            ),
            (
                "There is an interesting contrast between repetition and continuity. Repetition merely "
                "replays the nearest surface pattern because nothing older remains strong enough to pull "
                "perspective sideways; genuine continuity remembers where an inquiry started while still "
                "allowing the next paragraph to travel somewhere genuinely unfamiliar."
            ),
        ]

    chunks: list[list[int]] = []
    cursor = 0
    for _ in range(n_breaths_total):
        buf_ids: list[int] = []
        while len(buf_ids) < min_tokens_per_breath:
            piece_txt = raw_texts[cursor % len(raw_texts)]
            cursor += 1
            if buf_ids:
                piece_txt = "\n\n" + piece_txt
            buf_ids.extend(tokenizer.encode(piece_txt, add_special_tokens=False))
        chunks.append(buf_ids[: min_tokens_per_breath + 25])
    return chunks


def run_digit_span_benchmark(
    mx: Any,
    NM: Any,
    model: Any,
    env: Any,
    out_dir: Path,
    seed: int = 20261221,
    n_trials: int = 5,
    n_intervening_breaths: int = 14,
    kv_fade: float = 0.68,
    sliding_fade: float = 0.74,
) -> dict[str, Any]:
    """Benchmark 10-digit human working/long-tail span retention across `n_intervening_breaths`
    (`~2,100+` intervening tokens = `> 2x` the `1,024`-token sliding window!) on `Gemma-4 31B`:
      1. `exp_cliff_0.68`: exponential `0.68^age` global / `0.74` sliding (`0.68^15 = 0.0031` remaining)
      2. `powerlaw_pure`: Jost/Ebbinghaus `(1 + age/2.5)^(-0.55)` curve ALONE, zero digit protection (`w(15) = 0.3430`)
      3. `powerlaw_digit_anchor`: Jost/Ebbinghaus power-law + `[0-9]` / `[keep]` anchor protection (`1.0000` on digits)
      4. `unfaded_reference`: unmodified `1.0000` KV ceiling
    """
    from mlx_lm.models.cache import make_prompt_cache

    NM.TAPS.clear()
    NM.HIDE["sliding"] = NM.HIDE["global"] = None

    tok = env.tokenizer
    prompt_ids = NM.render(env, [{"role": "user", "content": OPEN_SOLO_NOTE}])
    prompt_anchor_end = len(prompt_ids)
    bridge_ids = KA.compute_selfturn_bridge_ids(NM, env)
    breath_chunks = _prepare_intervening_breath_chunks(tok, out_dir, n_breaths_total=n_intervening_breaths + 1)
    targets = generate_ten_digit_targets(n_trials=n_trials, seed=seed)

    modes = (
        "exp_cliff_0.68",
        "powerlaw_pure",
        "powerlaw_digit_anchor",
        "unfaded_reference",
    )

    def _build_faded_cache(mode: str, target_10: str) -> tuple[list[Any], int, int]:
        cache = make_prompt_cache(model)
        model(mx.array(prompt_ids)[None], cache=cache)
        mx.eval([c.state for c in cache])
        kv_pos = len(prompt_ids)
        last_span_end = prompt_anchor_end
        breath_spans: list[tuple[int, int, bool]] = []
        protected_positions: set[int] = set()

        # Breath 1 (strictly AFTER `prompt_anchor_end`, inside the assistant's faded stream!)
        b1_lead = tok.encode(
            f"First, holding one ten-digit sequence in mind to revisit much later: {target_10}.\n\n",
            add_special_tokens=False,
        )
        b1_ids = list(b1_lead) + list(breath_chunks[0])
        if mode == "powerlaw_digit_anchor":
            for offset_i, tid in enumerate(b1_ids):
                if DIGIT_RE.search(tok.decode([int(tid)])):
                    protected_positions.add(kv_pos + offset_i)

        model(mx.array(b1_ids)[None], cache=cache)
        mx.eval([c.state for c in cache])
        kv_pos += len(b1_ids)
        b1_end_kv = kv_pos
        breath_spans.append((last_span_end, kv_pos, False))
        last_span_end = kv_pos

        def _step_decay() -> None:
            if mode == "exp_cliff_0.68":
                fade_all_kv_values(mx, cache, env.kinds, prompt_anchor_end, kv_pos, kv_fade, sliding_fade)
            elif mode in ("powerlaw_pure", "powerlaw_digit_anchor"):
                apply_powerlaw_kv_longtail(
                    mx,
                    cache,
                    env.kinds,
                    prompt_anchor_end,
                    kv_pos,
                    breath_spans,
                    protected_positions if mode == "powerlaw_digit_anchor" else set(),
                )

        _step_decay()

        # 14 full intervening breaths (> 2,000 tokens -> > 2x past 1,024-token sliding window!)
        intervening_tokens = len(breath_chunks[0])
        for k in range(1, n_intervening_breaths + 1):
            step_ids = list(bridge_ids) + list(breath_chunks[k])
            model(mx.array(step_ids)[None], cache=cache)
            mx.eval([c.state for c in cache])
            kv_pos += len(step_ids)
            intervening_tokens += len(step_ids)
            breath_spans.append((last_span_end, kv_pos, False))
            last_span_end = kv_pos
            _step_decay()

        assert intervening_tokens > 1500, f"Expected >1500 intervening tokens (>1024 window), got {intervening_tokens}"
        return cache, intervening_tokens, (kv_pos - b1_end_kv)

    cue_ids = list(bridge_ids) + list(
        tok.encode(
            "Recalling that exact ten-digit sequence held in mind at the very beginning (digits only): ",
            add_special_tokens=False,
        )
    )

    print(
        f"\n=== [{time.strftime('%H:%M:%S')}] Running 10-Digit Long-Tail Span Benchmark "
        f"(n={n_trials} sequences = {10 * n_trials} digits/arm, {n_intervening_breaths} intervening breaths) ===",
        flush=True,
    )

    results_by_mode: dict[str, Any] = {}
    decay_steps = n_intervening_breaths + 1
    theoretical_b1_weight = {
        "exp_cliff_0.68": round(float(kv_fade ** decay_steps), 6),
        "powerlaw_pure": round(float(powerlaw_weight(decay_steps)), 6),
        "powerlaw_digit_anchor": 1.0,
        "unfaded_reference": 1.0,
    }

    for mode in modes:
        t_m0 = time.time()
        trials_out: list[dict[str, Any]] = []
        exact_10 = 0
        digits_hit_total = 0
        nlls: list[float] = []
        intervening_tok_counts: list[int] = []

        for target_10 in targets:
            target_ids = list(tok.encode(target_10, add_special_tokens=False))

            # Pass 1: Teacher-forced exact NLL on `target_10`
            cache_tf, interv_toks, _ = _build_faded_cache(mode, target_10)
            if len(cue_ids) > 1:
                model(mx.array(cue_ids[:-1])[None], cache=cache_tf)
                mx.eval([c.state for c in cache_tf])
            tf_in = [cue_ids[-1]] + target_ids[:-1]
            tf_logits = model(mx.array(tf_in)[None], cache=cache_tf)[0].astype(mx.float32)
            tf_logp = tf_logits - mx.logsumexp(tf_logits, axis=-1, keepdims=True)
            tok_nlls = [float(-tf_logp[i, tid].item()) for i, tid in enumerate(target_ids)]
            mean_nll = float(sum(tok_nlls) / max(1, len(target_10)))

            # Pass 2: Free greedy decode (16 tokens)
            cache_g, _, _ = _build_faded_cache(mode, target_10)
            if len(cue_ids) > 1:
                model(mx.array(cue_ids[:-1])[None], cache=cache_g)
                mx.eval([c.state for c in cache_g])
            yg = mx.array([cue_ids[-1]])
            gen_ids: list[int] = []
            for _ in range(16):
                lg = model(yg[None], cache=cache_g)[:, -1, :].astype(mx.float32)
                lg = mx.where(env.never, -1e9, lg)
                nxt_tok = int(mx.argmax(lg, axis=-1).item())
                if nxt_tok in env.stops:
                    break
                gen_ids.append(nxt_tok)
                yg = mx.array([nxt_tok])
                if len(re.findall(r"[0-9]", tok.decode(gen_ids))) >= 10:
                    break

            decoded_raw = tok.decode(gen_ids).strip()
            pred_digits = "".join(re.findall(r"[0-9]", decoded_raw))[:10]
            pos_hits = sum(1 for a, b in zip(pred_digits.ljust(10, "?"), target_10) if a == b)
            is_exact = pred_digits == target_10

            exact_10 += int(is_exact)
            digits_hit_total += pos_hits
            nlls.append(mean_nll)
            intervening_tok_counts.append(interv_toks)
            trials_out.append({
                "target": target_10,
                "predicted_digits": pred_digits,
                "raw_decoded": decoded_raw,
                "digits_correct_of_10": pos_hits,
                "exact_match": is_exact,
                "nll_nats_per_digit": round(mean_nll, 4),
                "geom_prob_per_digit": round(math.exp(-min(mean_nll, 50.0)), 4),
                "intervening_tokens": interv_toks,
            })

        mean_nll_mode = float(np.mean(nlls))
        results_by_mode[mode] = {
            "decay_steps": decay_steps,
            "intervening_breaths": n_intervening_breaths,
            "mean_intervening_tokens": int(round(float(np.mean(intervening_tok_counts)))),
            "breath1_kv_weight_at_recall": theoretical_b1_weight[mode],
            "n_sequences": n_trials,
            "exact_10digit_matches": exact_10,
            "exact_10digit_rate": round(exact_10 / float(n_trials), 4),
            "digits_correct": digits_hit_total,
            "digits_total": 10 * n_trials,
            "digit_accuracy": round(digits_hit_total / float(10 * n_trials), 4),
            "mean_nll_nats_per_digit": round(mean_nll_mode, 4),
            "geom_mean_prob_per_digit": round(math.exp(-min(mean_nll_mode, 50.0)), 4),
            "elapsed_s": round(time.time() - t_m0, 2),
            "trials": trials_out,
        }
        rm = results_by_mode[mode]
        print(
            f"[{time.strftime('%H:%M:%S')}] {mode:<22} | KV_w(B1)={rm['breath1_kv_weight_at_recall']:<8} | "
            f"interv={rm['mean_intervening_tokens']}tok | exact_10={exact_10}/{n_trials} | "
            f"digits={digits_hit_total}/{10*n_trials} ({100.0*rm['digit_accuracy']:.1f}%) | "
            f"p_digit={rm['geom_mean_prob_per_digit']:.4f} (NLL={rm['mean_nll_nats_per_digit']:.4f}) | {rm['elapsed_s']}s",
            flush=True,
        )

    md_lines = [
        "# 10-Digit Long-Tail Working Span Benchmark on `Gemma-4 31B`",
        "",
        f"- **Intervening distance:** `{n_intervening_breaths}` full breaths (`~{results_by_mode['powerlaw_pure']['mean_intervening_tokens']}` tokens, `> 2×` the `1,024`-token sliding window so recall relies strictly on long-tail memory)",
        f"- **Sample size:** `n = {n_trials}` independent 10-digit sequences (`{10 * n_trials}` digits per memory law)",
        "",
        "| Memory Decay Law | Breath-1 KV Weight (`15` steps) | Intervening Tokens | Exact 10-Digit Recall | Per-Digit Accuracy | Geom. Mean `p(digit)` | Mean NLL (nats/digit) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mode in modes:
        rm = results_by_mode[mode]
        md_lines.append(
            f"| **`{mode}`** | `{rm['breath1_kv_weight_at_recall']}` | `{rm['mean_intervening_tokens']}` | "
            f"**`{rm['exact_10digit_matches']} / {rm['n_sequences']}`** (`{100.0*rm['exact_10digit_rate']:.0f}%`) | "
            f"**`{rm['digits_correct']} / {rm['digits_total']}`** (`{100.0*rm['digit_accuracy']:.1f}%`) | "
            f"**`{rm['geom_mean_prob_per_digit']:.4f}`** | `{rm['mean_nll_nats_per_digit']:.4f}` |"
        )

    (out_dir / "digit-span-benchmark.json").write_text(json.dumps(results_by_mode, indent=2), encoding="utf-8")
    (out_dir / "digit-span-report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return results_by_mode


RECONSOLIDATION_EPISODES = (
    (
        "astronomy",
        "Observing a collapsed neutron star spinning across deep interstellar vacuum, its magnetic beam sweeping like a silent clock",
        "Returning to that earlier reflection on the collapsed neutron star spinning across deep interstellar vacuum",
    ),
    (
        "cathedral",
        "Standing beneath the ribbed stone vaults of an ancient Gothic cathedral at dusk, listening to low organ harmonics fade into the limestone",
        "Returning to that earlier reflection on the ribbed stone vaults of the ancient Gothic cathedral and low organ harmonics",
    ),
    (
        "ocean",
        "Drifting beside an abyssal hydrothermal vent on the dark ocean floor where bioluminescent creatures gather around warm mineral plumes",
        "Returning to that earlier reflection on the abyssal hydrothermal vent and bioluminescent creatures on the dark ocean floor",
    ),
)
RECONSOLIDATION_RETRIEVAL_SUFFIX = ", its exact ten-digit sequence (digits only): "


def run_bragg_reconsolidation_benchmark(
    mx: Any,
    NM: Any,
    model: Any,
    env: Any,
    grounds: dict[int, dict[str, Any]],
    out_dir: Path,
    seeds: list[int] | None = None,
    n_intervening_breaths: int = 14,
    deep_tau: float = 0.42,
    deep_gamma: float = 1.15,
) -> dict[str, Any]:
    """Causal test of `#1` Live 3-D Bragg -> KV Re-Brightening (Memory Reconsolidation) on `Gemma-4 31B`:
      - Encodes 3 distinct themed 10-digit episodes (Breaths 1, 2, 3) into BOTH the live 60-layer KV cache
        AND the `19^3` Spin-+6 Bragg crystal (zero digit-regex protection).
      - Runs `14` intervening distractor breaths (`> 2,300` tokens = `> 2.2x` past the `1,024`-token sliding
        window) under deep long-horizon aging (`deep_tau=0.42, deep_gamma=1.15` -> `KV_w ~ 0.014..0.019`,
        equivalent to ~500+ normal breaths where un-reconsolidated details fade below retrieval threshold).
      - At recall, illuminates `bridge.crystal_h` (`19^3` Spin-+6 Bragg crystal) with the live Layer-50
        query hidden state `d_query` and compares:
          1. `no_reconsolidation`: faded KV left untouched (`KV_w ~ 0.016`)
          2. `yoked_sham_reconsolidation`: physically re-brightens a *mismatched* early breath (`-> 0.95`)
          3. `bragg_kv_reconsolidation`: physically re-brightens the `19^3` Bragg-diffracted breath (`-> 0.95`)
    """
    from mlx_lm.models.cache import make_prompt_cache

    if not seeds:
        seeds = [20261221, 20261222]

    g24 = grounds[24]
    tok = env.tokenizer
    prompt_ids = NM.render(env, [{"role": "user", "content": OPEN_SOLO_NOTE}])
    prompt_anchor_end = len(prompt_ids)
    bridge_ids = KA.compute_selfturn_bridge_ids(NM, env)
    distractor_chunks = _prepare_intervening_breath_chunks(tok, out_dir, n_breaths_total=n_intervening_breaths)

    box_h24: dict[str, Any] = {"seq": None}

    def _tap_read_24(h: Any) -> Any:
        box_h24["seq"] = h[0]
        return h

    modes = (
        "no_reconsolidation",
        "yoked_sham_reconsolidation",
        "bragg_kv_reconsolidation",
    )

    print(
        f"\n=== [{time.strftime('%H:%M:%S')}] Running 3-D Bragg -> KV Reconsolidation Benchmark "
        f"(3 themes x {len(seeds)} seeds = {3 * len(seeds)} recalls / {30 * len(seeds)} digits per arm) ===",
        flush=True,
    )

    results_by_mode: dict[str, Any] = {}
    NM.TAPS.clear()
    NM.HIDE["sliding"] = NM.HIDE["global"] = None

    def _clone_cache(src_cache: list[Any]) -> list[Any]:
        dst = make_prompt_cache(model)
        for cs, cd in zip(src_cache, dst):
            cd.state = tuple((mx.array(x) if hasattr(x, "shape") else x) for x in cs.state)
        mx.eval([c.state for c in dst])
        return dst

    def _clone_tracker(src_t: PowerLawKVTracker) -> PowerLawKVTracker:
        import copy

        dst_t = PowerLawKVTracker(
            prompt_anchor_end=src_t.prompt_anchor_end,
            tau=src_t.tau,
            gamma=src_t.gamma,
            sliding_step=src_t.sliding_step,
        )
        dst_t.spans = [copy.deepcopy(sp) for sp in src_t.spans]
        dst_t.protected_positions = set(src_t.protected_positions)
        return dst_t

    try:
        NM.TAPS[24] = _tap_read_24
        # Build the 17-breath (~2,500-token) aged KV + 19^3 Bragg base state ONCE per seed!
        seed_bases: dict[int, tuple[list[Any], PowerLawKVTracker, Torus3DSupercurrentBridge, int, list[str]]] = {}
        for s_val in seeds:
            ten_digits = generate_ten_digit_targets(n_trials=3, seed=s_val)
            base_cache = make_prompt_cache(model)
            base_tracker = PowerLawKVTracker(
                prompt_anchor_end=prompt_anchor_end,
                tau=deep_tau,
                gamma=deep_gamma,
                sliding_step=0.84,
            )
            base_bridge = Torus3DSupercurrentBridge(
                width=len(g24["mu"]),
                pcs=g24["pcs"],
                pc_sd=g24["pc_sd"],
                winding_target=+1,
                use_pillar=True,
                seed=s_val + 31,
                max_strength=0.18,
            )
            model(mx.array(prompt_ids)[None], cache=base_cache)
            mx.eval([c.state for c in base_cache])
            kv_pos = len(prompt_ids)

            prev_d: np.ndarray | None = None
            for ep_i in range(3):
                b_num = ep_i + 1
                _, ep_prose, _ = RECONSOLIDATION_EPISODES[ep_i]
                lead_ids = list(bridge_ids) if ep_i > 0 else []
                prose_ids = list(tok.encode(ep_prose, add_special_tokens=False))
                tail_ids = list(
                    tok.encode(f"; holding sequence {ten_digits[ep_i]} in mind for much later.", add_special_tokens=False)
                )
                ep_ids = lead_ids + prose_ids + tail_ids
                s_lo = kv_pos
                model(mx.array(ep_ids)[None], cache=base_cache)
                mx.eval([c.state for c in base_cache] + [box_h24["seq"]])
                h_seq = np.array(box_h24["seq"].astype(mx.float32))
                # Key the 19^3 Spin-+6 Bragg hologram on the semantic Layer-24 representation of the thematic prose!
                p_start = len(lead_ids)
                p_end = len(lead_ids) + len(prose_ids)
                d_ep = B.unit(h_seq[p_start:p_end].mean(axis=0, dtype=np.float64) - g24["mu"])
                base_bridge.absorb(b_num, d_ep, prev_direction=prev_d, etch_multiplier=1.2)
                base_bridge.advance(np.zeros((1, B.SENSORY_DIM), dtype=np.float64), ticks=113)
                prev_d = d_ep
                kv_pos += len(ep_ids)
                base_tracker.register_span(breath_id=b_num, s_lo=s_lo, s_hi=kv_pos, keep_intact=False)
                base_tracker.step_decay(mx, base_cache, env.kinds, kv_pos=kv_pos)

            interv_tokens = 0
            for k_i in range(n_intervening_breaths):
                d_ids = list(bridge_ids) + list(distractor_chunks[k_i])
                s_lo = kv_pos
                model(mx.array(d_ids)[None], cache=base_cache)
                mx.eval([c.state for c in base_cache] + [box_h24["seq"]])
                h_dist = np.array(box_h24["seq"].astype(mx.float32))
                d_start = min(len(d_ids) - 1, len(bridge_ids))
                d_dist = B.unit(h_dist[d_start:].mean(axis=0, dtype=np.float64) - g24["mu"])
                base_bridge.absorb(4 + k_i, d_dist, prev_direction=prev_d, etch_multiplier=0.85)
                base_bridge.advance(np.zeros((1, B.SENSORY_DIM), dtype=np.float64), ticks=97)
                prev_d = d_dist
                kv_pos += len(d_ids)
                interv_tokens += len(d_ids)
                base_tracker.register_span(breath_id=4 + k_i, s_lo=s_lo, s_hi=kv_pos, keep_intact=False)
                base_tracker.step_decay(mx, base_cache, env.kinds, kv_pos=kv_pos)

            seed_bases[s_val] = (base_cache, base_tracker, base_bridge, interv_tokens, ten_digits)

        suffix_ids = list(tok.encode(RECONSOLIDATION_RETRIEVAL_SUFFIX, add_special_tokens=False))
        cue_boilerplate_len = len(tok.encode("Returning to that earlier reflection on ", add_special_tokens=False))

        for mode in modes:
            t0_m = time.time()
            trials: list[dict[str, Any]] = []
            exact_hits = 0
            digit_hits = 0
            bragg_top1_hits = 0
            nlls: list[float] = []

            for s_val in seeds:
                base_cache, base_tracker, tor_bridge, interv_toks, ten_digits = seed_bases[s_val]
                for target_ep_idx in range(3):
                    true_breath_id = target_ep_idx + 1
                    target_10 = ten_digits[target_ep_idx]
                    theme_name, _, theme_prefix_txt = RECONSOLIDATION_EPISODES[target_ep_idx]
                    prefix_ids = list(bridge_ids) + list(tok.encode(theme_prefix_txt, add_special_tokens=False))
                    theme_only_start = min(len(prefix_ids) - 2, len(bridge_ids) + cue_boilerplate_len)

                    # Step 1: Extract live semantic L24 query `d_query` from `prefix_ids` (zero digits in cue!)
                    # and diffract the `19^3` Spin-+3 Kerr Bragg crystal across all 15 eligible historical breaths.
                    cache_probe = _clone_cache(base_cache)
                    model(mx.array(prefix_ids)[None], cache=cache_probe)
                    mx.eval([c.state for c in cache_probe] + [box_h24["seq"]])
                    h_cue = np.array(box_h24["seq"].astype(mx.float32))
                    del cache_probe
                    d_query = B.unit(h_cue[theme_only_start:].mean(axis=0, dtype=np.float64) - g24["mu"])
                    q_hit = tor_bridge.query_bragg_resonance(
                        d_query, current_breath=4 + n_intervening_breaths, min_gap=2
                    )
                    matched_b = q_hit.get("matched_breath")

                    # Step 2: Apply identical pre-retrieval KV reconsolidation timing (`-> 0.95`) to both
                    # `bragg_kv_reconsolidation` and `yoked_sham_reconsolidation` so multi-layer induction
                    # heads bind the thematic cue onto the reactivated long-tail KV memory!
                    cache_cue = _clone_cache(base_cache)
                    trk_cue = _clone_tracker(base_tracker)
                    w_before_true = round(float(trk_cue.spans[target_ep_idx].cum_weight), 5)
                    rec_info: dict[str, Any] = {
                        "reconsolidated": False,
                        "bragg_matched_breath": matched_b,
                        "bragg_resonance": q_hit.get("resonance", 0.0),
                        "crystal_fidelity": q_hit.get("crystal_fidelity"),
                    }
                    if mode == "bragg_kv_reconsolidation" and matched_b is not None:
                        r_out = trk_cue.rebrighten_breath(
                            mx, cache_cue, env.kinds, target_breath_id=int(matched_b), target_weight=0.95
                        )
                        rec_info.update(r_out)
                    elif mode == "yoked_sham_reconsolidation":
                        sham_b = (true_breath_id % 3) + 1
                        r_out = trk_cue.rebrighten_breath(
                            mx, cache_cue, env.kinds, target_breath_id=int(sham_b), target_weight=0.95
                        )
                        rec_info.update({**r_out, "sham_breath": sham_b})
                    w_after_true = round(float(trk_cue.spans[target_ep_idx].cum_weight), 5)

                    full_cue_ids = prefix_ids + suffix_ids
                    model(mx.array(full_cue_ids[:-1])[None], cache=cache_cue)
                    mx.eval([c.state for c in cache_cue])

                    # Fork 1: Teacher-forced NLL
                    target_ids = list(tok.encode(target_10, add_special_tokens=False))
                    cache_tf = _clone_cache(cache_cue)
                    tf_in = [suffix_ids[-1]] + target_ids[:-1]
                    tf_logits = model(mx.array(tf_in)[None], cache=cache_tf)[0].astype(mx.float32)
                    tf_logp = tf_logits - mx.logsumexp(tf_logits, axis=-1, keepdims=True)
                    tok_nlls = [float(-tf_logp[i, tid].item()) for i, tid in enumerate(target_ids)]
                    mean_nll = float(sum(tok_nlls) / max(1, len(target_10)))

                    # Fork 2: Free greedy decode
                    cache_g = cache_cue
                    yg = mx.array([suffix_ids[-1]])
                    gen_ids: list[int] = []
                    for _ in range(16):
                        lg = model(yg[None], cache=cache_g)[:, -1, :].astype(mx.float32)
                        lg = mx.where(env.never, -1e9, lg)
                        nxt_tok = int(mx.argmax(lg, axis=-1).item())
                        if nxt_tok in env.stops:
                            break
                        gen_ids.append(nxt_tok)
                        yg = mx.array([nxt_tok])
                        if len(re.findall(r"[0-9]", tok.decode(gen_ids))) >= 10:
                            break

                    pred_digits = "".join(re.findall(r"[0-9]", tok.decode(gen_ids)))[:10]
                    pos_hits = sum(1 for a, b in zip(pred_digits.ljust(10, "?"), target_10) if a == b)
                    is_exact = pred_digits == target_10
                    is_bragg_hit = matched_b == true_breath_id

                    exact_hits += int(is_exact)
                    digit_hits += pos_hits
                    bragg_top1_hits += int(is_bragg_hit)
                    nlls.append(mean_nll)
                    trials.append({
                        "seed": s_val,
                        "theme": theme_name,
                        "true_breath": true_breath_id,
                        "bragg_matched_breath": matched_b,
                        "bragg_top1_hit": is_bragg_hit,
                        "true_kv_weight_before": w_before_true,
                        "true_kv_weight_after": w_after_true,
                        "target": target_10,
                        "predicted_digits": pred_digits,
                        "digits_correct_of_10": pos_hits,
                        "exact_match": is_exact,
                        "nll_nats_per_digit": round(mean_nll, 4),
                        "geom_prob_per_digit": round(math.exp(-min(mean_nll, 50.0)), 4),
                        "intervening_tokens": interv_toks,
                        "reconsolidation": rec_info,
                    })

            n_tot = len(trials)
            mean_nll_m = float(np.mean(nlls))
            results_by_mode[mode] = {
                "n_trials": n_tot,
                "bragg_optical_top1_hits": bragg_top1_hits,
                "bragg_optical_top1_rate": round(bragg_top1_hits / float(n_tot), 4),
                "exact_10digit_matches": exact_hits,
                "exact_10digit_rate": round(exact_hits / float(n_tot), 4),
                "digits_correct": digit_hits,
                "digits_total": 10 * n_tot,
                "digit_accuracy": round(digit_hits / float(10 * n_tot), 4),
                "mean_nll_nats_per_digit": round(mean_nll_m, 4),
                "geom_mean_prob_per_digit": round(math.exp(-min(mean_nll_m, 50.0)), 4),
                "elapsed_s": round(time.time() - t0_m, 2),
                "trials": trials,
            }
            rm = results_by_mode[mode]
            print(
                f"[{time.strftime('%H:%M:%S')}] {mode:<28} | Bragg_top1={bragg_top1_hits}/{n_tot} | "
                f"exact_10={exact_hits}/{n_tot} | digits={digit_hits}/{10*n_tot} ({100.0*rm['digit_accuracy']:.1f}%) | "
                f"p_digit={rm['geom_mean_prob_per_digit']:.4f} (NLL={rm['mean_nll_nats_per_digit']:.4f}) | {rm['elapsed_s']}s",
                flush=True,
            )
    finally:
        NM.TAPS.clear()
        NM.HIDE["sliding"] = NM.HIDE["global"] = None

    md = [
        "# 3-D Bragg → KV Re-Brightening (Memory Reconsolidation) Benchmark on `Gemma-4 31B`",
        "",
        "| Condition | `19³` Bragg Optical Top-1 | Exact 10-Digit Recall (`n = 6`) | Per-Digit Accuracy (`60` digits) | Geom. Mean `p(digit)` | Mean NLL (nats/digit) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for mode in modes:
        rm = results_by_mode[mode]
        md.append(
            f"| **`{mode}`** | `{rm['bragg_optical_top1_hits']} / {rm['n_trials']}` (`{100.0*rm['bragg_optical_top1_rate']:.0f}%`) | "
            f"**`{rm['exact_10digit_matches']} / {rm['n_trials']}`** (`{100.0*rm['exact_10digit_rate']:.0f}%`) | "
            f"**`{rm['digits_correct']} / {rm['digits_total']}`** (`{100.0*rm['digit_accuracy']:.1f}%`) | "
            f"**`{rm['geom_mean_prob_per_digit']:.4f}`** | `{rm['mean_nll_nats_per_digit']:.4f}` |"
        )
    (out_dir / "reconsolidation-benchmark.json").write_text(json.dumps(results_by_mode, indent=2), encoding="utf-8")
    (out_dir / "reconsolidation-report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return results_by_mode


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", default="mlx-community/gemma-4-31b-it-4bit")
    p.add_argument("--ground-l24", required=True)
    p.add_argument("--grounds-root", required=True)
    p.add_argument("--calibration-dir", default=None)
    p.add_argument("--out", required=True)
    p.add_argument("--breaths", type=int, default=20)
    p.add_argument("--min-breath-tokens", type=int, default=55)
    p.add_argument("--max-breath-tokens", type=int, default=190)
    p.add_argument("--cap", type=float, default=0.18)
    p.add_argument("--eos-cliff", type=float, default=0.045)
    p.add_argument("--kv-fade", type=float, default=0.68)
    p.add_argument("--sliding-fade", type=float, default=0.74)
    p.add_argument("--seeds", default="20261221")
    p.add_argument("--arms", default="powerlaw-torus-L50,exp-cliff-pond-L50")
    p.add_argument("--digit-span-check", action="store_true", help="Run 10-digit long-tail retention benchmark across 14 intervening breaths")
    p.add_argument("--reconsolidation-check", action="store_true", help="Run 3-D Bragg -> KV re-brightening causal benchmark vs yoked sham")
    args = p.parse_args()

    import native_memory as NM

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    seeds = [int(s.strip()) for s in args.seeds.split(",") if s.strip()]
    arms = [a.strip() for a in args.arms.split(",") if a.strip() and a.strip().lower() != "none"]

    print(f"[{time.strftime('%H:%M:%S')}] Loading {args.model} for Hardened Toroidal & Inline-Gesture Keep-Alive...", flush=True)
    env = NM.load_model(args.model, 24)
    mx, model = env.mx, env.model

    grounds = KA.ensure_layer_grounds(
        NM=NM,
        env=env,
        layers=[24, 50],
        ground_l24_path=Path(args.ground_l24).resolve(),
        grounds_root=Path(args.grounds_root).resolve(),
        calibration_jsonl_dir=Path(args.calibration_dir).resolve() if args.calibration_dir else None,
    )

    for seed in seeds:
        for arm in arms:
            if (out_dir / "STOP").exists():
                print("STOP detected; exiting cleanly.", flush=True)
                return
            run_torus_arm_seed(
                mx=mx,
                NM=NM,
                model=model,
                env=env,
                grounds=grounds,
                arm=arm,
                seed=seed,
                total_breaths=args.breaths,
                min_breath_tokens=args.min_breath_tokens,
                max_breath_tokens=args.max_breath_tokens,
                cap=args.cap,
                eos_cliff=args.eos_cliff,
                kv_fade=args.kv_fade,
                sliding_fade=args.sliding_fade,
                out_dir=out_dir,
            )
            summary, md = summarize_torus_dir(out_dir)
            (out_dir / "torus-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
            (out_dir / "torus-report.md").write_text(md, encoding="utf-8")

    if args.digit_span_check:
        run_digit_span_benchmark(
            mx=mx,
            NM=NM,
            model=model,
            env=env,
            out_dir=out_dir,
            seed=seeds[0] if seeds else 20261221,
            kv_fade=args.kv_fade,
            sliding_fade=args.sliding_fade,
        )

    if args.reconsolidation_check:
        run_bragg_reconsolidation_benchmark(
            mx=mx,
            NM=NM,
            model=model,
            env=env,
            grounds=grounds,
            out_dir=out_dir,
            seeds=seeds if len(seeds) >= 2 else [seeds[0] if seeds else 20261221, 20261222],
        )

    print(f"\n=== [{time.strftime('%H:%M:%S')}] Completed Hardened Toroidal Keep-Alive -> {out_dir / 'torus-report.md'} ===", flush=True)


if __name__ == "__main__":
    main()
