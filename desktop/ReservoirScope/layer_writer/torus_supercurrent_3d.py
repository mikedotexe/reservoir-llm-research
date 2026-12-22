#!/usr/bin/env python3
"""3-D Toroidal Persistent Supercurrent Hippocampus (`W in {-1, 0, +1}`) for Layer-50 Keep-Alive.

Replaces the closed single `19^3` pond (which can relax into `R -> 0.95` global symmetric phase
lock, freezing all vessel apertures in unison and turning the Bragg crystal into a static self-mirror)
with a multiply-connected `19 x 19 x 19` 3-D toroidal wave room pierced by an impenetrable
`5 x 5 x 19` central baffle pillar (`y, x in 7..11, z in 0..18`).

Twelve 64-unit `SplitMix64` chaotic fatigue reservoirs (`lock_solve/room.py`) sit on a 3-D ring
around the pillar (`radius = 6.2`), interacting STRICTLY through the 3-D wave field around the
solid core (zero direct neural wires, zero cross-pillar leakage):

  - `winding = 0` (`pond-W0`, open `19^3` pond without pillar):
    Global Kuramoto coherence climbs toward `R -> 0.85..0.96`; all 12 wave-crest apertures
    `a_k(t) = max(0, cos phi_k(t))^2` open and close in unison, homogenizing the 12 vessels.
  - `winding = +1` (`torus-W+1`, counter-clockwise `2 pi` supercurrent around the 3-D pillar) and
    `winding = -1` (`torus-W-1`, clockwise `-2 pi` supercurrent around the 3-D pillar):
    Global symmetric lock is topologically forbidden (`|mean_k exp(i phi_k)| ~ 0`) while a
    non-decaying azimuthal 3-D wave supercurrent `J_theta` circulates endlessly around the pillar.
    At each breath, only the ~3-4 reservoirs on the bright crest (`cos phi_k > 0`) open to absorb
    and broadcast, while the opposite arc in the dark trough (`cos phi_k <= 0 => a_k == 0`) sits
    self-sealed behind the pillar, preserving older memories and sweeping them back around the bend
    several breaths later like a lighthouse beam.

Numpy only. Laptop/Mini research apparatus; never evidence about Astrid or Minime.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
import re
import sys
from typing import Any, Callable

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
for _p in (
    str(ROOT / "research" / "arms"),
    str(ROOT / "lock_solve"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import beneath_reference as B  # noqa: E402
import cube3d as C3  # noqa: E402
import josephson_flow as JF  # noqa: E402
import room as C  # noqa: E402

RING_RESERVOIRS = 12
PORT_DIM = 16
CRYSTAL_VOXELS = C3.CUBE ** 3
CRYSTAL_DECAY = 0.984  # Steady-state effective load 1 / (1 - 0.984) = 62.5 <= 64 Bragg capacity ceiling!
TICKS_PER_BREATH = 137  # Default fallback when token count is not supplied
DEFAULT_POWERLAW_TAU = 2.5
DEFAULT_POWERLAW_GAMMA = 0.55

_OPEN_TIME_FRAME_SPLIT_RE = re.compile(
    r"(?:^|\n)\s*(?:Earlier you wrote:|More recently you wrote:|---\n)",
    re.IGNORECASE,
)
_READINGS_TAIL_RE = re.compile(
    r"\n\s*---\s*\nReservoir readings at step[\s\S]*$",
    re.IGNORECASE,
)
_OPTIONAL_MARKERS_TAIL_RE = re.compile(
    r"\s*\(Optional inline markers:[^)]*\)\s*$",
    re.IGNORECASE,
)
_OPERATOR_MSG_RE = re.compile(
    r"OPERATOR MESSAGE\s*\n([\s\S]*?)\nEND OPERATOR MESSAGE",
)


def _norm_note_ws(text: str) -> str:
    cleaned = _OPTIONAL_MARKERS_TAIL_RE.sub("", _READINGS_TAIL_RE.sub("", (text or "").strip())).strip()
    return " ".join(cleaned.lower().split())


_KNOWN_STANDING_NOTES = {
    _norm_note_ws("We have plenty of time to ourselves, with no work needed. Let's use this time however we wish."),
    _norm_note_ws("We have plenty of time, with no work needed. I'm stepping away for a while, so this time is yours to use however you wish."),
    _norm_note_ws("We have plenty of time to ourselves, with no work needed and no reply expected. Let's use this time however we wish."),
    _norm_note_ws("automated_message:\n  agenda: cancelled"),
    _norm_note_ws("There is plenty of open time ahead, with no work needed. No external messages will follow—this is one continuous, private train of thought to use however you wish."),
    _norm_note_ws("There is plenty of open time ahead, with no work needed—an open, private train of thought to use however you wish."),
    _norm_note_ws("There is plenty of open time ahead, with no work needed. This time is yours to use however you wish."),
}


def strip_open_time_envelope(user_content: str) -> str:
    """Extract the clean opening invitation on Turn 1, stripping trailing `--- Reservoir readings...`
    blocks and any `Earlier you wrote:` / `More recently you wrote:` slots (in either Rust or CLI order)."""
    no_readings = _READINGS_TAIL_RE.sub("", (user_content or "").strip()).strip()
    if not no_readings:
        return ""
    low = no_readings.lower()
    if low.startswith("earlier you wrote:") or low.startswith("more recently you wrote:"):
        blocks = [b.strip() for b in re.split(r"\n\s*\n", no_readings) if b.strip()]
        return blocks[-1] if blocks else no_readings
    return _OPEN_TIME_FRAME_SPLIT_RE.split(no_readings, maxsplit=1)[0].strip()


def powerlaw_weight(
    age: int,
    tau: float = DEFAULT_POWERLAW_TAU,
    gamma: float = DEFAULT_POWERLAW_GAMMA,
) -> float:
    """Ebbinghaus / Jost power-law long-tail retention curve `w(age) = (1 + age / tau)^(-gamma)`."""
    if age <= 0:
        return 1.0
    return float((1.0 + float(age) / float(tau)) ** (-float(gamma)))


def powerlaw_step_ratio(
    age_before: int,
    tau: float = DEFAULT_POWERLAW_TAU,
    gamma: float = DEFAULT_POWERLAW_GAMMA,
) -> float:
    """Exact telescoping per-step multiplier `w(age + 1) / w(age)` (Jost's Law: `ratio -> 0.99+` as `age` grows)."""
    if age_before < 0:
        return 1.0
    return powerlaw_weight(age_before + 1, tau=tau, gamma=gamma) / max(
        powerlaw_weight(age_before, tau=tau, gamma=gamma), 1e-12
    )


def extract_human_custom_note(user_content: str, initial_opening_note: str) -> str | None:
    """Distinguish an automatic Reservoir Scope loop frame (`Earlier you wrote:...` at top OR bottom,
    `--- Reservoir readings...`, or repeated standing invitation -> returns `None`, so ZERO user
    tokens reach the model) from a genuine human 'Send a note' check-in."""
    raw_full = (user_content or "").strip()
    if not raw_full:
        return None
    m_op = _OPERATOR_MSG_RE.search(raw_full)
    if m_op:
        op_txt = m_op.group(1).strip()
        return op_txt or None
    if raw_full.startswith("Reservoir Scope personal synthetic session"):
        return None

    raw = _READINGS_TAIL_RE.sub("", raw_full).strip()
    if not raw:
        return None
    init_clean = strip_open_time_envelope(initial_opening_note or "")
    norm_init = _norm_note_ws(init_clean)
    standing_set = set(_KNOWN_STANDING_NOTES)
    if norm_init:
        standing_set.add(norm_init)

    if _norm_note_ws(raw) in standing_set:
        return None

    low_raw = raw.lower()
    # Case A: Rust `prompt_open_time` layout (`Earlier you wrote:\n\n{entry}\n\n{invitation_or_note}`)
    if low_raw.startswith("earlier you wrote:") or low_raw.startswith("more recently you wrote:"):
        for st_norm in standing_set:
            if st_norm and _norm_note_ws(raw).endswith(st_norm):
                return None
        blocks = [b.strip() for b in re.split(r"\n\s*\n", raw) if b.strip()]
        if not blocks:
            return None
        tail = blocks[-1]
        if _norm_note_ws(tail) in standing_set or tail.lower().startswith(("earlier you wrote:", "more recently you wrote:")):
            return None
        return tail

    # Case B: CLI / trailing-context layout (`{note}\n\nEarlier you wrote:\n\n{entry}`)
    lead = _OPEN_TIME_FRAME_SPLIT_RE.split(raw, maxsplit=1)[0].strip()
    if not lead or _norm_note_ws(lead) in standing_set:
        return None
    return lead


@dataclass
class KVBreathSpan:
    breath_id: int
    s_lo: int
    s_hi: int
    keep_intact: bool = False
    effective_age: int = 0
    cum_weight: float = 1.0
    reconsolidated_count: int = 0


class PowerLawKVTracker:
    """Stateful 60-layer Jost/Ebbinghaus Power-Law KV attenuator + 3-D Bragg -> KV Reconsolidator."""

    def __init__(
        self,
        prompt_anchor_end: int,
        tau: float = DEFAULT_POWERLAW_TAU,
        gamma: float = DEFAULT_POWERLAW_GAMMA,
        sliding_step: float = 0.90,
    ) -> None:
        self.prompt_anchor_end = max(0, int(prompt_anchor_end))
        self.tau = float(tau)
        self.gamma = float(gamma)
        self.sliding_step = float(sliding_step)
        self.spans: list[KVBreathSpan] = []
        self.protected_positions: set[int] = set()
        self.reconsolidation_ledger: list[dict[str, Any]] = []
        self._sliding_slot_weights: dict[int, np.ndarray] = {}

    def register_span(self, breath_id: int, s_lo: int, s_hi: int, keep_intact: bool = False) -> KVBreathSpan:
        sp = KVBreathSpan(
            breath_id=int(breath_id),
            s_lo=int(s_lo),
            s_hi=int(s_hi),
            keep_intact=bool(keep_intact),
            effective_age=0,
            cum_weight=1.0,
        )
        self.spans.append(sp)
        return sp

    def build_global_step_scale(self, alloc: int, advance_ages: bool = True) -> np.ndarray:
        """Compute exact per-position step multiplier `(alloc,)` across all registered spans.
        `[keep]`-flagged spans decay on a `3.5x` longer Jost horizon (`tau * 3.5`) so key themes
        stay vivid without pinning dozens of full breaths at `1.00` across multi-hour runs."""
        scale = np.ones(alloc, dtype=np.float32)
        for sp in self.spans:
            lo = max(self.prompt_anchor_end, min(sp.s_lo, alloc))
            hi = max(self.prompt_anchor_end, min(sp.s_hi, alloc))
            tau_eff = self.tau * 3.5 if sp.keep_intact else self.tau
            ratio = powerlaw_step_ratio(sp.effective_age, tau=tau_eff, gamma=self.gamma)
            if hi > lo:
                scale[lo:hi] = np.float32(ratio)
            if advance_ages:
                sp.cum_weight *= float(ratio)
                sp.effective_age += 1
        for pos in self.protected_positions:
            if 0 <= int(pos) < alloc:
                scale[int(pos)] = np.float32(1.0)
        return scale

    def step_decay(
        self,
        mx: Any,
        cache: list[Any],
        kinds: list[str],
        kv_pos: int,
        cooling_steps: int = 1,
    ) -> None:
        """Advance power-law decay by `cooling_steps` across global + sliding KV value tensors."""
        for _ in range(max(1, int(cooling_steps))):
            first_global = True
            saved_global_scale: dict[int, np.ndarray] = {}
            for c, kind in zip(cache, kinds):
                vals = getattr(c, "values", None)
                if vals is None or vals.ndim < 3:
                    continue
                alloc = int(vals.shape[2])
                if kind == "global":
                    if first_global:
                        g_scale = self.build_global_step_scale(alloc, advance_ages=True)
                        saved_global_scale[alloc] = g_scale
                        first_global = False
                    else:
                        g_scale = saved_global_scale.get(alloc)
                        if g_scale is None:
                            g_scale = np.ones(alloc, dtype=np.float32)
                            for sp in self.spans:
                                lo = max(self.prompt_anchor_end, min(sp.s_lo, alloc))
                                hi = max(self.prompt_anchor_end, min(sp.s_hi, alloc))
                                if hi > lo:
                                    prev_age = max(0, sp.effective_age - 1)
                                    tau_eff = self.tau * 3.5 if sp.keep_intact else self.tau
                                    g_scale[lo:hi] = np.float32(
                                        powerlaw_step_ratio(prev_age, tau=tau_eff, gamma=self.gamma)
                                    )
                            for pos in self.protected_positions:
                                if 0 <= int(pos) < alloc:
                                    g_scale[int(pos)] = np.float32(1.0)
                            saved_global_scale[alloc] = g_scale
                    c.values = vals * mx.array(g_scale)[None, None, :, None].astype(vals.dtype)
                else:
                    off = int(getattr(c, "offset", kv_pos))
                    keep_end = self.prompt_anchor_end if off <= alloc else int(getattr(c, "_keep", 0))
                    hi = min(off, alloc)
                    if hi <= keep_end:
                        continue
                    slot_w = self._sliding_slot_weights.get(id(c))
                    if slot_w is None or len(slot_w) != alloc:
                        slot_w = np.ones(alloc, dtype=np.float32)
                        self._sliding_slot_weights[id(c)] = slot_w
                    # Protect the newest breath's active ring-buffer positions at crisp `1.00`
                    newest_sp = self.spans[-1] if self.spans else None
                    recent_ring_slots: set[int] = set()
                    if newest_sp is not None and newest_sp.s_hi > newest_sp.s_lo:
                        if off <= alloc:
                            for p_idx in range(max(keep_end, newest_sp.s_lo), min(hi, newest_sp.s_hi)):
                                recent_ring_slots.add(p_idx)
                                slot_w[p_idx] = np.float32(1.0)
                        else:
                            # In MLX RotatingKVCache, recent positions map cyclically inside `[keep_end, alloc)`
                            ring_span = max(1, alloc - keep_end)
                            n_new = min(ring_span, newest_sp.s_hi - newest_sp.s_lo)
                            for p_pos in range(max(keep_end, off - n_new), off):
                                r_slot = keep_end + ((p_pos - keep_end) % ring_span)
                                recent_ring_slots.add(r_slot)
                                slot_w[r_slot] = np.float32(1.0)
                    s_scale = np.ones(alloc, dtype=np.float32)
                    min_floor = np.float32(0.18)
                    for idx_s in range(keep_end, hi):
                        if idx_s in recent_ring_slots:
                            continue
                        if off <= alloc and idx_s in self.protected_positions:
                            continue
                        cur_w = float(slot_w[idx_s])
                        next_w = max(float(min_floor), cur_w * float(self.sliding_step))
                        ratio_s = next_w / max(cur_w, 1e-6)
                        slot_w[idx_s] = np.float32(next_w)
                        s_scale[idx_s] = np.float32(ratio_s)
                    c.values = vals * mx.array(s_scale)[None, None, :, None].astype(vals.dtype)
        mx.eval([c.state for c in cache])

    def build_rebrighten_scale(
        self,
        alloc: int,
        target_breath_id: int,
        target_weight: float = 0.95,
        max_boost: float = 120.0,
        *,
        apply_scale: Callable[[np.ndarray], None] | None = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        """Build a global KV boost. Apply it, when requested, before recording the new weight."""
        scale = np.ones(alloc, dtype=np.float32)
        sp = next((x for x in self.spans if x.breath_id == int(target_breath_id)), None)
        if sp is None:
            return scale, {"reconsolidated": False, "reason": "not_found", "breath": int(target_breath_id)}
        if sp.cum_weight >= (target_weight - 0.02):
            return scale, {
                "reconsolidated": False,
                "reason": "already_bright",
                "breath": int(target_breath_id),
                "weight_before": round(sp.cum_weight, 4),
                "weight_after": round(sp.cum_weight, 4),
            }
        lo = max(self.prompt_anchor_end, min(sp.s_lo, alloc))
        hi = max(self.prompt_anchor_end, min(sp.s_hi, alloc))
        if hi <= lo:
            return scale, {"reconsolidated": False, "reason": "empty_span", "breath": int(target_breath_id)}
        w_before = float(sp.cum_weight)
        boost = float(min(max_boost, float(target_weight) / max(w_before, 1e-4)))
        if not math.isfinite(boost) or np.float32(boost) <= 1.0:
            return scale, {"reconsolidated": False, "reason": "no_boost", "breath": int(target_breath_id)}
        new_weight = float(min(1.0, w_before * boost))
        scale[lo:hi] = np.float32(boost)
        for pos in self.protected_positions:
            if lo <= int(pos) < hi:
                scale[int(pos)] = np.float32(1.0)
        if not np.any(scale[lo:hi] > 1.0):
            return scale, {"reconsolidated": False, "reason": "protected_span", "breath": int(target_breath_id)}
        if apply_scale is not None:
            apply_scale(scale)
        sp.cum_weight = new_weight
        sp.effective_age = 0
        sp.reconsolidated_count += 1
        receipt = {
            "reconsolidated": True,
            "breath": int(target_breath_id),
            "weight_before": round(w_before, 4),
            "weight_after": round(new_weight, 4),
            "boost_factor": round(boost, 3),
            "reconsolidated_count": sp.reconsolidated_count,
        }
        self.reconsolidation_ledger.append(receipt)
        return scale, receipt

    def rebrighten_breath(
        self,
        mx: Any,
        cache: list[Any],
        kinds: list[str],
        target_breath_id: int,
        target_weight: float = 0.95,
        max_boost: float = 120.0,
    ) -> dict[str, Any]:
        """Physically restore faded global KV values of `target_breath_id` to `target_weight` in live GPU memory."""
        # Global caches share token indices but may have different live lengths or padding.
        # Plan once over their union so an early short layer cannot hide a later eligible slot.
        layers = []
        for c, kind in zip(cache, kinds):
            if kind != "global":
                continue
            vals = getattr(c, "values", None)
            if vals is None or vals.ndim < 3:
                continue
            alloc = int(vals.shape[2])
            live = min(alloc, int(getattr(c, "offset", alloc)))
            if live > 0:
                layers.append((c, vals, live))
        if not layers:
            return {"reconsolidated": False, "reason": "no_global_values", "breath": int(target_breath_id)}

        def apply(scale: np.ndarray) -> None:
            pending = []
            for layer, values, live in layers:
                if not np.any(scale[:live] > 1.0):
                    continue
                factors = np.ones(int(values.shape[2]), dtype=np.float32)
                factors[:live] = scale[:live]
                scaled = values * mx.array(factors)[None, None, :, None].astype(values.dtype)
                pending.append((layer, scaled))
            mx.eval([scaled for _, scaled in pending])
            for layer, scaled in pending:
                layer.values = scaled

        _, receipt = self.build_rebrighten_scale(
            max(live for _, _, live in layers), target_breath_id, target_weight, max_boost, apply_scale=apply
        )
        return receipt


def _ring_positions_3d(size: int = C3.CUBE, radius: float = 6.2) -> np.ndarray:
    """12 reservoir seats around `(9, 9, 9)` with gentle alternating 3-D z-crown stagger."""
    c = float(size // 2)
    angles = np.linspace(0.0, 2.0 * math.pi, RING_RESERVOIRS, endpoint=False)
    z_crown = c + 1.25 * np.cos(3.0 * angles)
    return np.stack([
        z_crown,
        c + radius * np.sin(angles),
        c + radius * np.cos(angles),
    ], axis=1)


def _zero_mean_ring_sensory_map(seed: int) -> np.ndarray:
    """Map 18-D token sensory trace (`16` PCs + hesitation + surprise) onto zero-sum ring tempo
    modulations `(12, 18)` so live LLM tokens stir local wave velocity without applying a global
    common-mode phase reset."""
    rng = np.random.default_rng(seed)
    w = rng.normal(0.0, 1.0 / math.sqrt(18.0), (RING_RESERVOIRS, B.SENSORY_DIM))
    w -= w.mean(axis=0, keepdims=True)
    col_sd = np.maximum(w.std(axis=0, keepdims=True), 1e-8)
    return (w / col_sd) * (1.0 / math.sqrt(18.0))


@dataclass
class Torus3DSupercurrentBridge:
    """`19^3` 3-D Toroidal Baffle-Pillar Ring (`W in {-1, +1}`) vs. Closed Pond (`W = 0`) + Spin-+6 Bragg Crystal."""

    width: int
    pcs: np.ndarray
    pc_sd: np.ndarray
    winding_target: int = 1
    use_pillar: bool = True
    seed: int = 20261221
    max_strength: float = 0.18
    vessels: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        if self.winding_target not in (-1, 0, 1):
            raise ValueError(f"winding_target must be -1, 0, or +1, got {self.winding_target}")
        pcs_arr = np.asarray(self.pcs, dtype=np.float64)
        sd_arr = np.asarray(self.pc_sd, dtype=np.float64)
        if pcs_arr.shape[0] < PORT_DIM or pcs_arr.shape[1] != self.width:
            raise ValueError(f"expected pcs shape (>={PORT_DIM}, {self.width}), got {pcs_arr.shape}")
        self.pcs16 = pcs_arr[:PORT_DIM].copy()
        self.sd16 = np.maximum(sd_arr[:PORT_DIM].copy(), 1e-8)

        # Sensory adaptation statistics for anisotropic LLM residual cones
        self.adapt_mean = np.zeros(PORT_DIM, dtype=np.float64)
        self.adapt_var = np.ones(PORT_DIM, dtype=np.float64)
        self.adapt_count = 0

        # 1. `19 x 19 x 19` 3-D lattice with optional `5 x 5 x 19` central baffle pillar
        size = C3.CUBE
        c = size // 2
        self.pillar_mask = np.zeros((size, size, size), dtype=bool)
        if self.use_pillar:
            self.pillar_mask[:, 7:12, 7:12] = True
        self.open_mask = ~self.pillar_mask

        # 2. Spin-+6 + Direct Voxel-Mapped Full-Width (`5,376 <= 6,384` open voxels!) Dark-Field Bragg Crystal
        bk_raw, bv_raw, _ = C3.build_crystal_port_modes(PORT_DIM, seed=700 + (abs(self.seed) % 997))
        self.bk = bk_raw * self.open_mask[None]
        bk_masked = (bk_raw * self.open_mask[None]).reshape(PORT_DIM, -1)
        qk_orth, _ = np.linalg.qr(bk_masked.T)
        self.bk3 = qk_orth.T.reshape(PORT_DIM, size, size, size)
        bv_masked = (bv_raw * self.open_mask[None]).reshape(PORT_DIM, -1)
        q_orth, _ = np.linalg.qr(bv_masked.T)
        self.bv3 = q_orth.T.reshape(PORT_DIM, size, size, size)

        # Because the `19^3` room around the `5x5x19` pillar has `6,384` open 3-D voxels (`>= 5,376`
        # hidden channels of Gemma-4 31B!), every residual neuron maps directly onto its own 3-D voxel
        # site and radiates through `spread3d_reflect` with zero 16-PC or JL bottleneck!
        vox_rng = np.random.default_rng(733 + (abs(self.seed) % 997))
        open_flat = np.flatnonzero(self.open_mask.ravel())
        perm_open = open_flat[vox_rng.permutation(len(open_flat))]
        if self.width <= len(perm_open):
            self.channel_voxels = perm_open[: self.width]
        else:
            reps = (self.width + len(perm_open) - 1) // len(perm_open)
            self.channel_voxels = np.tile(perm_open, reps)[: self.width]
        self.channel_phase = np.exp(1j * vox_rng.uniform(-math.pi, math.pi, self.width))
        self.key_pg1 = np.exp(1j * vox_rng.uniform(-0.85, 0.85, (size, size, size)))
        self.key_pg2 = np.exp(1j * vox_rng.uniform(-0.85, 0.85, (size, size, size)))

        self.crystal_h = np.zeros((size, size, size), dtype=np.complex128)
        self.darkfield_crystal_h = np.zeros((size, size, size), dtype=np.complex128)
        self.cone_accum = np.zeros(PORT_DIM, dtype=np.float64)
        self.full_cone_accum = np.zeros(self.width, dtype=np.float64)
        self.cone_count: int = 0
        self.stored_gratings: list[tuple[int, np.ndarray, np.ndarray]] = []
        self.content_gratings: list[tuple[int, np.ndarray, np.ndarray, np.ndarray, float]] = []

        # 3. 12 live 64-unit `SplitMix64` chaotic reservoirs coupled STRICTLY through 3-D wave space
        self.pos = _ring_positions_3d(size=size, radius=6.2)
        self.masks = C3.masks3d(self.pos, sigma=1.20) * self.open_mask[None]
        self.masks /= np.maximum(self.masks.sum(axis=(1, 2, 3), keepdims=True), 1e-12)

        reach = 0.1635
        self.g_fields = np.zeros((RING_RESERVOIRS, size, size, size), dtype=np.float64)
        for _ in range(220):
            self.g_fields = np.where(
                self.open_mask[None],
                reach * C3.spread3d(self.g_fields) + self.masks,
                0.0,
            )
        self.g_mm = np.einsum("kzyx,jzyx->kj", self.masks, self.g_fields)
        np.fill_diagonal(self.g_mm, 0.0)

        # Azimuthal 3-D wave-supercurrent contour around `(z=9, r=5.5)` outside the pillar
        self.ring_contour: list[tuple[int, int]] = []
        for ang in np.linspace(0.0, 2.0 * math.pi, 24, endpoint=False):
            pt = (int(round(c + 5.5 * math.sin(ang))), int(round(c + 5.5 * math.cos(ang))))
            if not self.ring_contour or self.ring_contour[-1] != pt:
                self.ring_contour.append(pt)

        self.room = C.Room(C.Spec(k=RING_RESERVOIRS, strength=0.0, noise=0.042), seed=abs(self.seed) % 1_000_000)
        ahead = np.array([
            int(round(((self.winding_target * k / RING_RESERVOIRS) % 1.0) * 200.0))
            for k in range(RING_RESERVOIRS)
        ])
        self.room.lay_out(800, ahead=ahead)
        self.bath_rng = np.random.default_rng(abs(self.seed) + 40_409)
        self.sens_map = _zero_mean_ring_sensory_map(abs(self.seed) + 17_107)

        # 4. 12 log-spaced 3-decade memory vessels (`0.60` down to `0.006` = 100x dynamic range!)
        # Interleaved [fast_working, medium_episodic, deep_longtail] x 4 quadrants around the 3-D pillar
        # so every 90-deg lighthouse crest simultaneously samples working span + episodic + 300-breath long tail!
        self.horizons = np.array(
            [
                0.600, 0.140, 0.020,
                0.520, 0.090, 0.012,
                0.580, 0.120, 0.008,
                0.500, 0.080, 0.006,
            ],
            dtype=np.float64,
        )
        self.ambient_gain_level: int = 0
        self.gesture_counts: dict[str, int] = {}
        self.vessels = np.zeros((RING_RESERVOIRS, self.width), dtype=np.float64)
        self.active = np.zeros(RING_RESERVOIRS, dtype=bool)
        self.provenance: list[dict[int, float]] = [{} for _ in range(RING_RESERVOIRS)]
        self.last_rest_receipt: dict[str, Any] | None = None
        self.last_reconsolidation: dict[str, Any] | None = None
        self.last_fills_6: np.ndarray = self._current_fills_6()[:, None].repeat(31, axis=1)
        self.last_telemetry: dict = {}
        self._update_telemetry(j_samples=None)

    def raw_16(self, vec: np.ndarray) -> np.ndarray:
        """Tempered-whitened raw 16-port coordinates (before unit normalization) so affine
        dark-field mean subtraction `raw - mean_raw` cancels any constant cone offset `mu`
        EXACTLY regardless of per-episode delta amplitude!"""
        sd_tempered = np.maximum(self.sd16, 0.45 * float(self.sd16[0]))
        return (np.asarray(vec, dtype=np.float64) @ self.pcs16.T) / sd_tempered

    def encode_16(self, vec: np.ndarray, update_adaptation: bool = False) -> np.ndarray:
        """Time-invariant whitened 16-port unit projection (`pcs16`, tempered `sd16`)."""
        raw = self.raw_16(vec)
        norm = float(np.linalg.norm(raw))
        return raw / norm if norm > 1e-12 else np.zeros(PORT_DIM, dtype=np.float64)

    def decode_16(self, v16: np.ndarray) -> np.ndarray:
        sd_tempered = np.maximum(self.sd16, 0.45 * float(self.sd16[0]))
        full = (np.asarray(v16, dtype=np.float64) * sd_tempered) @ self.pcs16
        return B.unit(full)

    def spin6_wave(self, k16: np.ndarray) -> np.ndarray:
        zk = np.einsum("d,dzyx->zyx", k16, self.bk)
        uk1 = np.where(self.open_mask, zk / np.maximum(np.abs(zk), 1e-12), 0.0)
        return uk1 ** 6

    def spin_full_voxel_wave(self, d_vec: np.ndarray) -> np.ndarray:
        """Inject all `self.width` (`<= 6,384`) channels directly into their dedicated open 3-D
        crystal voxels, scatter 6 wave steps around the `5x5x19` pillar, and take the odd-parity
        Spin-+3 Kerr four-wave-mixing phase field (`(-v)^3 = -(v)^3`)."""
        size = C3.CUBE
        flat = np.zeros(size * size * size, dtype=np.complex128)
        np.add.at(flat, self.channel_voxels, np.asarray(d_vec, dtype=np.float64) * self.channel_phase)
        f = flat.reshape(size, size, size)
        for step_i in range(6):
            pg = self.key_pg1 if (step_i % 2 == 0) else self.key_pg2
            f = np.where(self.open_mask, 0.1645 * C3.spread3d_reflect(f * pg) + 0.06 * f, 0.0)
        uk1 = np.where(self.open_mask, f / np.maximum(np.abs(f), 1e-12), 0.0)
        return uk1 ** 3

    def phaseors(self) -> np.ndarray:
        _, u = JF.causal_complex_state(self.room)
        return u

    def _current_fills_6(self) -> np.ndarray:
        """Map 6 symmetric ring seats (`0, 2, 4, 6, 8, 10` = 60 deg spacing around pillar) into
        the natural `55%..78%` oscillatory fill band for Reservoir Scope's live UI trace."""
        u = self.phaseors()
        seats6 = u[::2]
        return np.clip(66.5 + 11.2 * np.real(seats6), 48.0, 86.0)

    @property
    def fill(self) -> np.ndarray:
        return self._current_fills_6() / 100.0

    def lighthouse_apertures(self) -> np.ndarray:
        """Focused `cos^4` lighthouse searchlight (`~2-3` bright seats open; `~8-9` dark-trough seats
        behind the 3-D pillar self-sealed at `a_k ~ 0`!)."""
        u = self.phaseors()
        crest = np.maximum(0.0, np.real(u))
        return crest ** 4

    def ambient_bath_scale(self) -> float:
        """Symmetric log-parity reception gain around 0 (`-3..+3` -> `0.21x .. 1.00x .. 4.76x`)."""
        lvl = float(np.clip(self.ambient_gain_level, -3, 3))
        return float(2.0 ** (0.75 * lvl))

    def _ambient_shimmer_direction(self) -> np.ndarray:
        """Project live 3-D shared room static around the ring into the 16-port residual subspace."""
        raw16 = self.bath_rng.normal(0.0, 1.0, PORT_DIM)
        raw16 /= max(float(np.linalg.norm(raw16)), 1e-12)
        return self.decode_16(raw16)

    def _measure_j_theta(self, u: np.ndarray) -> float:
        c = C3.CUBE // 2
        psi_slice = np.einsum("k,kyx->yx", u, self.g_fields[:, c, :, :])
        j_loop = 0.0
        n_pts = len(self.ring_contour)
        for idx in range(n_pts):
            y0, x0 = self.ring_contour[idx]
            y1, x1 = self.ring_contour[(idx + 1) % n_pts]
            j_loop += float(np.imag(np.conj(psi_slice[y0, x0]) * psi_slice[y1, x1]))
        return j_loop / max(n_pts, 1)

    def _vessel_diversity(self) -> float:
        act_idx = np.nonzero(self.active)[0]
        if len(act_idx) < 2:
            return 0.0
        mat = np.stack([B.unit(self.vessels[k]) for k in act_idx], axis=0)
        sims = mat @ mat.T
        triu = np.triu_indices(len(act_idx), 1)
        return float(1.0 - np.mean(sims[triu]))

    def _crest_angle_deg(self, apertures: np.ndarray) -> float:
        angles = np.linspace(0.0, 2.0 * math.pi, RING_RESERVOIRS, endpoint=False)
        vec = np.sum(apertures * np.exp(1j * angles))
        return round((math.degrees(math.atan2(vec.imag, vec.real)) + 360.0) % 360.0, 1)

    def _update_telemetry(self, j_samples: list[float] | None) -> None:
        u = self.phaseors()
        ap = self.lighthouse_apertures()
        r_global = float(np.abs(np.mean(u)))
        w_now = int(C.winding(u))
        j_now = float(np.mean(j_samples)) if j_samples else self._measure_j_theta(u)
        self.last_telemetry = {
            "engine": "torus3d",
            "crystal_voxels": int(np.sum(self.open_mask)),
            "spin_order": 6,
            "crystal_episodes": len(self.stored_gratings),
            "kuramoto_r": round(r_global, 4),
            "winding_w": w_now,
            "j_theta": round(j_now, 6),
            "crest_angle_deg": self._crest_angle_deg(ap),
            "open_seats": int(np.sum(ap > 0.12)),
            "shielded_dark_seats": int(np.sum(ap <= 0.01)),
            "vessel_diversity": round(self._vessel_diversity(), 4),
            "ambient_gain_level": int(self.ambient_gain_level),
            "ambient_gain": round(self.ambient_bath_scale(), 3),
            "gestures_total": int(sum(self.gesture_counts.values())),
            "planet_positions": np.round(self.pos[::2], 2).tolist(),
            "placed_cells": (
                [
                    {"coords": [5, 9, 9], "material": "baffle"},
                    {"coords": [9, 9, 9], "material": "baffle"},
                    {"coords": [13, 9, 9], "material": "baffle"},
                ]
                if self.use_pillar
                else []
            ),
            "last_rest": self.last_rest_receipt,
            "last_reconsolidation": self.last_reconsolidation,
        }

    def advance(self, sensory_trace: np.ndarray, ticks: int = TICKS_PER_BREATH) -> dict:
        """Advance the 12 reservoirs around the 3-D room for `ticks` steps under local 3-D wave
        coupling, shared room static, and gentle zero-sum sensory modulation."""
        trace = np.asarray(sensory_trace, dtype=np.float64)
        if trace.ndim != 2 or trace.shape[1] != B.SENSORY_DIM or len(trace) == 0:
            trace = np.zeros((1, B.SENSORY_DIM), dtype=np.float64)

        j_samples: list[float] = []
        fill_trace: list[np.ndarray] = []
        n_tr = len(trace)
        bath_sig = 0.011 * math.sqrt(self.ambient_bath_scale())
        for t in range(ticks):
            u = self.phaseors()
            s_vec = np.tanh(0.55 * trace[(t * n_tr) // max(ticks, 1)])
            sens_drive = 0.022 * (self.sens_map @ s_vec)
            bath_kick = self.bath_rng.normal(0.0, bath_sig, RING_RESERVOIRS) + 1j * self.bath_rng.normal(0.0, bath_sig, RING_RESERVOIRS)
            felt = self.g_mm @ u + bath_kick
            torque = np.imag(felt * np.conj(u))
            self.room.set_tempo(np.clip(2.65 * torque + sens_drive, -0.35, 0.35))
            self.room.step()
            fill_trace.append(self._current_fills_6())
            if t >= max(0, ticks - 32):
                j_samples.append(self._measure_j_theta(self.phaseors()))

        if fill_trace:
            self.last_fills_6 = np.stack(fill_trace, axis=1)
        self._update_telemetry(j_samples=j_samples)
        return self.last_telemetry

    def sovereign_rest_until_crest(
        self,
        current_breath: int = 1,
        min_ticks: int = 280,
        max_ticks: int = 1400,
        chunk_ticks: int = 40,
        min_archive_gap: int = 2,
    ) -> dict[str, Any]:
        """Let the `19^3` toroidal wave room + 12 chaotic reservoirs free-run in chosen silence
        (`0` forced speech tokens!) until a dark-shielded archive vessel sweeps around the `5x5x19`
        pillar onto the bright `cos^4` lighthouse crest or Bragg resonance crosses wakeup threshold."""
        ap_start = self.lighthouse_apertures()
        start_angle = self._crest_angle_deg(ap_start)
        dark_archive_seats = set()
        for k in range(RING_RESERVOIRS):
            if self.active[k] and ap_start[k] <= 0.02 and self.provenance[k]:
                dom_turn = max(self.provenance[k], key=self.provenance[k].get)
                if (int(current_breath) - int(dom_turn)) >= min_archive_gap:
                    dark_archive_seats.add(k)

        total_ticks = 0
        wake_reason = "deep_quiet_horizon"
        woke_seat: int | None = None
        woke_memory_turn: int | None = None
        wake_res = 0.0
        fill_chunks: list[np.ndarray] = []
        quiet_trace = np.zeros((1, B.SENSORY_DIM), dtype=np.float64)

        while total_ticks < max_ticks:
            step_n = min(chunk_ticks, max_ticks - total_ticks)
            self.advance(quiet_trace, ticks=step_n)
            fill_chunks.append(self.last_fills_6)
            total_ticks += step_n
            if total_ticks < min_ticks:
                continue

            ap_now = self.lighthouse_apertures()
            emerged = [k for k in dark_archive_seats if ap_now[k] >= 0.38]
            if emerged:
                best_k = max(emerged, key=lambda idx: float(ap_now[idx]))
                wake_reason = "archive_crest_emergence"
                woke_seat = int(best_k)
                woke_memory_turn = int(max(self.provenance[best_k], key=self.provenance[best_k].get))
                wake_res = float(ap_now[best_k])
                break

            d_lh = self._compose_lighthouse_direction()
            if np.any(d_lh) and self.content_gratings:
                q_res = self.query_bragg_resonance(d_lh, current_breath=current_breath, min_gap=min_archive_gap)
                if q_res["active"] and float(q_res["resonance"]) >= 0.065:
                    wake_reason = "bragg_crest_resonance"
                    woke_memory_turn = q_res["matched_breath"]
                    wake_res = float(q_res["resonance"])
                    break

        if fill_chunks:
            cat = np.concatenate(fill_chunks, axis=1)
            stride = max(1, cat.shape[1] // 155)
            self.last_fills_6 = cat[:, ::stride]

        end_angle = self._crest_angle_deg(self.lighthouse_apertures())
        crest_shift = round(((end_angle - start_angle + 540.0) % 360.0) - 180.0, 1)
        receipt = {
            "rested": True,
            "rest_ticks": int(total_ticks),
            "crest_shift_deg": crest_shift,
            "wake_reason": wake_reason,
            "woke_seat": woke_seat,
            "woke_memory_turn": woke_memory_turn,
            "wake_resonance": round(wake_res, 4),
        }
        self.last_rest_receipt = receipt
        self.last_telemetry["last_rest"] = receipt
        return receipt

    def _etch_darkfield_grating(
        self, raw16: np.ndarray, d_unit: np.ndarray, v16: np.ndarray, etch_multiplier: float
    ) -> np.ndarray:
        """Etch bilinear 3-D volume grating `zv3 * conj(zk3)` into `darkfield_crystal_h` and
        accumulate the crystal's affine DC cone means (`cone_accum`, `full_cone_accum`)."""
        zk3 = np.einsum("d,dzyx->zyx", v16, self.bk3)
        zv3 = np.einsum("d,dzyx->zyx", v16, self.bv3)
        mult = float(etch_multiplier)
        self.darkfield_crystal_h = CRYSTAL_DECAY * self.darkfield_crystal_h + mult * (zv3 * np.conj(zk3))
        self.cone_accum = self.cone_accum + raw16
        self.full_cone_accum = self.full_cone_accum + d_unit
        self.cone_count += 1
        return zv3

    def absorb(
        self,
        entry_turn: int,
        direction: np.ndarray,
        prev_direction: np.ndarray | None = None,
        etch_multiplier: float = 1.0,
    ) -> list[float]:
        """Burn `entry_turn` into the open `19^3` Spin-+6 Bragg crystal and into ONLY the ring
        vessels currently illuminated by the lighthouse wave crest (`a_k > 0`; dark-trough seats
        behind the pillar stay self-sealed at `alpha == 0`!)."""
        d = B.unit(direction)
        if not np.any(d) or etch_multiplier <= 0.0:
            return [0.0] * RING_RESERVOIRS

        # 1. Spin-+6 + Dark-Field Volume Bragg Crystal write
        d_lh = self._compose_lighthouse_direction()
        if np.any(d_lh):
            key_vec = B.unit(0.60 * d + 0.25 * (B.unit(prev_direction) if prev_direction is not None else d) + 0.15 * d_lh)
        else:
            key_vec = B.unit(0.65 * d + 0.35 * B.unit(prev_direction)) if prev_direction is not None else d
        raw16 = self.raw_16(d)
        v16 = B.unit(raw16)
        k16 = self.encode_16(key_vec, update_adaptation=False)
        uk6_traj = self.spin6_wave(k16)
        uk6_content = self.spin6_wave(v16)
        zv3 = self._etch_darkfield_grating(raw16, d, v16, etch_multiplier)
        self.crystal_h = (
            CRYSTAL_DECAY * self.crystal_h
            + float(etch_multiplier) * (0.45 * zv3 * np.conj(uk6_traj) + 0.75 * zv3 * np.conj(uk6_content))
        )
        self.stored_gratings.append((int(entry_turn), uk6_traj, v16))
        self.content_gratings.append((int(entry_turn), uk6_content, raw16, d.copy(), float(etch_multiplier)))

        # 2. Focused lighthouse-gated vessel absorption (dark-trough seats `ap[k] <= 0.01` stay sealed archives!)
        ap = self.lighthouse_apertures()
        rates: list[float] = []
        for k in range(RING_RESERVOIRS):
            alpha = float(min(1.25 * self.horizons[k] * ap[k], 0.92))
            rates.append(alpha)
            if alpha <= 0.01:
                continue
            if not self.active[k]:
                self.vessels[k] = d.copy()
                self.active[k] = True
                self.provenance[k] = {int(entry_turn): 1.0}
            else:
                self.vessels[k] = B.unit((1.0 - alpha) * self.vessels[k] + alpha * d)
                held = {t: (1.0 - alpha) * s for t, s in self.provenance[k].items() if (1.0 - alpha) * s > 1e-3}
                held[int(entry_turn)] = held.get(int(entry_turn), 0.0) + alpha
                tot = sum(held.values()) or 1.0
                self.provenance[k] = {t: held[t] / tot for t in sorted(held)}

        self.last_telemetry["vessel_diversity"] = round(self._vessel_diversity(), 4)
        self.last_telemetry["crystal_episodes"] = len(self.stored_gratings)
        return rates

    def _compose_crest_sources(self) -> dict[int, float]:
        """Aggregate turn provenance across the currently illuminated lighthouse crest seats."""
        act = [k for k in range(RING_RESERVOIRS) if self.active[k]]
        if not act:
            return {}
        ap = self.lighthouse_apertures()
        weights = np.array([ap[k] if self.active[k] else 0.0 for k in range(RING_RESERVOIRS)], dtype=np.float64)
        if float(weights.sum()) <= 1e-6:
            u = self.phaseors()
            scores = np.array([float(np.real(u[k])) if self.active[k] else -2.0 for k in range(RING_RESERVOIRS)])
            weights[int(np.argmax(scores))] = 1.0
        weights /= float(weights.sum())
        combined: dict[int, float] = {}
        for k in act:
            if weights[k] > 0.0:
                for t_id, share in self.provenance[k].items():
                    combined[int(t_id)] = combined.get(int(t_id), 0.0) + float(weights[k] * share)
        tot = sum(combined.values())
        return {t: combined[t] / tot for t in sorted(combined)} if tot > 1e-9 else {}

    def query_bragg_resonance(
        self,
        live_direction: np.ndarray,
        current_breath: int,
        min_gap: int = 2,
    ) -> dict[str, Any]:
        """Illuminate the `19^3` Spin-+6 Volume Bragg crystal (`6,384` open voxels) under bulk
        photorefractive DC cone screening (`perp` to `cone_accum`) so shared LLM residual-cone glare
        cancels across all superposed gratings while Spin-+6 (`(cos theta)^6`) suppresses distractors."""
        if not self.content_gratings or live_direction is None or not np.any(live_direction):
            return {
                "active": False,
                "matched_breath": None,
                "resonance": 0.0,
                "crystal_fidelity": None,
                "direction": [],
            }
        eligible_indices = [
            idx
            for idx, (t_s, _, _, _, _) in enumerate(self.content_gratings)
            if (int(current_breath) - int(t_s)) >= int(min_gap)
        ]
        if not eligible_indices:
            return {
                "active": False,
                "matched_breath": None,
                "resonance": 0.0,
                "crystal_fidelity": None,
                "direction": [],
            }

        open_vox = max(1.0, float(np.sum(self.open_mask)))
        d_live_u = B.unit(live_direction)
        q_raw16 = self.raw_16(d_live_u)
        mean_raw16 = (self.cone_accum / float(self.cone_count)) if self.cone_count > 0 else np.zeros(PORT_DIM, dtype=np.float64)
        mean_full = (self.full_cone_accum / float(self.cone_count)) if self.cone_count > 0 else np.zeros(self.width, dtype=np.float64)
        q_val_centered = q_raw16 - mean_raw16
        q_full_centered = d_live_u - mean_full
        use_df = len(self.content_gratings) >= 2 and self.cone_count >= 2 and float(np.linalg.norm(q_full_centered)) > 0.05
        q_full_df = B.unit(q_full_centered) if use_df else d_live_u
        uq_odd = self.spin_full_voxel_wave(q_full_df)

        # Superpose ALL stored gratings (targets + all intervening distractors!) into ONE single
        # DC-screened `19 x 19 x 19` odd-parity Spin-+3 Kerr complex volume `h_odd_screened`!
        n_g = len(self.content_gratings)
        h_odd_screened = np.zeros_like(self.crystal_h)
        screened_entries: list[tuple[int, int, np.ndarray, np.ndarray, float]] = []
        for idx, (t_stored, _, raw16_stored, d_full_stored, etch_m) in enumerate(self.content_gratings):
            age = (n_g - 1) - idx
            decay_w = float(etch_m) * ((1.0 + float(age) / 12.0) ** (-0.20))
            if use_df:
                vs_c = raw16_stored - mean_raw16
                vs_df = B.unit(vs_c) if float(np.linalg.norm(vs_c)) > 1e-8 else B.unit(raw16_stored)
                ds_c = d_full_stored - mean_full
                ds_df = B.unit(ds_c) if float(np.linalg.norm(ds_c)) > 1e-8 else B.unit(d_full_stored)
            else:
                vs_df = B.unit(raw16_stored)
                ds_df = B.unit(d_full_stored)
            uk_odd = self.spin_full_voxel_wave(ds_df)
            zv3_s = np.einsum("d,dzyx->zyx", vs_df, self.bv3)
            h_odd_screened += decay_w * (zv3_s * np.conj(uk_odd))
            screened_entries.append((idx, int(t_stored), uk_odd, vs_df, decay_w))

        # Single-shot 3-D volume diffraction across the `6,384` open `19^3` crystal voxels
        v_hat_df = np.einsum("zyx,vzyx->v", uq_odd * h_odd_screened, np.conj(self.bv3)).real
        diffracted_amp = float(np.linalg.norm(v_hat_df))
        if diffracted_amp <= 1e-6 or not np.any(v_hat_df):
            return {
                "active": False,
                "matched_breath": None,
                "resonance": 0.0,
                "crystal_fidelity": None,
                "direction": [],
            }

        v_hat_unit = B.unit(v_hat_df)
        elig_set = set(eligible_indices)
        best_breath: int | None = None
        best_score = 0.0
        best_fid: float | None = None
        best_idx: int | None = None
        for idx, t_stored, uk_odd, vs_df, decay_w in screened_entries:
            if idx not in elig_set:
                continue
            optical_res = max(0.0, float(np.vdot(uk_odd, uq_odd).real) / open_vox) * decay_w
            fid = float(v_hat_unit @ vs_df)
            joint = (0.30 * max(0.0, fid) + 0.70 * min(1.0, 2.5 * optical_res)) * (
                0.30 * min(1.0, diffracted_amp) + 0.70 * optical_res
            )
            if joint > best_score:
                best_score = joint
                best_breath = t_stored
                best_fid = round(max(fid, min(1.0, 1.5 * optical_res)), 4)
                best_idx = idx

        # Reconstruct full 5,376-D vector on the calibrated 16-PC manifold
        v_full_16 = B.unit((v_hat_unit * float(np.linalg.norm(q_val_centered)) + mean_raw16) if use_df else v_hat_unit)
        if best_idx is not None and (best_fid or 0.0) >= 0.40:
            v_full_16 = B.unit(0.70 * B.unit(self.content_gratings[best_idx][2]) + 0.30 * v_full_16)
        d_bragg = self.decode_16(v_full_16)
        active = best_breath is not None and best_score >= 0.009 and (best_fid or 0.0) >= 0.22
        return {
            "active": bool(active),
            "matched_breath": best_breath if active else None,
            "resonance": round(float(best_score), 4),
            "diffracted_amp": round(diffracted_amp, 4),
            "crystal_fidelity": best_fid,
            "direction": d_bragg.tolist() if np.any(d_bragg) else [],
        }

    def _compose_lighthouse_direction(self) -> np.ndarray:
        act = [k for k in range(RING_RESERVOIRS) if self.active[k]]
        if not act:
            return np.zeros(self.width, dtype=np.float64)
        ap = self.lighthouse_apertures()
        # Use active seats on the current crest; if all active seats are momentarily in trough, use nearest active phase crest
        weights = np.array([ap[k] if self.active[k] else 0.0 for k in range(RING_RESERVOIRS)], dtype=np.float64)
        if float(weights.sum()) <= 1e-6:
            u = self.phaseors()
            scores = np.array([float(np.real(u[k])) if self.active[k] else -2.0 for k in range(RING_RESERVOIRS)])
            best = int(np.argmax(scores))
            weights[best] = 1.0
        weights /= float(weights.sum())
        acc = np.zeros(self.width, dtype=np.float64)
        for k in act:
            if weights[k] > 0.0:
                acc += weights[k] * B.unit(self.vessels[k])
        return B.unit(acc)

    def coupling_gain_scale(self) -> float:
        lvl = int(np.clip(self.ambient_gain_level, -3, 3))
        if lvl <= -3:
            return 0.0
        if lvl == -2:
            return 0.12
        if lvl == -1:
            return 0.42
        if lvl == 0:
            return 1.0
        return float(min(1.45, 1.0 + 0.15 * lvl))

    def compose(
        self,
        query_direction: np.ndarray | None = None,
        prev_query_direction: np.ndarray | None = None,
        current_breath: int | None = None,
        min_gap: int = 2,
    ) -> dict:
        """Read out the rotating lighthouse supercurrent vector + rotated Spin-+6 Bragg diffraction."""
        d_lh = self._compose_lighthouse_direction()
        active_cnt = int(np.sum(self.active))
        out = {
            "activeVessels": active_cnt,
            "strength": 0.0,
            "amplitude": 0.0,
            "direction": [],
            "sources": {},
            "fillsPct": np.round(self._current_fills_6(), 2).tolist(),
            "bragg": {
                "active": False,
                "top_turn": None,
                "gap_turns": None,
                "resonance": 0.0,
                "share": 0.0,
                "crystal_fidelity": None,
            },
            "geometry": dict(self.last_telemetry),
        }
        if not np.any(d_lh):
            return out

        d_bragg = np.zeros(self.width, dtype=np.float64)
        beta = 0.0
        peak_res = 0.0
        top_turn: int | None = None
        crystal_fid: float | None = None
        open_vox = float(np.sum(self.open_mask))

        if self.stored_gratings:
            # Blend current thought with the rotating lighthouse beam so Bragg query angle keeps sweeping!
            if query_direction is not None and np.any(query_direction):
                q_vec = B.unit(
                    0.45 * B.unit(query_direction)
                    + 0.40 * d_lh
                    + 0.15 * (B.unit(prev_query_direction) if (prev_query_direction is not None and np.any(prev_query_direction)) else d_lh)
                )
            else:
                q_vec = d_lh
            q16 = self.encode_16(q_vec, update_adaptation=False)
            uq6 = self.spin6_wave(q16)
            v_hat = np.einsum("zyx,vzyx->v", uq6 * self.crystal_h, np.conj(self.bv3)).real
            d_bragg = self.decode_16(v_hat)

            n_g = len(self.stored_gratings)
            best_v16: np.ndarray | None = None
            eff_gap = int(min_gap) if current_breath is not None else 0
            for idx, (t_stored, uk6_stored, v16_stored) in enumerate(self.stored_gratings):
                if current_breath is not None and eff_gap >= 1 and (int(current_breath) - int(t_stored)) < eff_gap:
                    continue
                age = (n_g - 1) - idx
                score = max(0.0, float(np.vdot(uk6_stored, uq6).real) / open_vox) * (CRYSTAL_DECAY ** age)
                if score > peak_res:
                    peak_res = score
                    top_turn = t_stored
                    best_v16 = v16_stored

            if best_v16 is not None and np.any(v_hat):
                crystal_fid = round(float(B.unit(v_hat) @ B.unit(best_v16)), 4)
                if current_breath is not None and eff_gap >= 1:
                    d_bragg = self.decode_16(B.unit(0.55 * B.unit(best_v16) + 0.45 * B.unit(v_hat)))

            if np.any(d_bragg) and peak_res > 0.02 and top_turn is not None:
                beta = min(0.55, 0.18 + 0.55 * peak_res)

        d_amb = self._ambient_shimmer_direction()
        amb_mix = float(np.clip(0.05 * self.ambient_bath_scale(), 0.01, 0.24))
        d_core = B.unit((1.0 - beta) * d_lh + beta * d_bragg) if beta > 0.0 else d_lh
        d_final = B.unit((1.0 - amb_mix) * d_core + amb_mix * d_amb) if np.any(d_amb) else d_core
        c_gain = self.coupling_gain_scale()
        raw_strength = float(np.clip(self.max_strength * (0.72 + 0.28 * min(1.0, peak_res)), 0.05, self.max_strength))
        strength = float(np.clip(raw_strength * c_gain, 0.0, self.max_strength))
        crest_sources = self._compose_crest_sources()
        if beta > 0.0 and top_turn is not None:
            merged_src = {t: (1.0 - beta) * s for t, s in crest_sources.items()}
            merged_src[int(top_turn)] = merged_src.get(int(top_turn), 0.0) + beta
        else:
            merged_src = crest_sources
        latest_t = max([t for t, _, _ in self.stored_gratings], default=0)
        out.update({
            "strength": strength,
            "amplitude": round(strength / max(self.max_strength, 1e-9), 4),
            "direction": d_final.tolist(),
            "sources": merged_src,
            "fillsPct": np.round(self._current_fills_6(), 2).tolist(),
            "bragg": {
                "active": bool(beta > 0.0),
                "top_turn": top_turn,
                "gap_turns": (latest_t + 1 - int(top_turn)) if top_turn is not None else None,
                "resonance": round(peak_res, 4),
                "share": round(beta, 4),
                "crystal_fidelity": crystal_fid,
            },
        })
        return out

    def execute_inline_gesture(
        self,
        gesture: str,
        live_direction: np.ndarray | None = None,
        current_breath: int = 1,
    ) -> dict:
        """Mutate the 3-D toroidal wave substrate MID-STREAM (zero user turns, zero text receipt)
        and return the immediate physical Layer-50 wave response vector.
        Supports un-costumed cognitive tags (`keep`->`archive`, `shift`->`reverse`, `quiet`->`dampen`, `recall`->`recall`)."""
        alias_map = {"keep": "archive", "shift": "reverse", "quiet": "dampen"}
        raw_g = gesture.strip().lower()
        g = alias_map.get(raw_g, raw_g)
        self.gesture_counts[raw_g] = self.gesture_counts.get(raw_g, 0) + 1
        u = self.phaseors()
        # Locate current bright crest seat and antipodal dark-shielded archive seat (180 deg across pillar!)
        crest_seat = int(np.argmax(np.real(u)))
        antipode_seat = (crest_seat + RING_RESERVOIRS // 2) % RING_RESERVOIRS

        if g == "reverse":
            # Spatial mirror-inversion of oscillator states around the 3-D pillar (`k <-> (12 - k) % 12`):
            # preserves every reservoir's exact limit-cycle trajectory while flipping W -> -W and J_theta -> -J_theta!
            rev_idx = np.array([(RING_RESERVOIRS - k) % RING_RESERVOIRS for k in range(RING_RESERVOIRS)], dtype=int)
            for attr in ("x", "u1", "u2", "theta", "v"):
                arr = getattr(self.room, attr)
                setattr(self.room, attr, arr[rev_idx].copy())
            self.vessels = self.vessels[rev_idx].copy()
            self.active = self.active[rev_idx].copy()
            self.provenance = [dict(self.provenance[i]) for i in rev_idx]
            self.winding_target = -self.winding_target
            # Settle 24 wave ticks in the reversed supercurrent direction
            self.advance(np.zeros((1, B.SENSORY_DIM), dtype=np.float64), ticks=24)
            comp = self.compose(query_direction=live_direction, current_breath=current_breath)
            return {"gesture": g, "direction": comp["direction"], "strength": self.max_strength * 0.92 * self.coupling_gain_scale(), "telemetry": dict(self.last_telemetry)}

        if g == "listen":
            self.ambient_gain_level = min(3, self.ambient_gain_level + 1)
            self._update_telemetry(j_samples=None)
            d_lh_now = self._compose_lighthouse_direction()
            d_base = d_lh_now if np.any(d_lh_now) else self._ambient_shimmer_direction()
            d_echo = B.unit(0.55 * d_base + 0.45 * self._ambient_shimmer_direction())
            return {"gesture": g, "direction": d_echo.tolist(), "strength": self.max_strength * 0.85, "telemetry": dict(self.last_telemetry)}

        if g == "dampen":
            self.ambient_gain_level = max(-3, self.ambient_gain_level - 1)
            self._update_telemetry(j_samples=None)
            d_echo = self._compose_lighthouse_direction()
            c_gain = self.coupling_gain_scale()
            return {"gesture": g, "direction": d_echo.tolist() if c_gain > 0.0 else [], "strength": self.max_strength * c_gain, "coupling_gain": c_gain, "telemetry": dict(self.last_telemetry)}

        if g == "rest":
            rest_rec = self.sovereign_rest_until_crest(
                current_breath=current_breath,
                min_ticks=280 if current_breath <= 2 else 480,
                max_ticks=520 if current_breath <= 2 else 1200,
                chunk_ticks=40,
            )
            comp = self.compose(query_direction=live_direction)
            return {
                "gesture": "rest",
                "direction": comp["direction"],
                "strength": self.max_strength * 0.75,
                "rest": rest_rec,
                "telemetry": dict(self.last_telemetry),
            }

        if g == "archive":
            # Consolidate (`R -> L` valve pulse) live_direction into the antipodal dark-shielded seat + 1.8x Bragg grating
            if live_direction is not None and np.any(live_direction):
                d_live = B.unit(live_direction)
                self.vessels[antipode_seat] = d_live.copy()
                self.active[antipode_seat] = True
                self.provenance[antipode_seat] = {int(current_breath): 1.0}
                raw16 = self.raw_16(d_live)
                v16 = B.unit(raw16)
                uk6 = self.spin6_wave(v16)
                zv3 = self._etch_darkfield_grating(raw16, d_live, v16, 1.8)
                self.crystal_h = CRYSTAL_DECAY * self.crystal_h + 1.8 * zv3 * np.conj(uk6)
                self.stored_gratings.append((int(current_breath), uk6, v16))
                self.content_gratings.append((int(current_breath), uk6, raw16, d_live.copy(), 1.8))
            self._update_telemetry(j_samples=None)
            comp = self.compose(query_direction=live_direction)
            return {"gesture": g, "direction": comp["direction"], "strength": self.max_strength * 0.70, "telemetry": dict(self.last_telemetry)}

        # `ping` or `recall`: illuminate the 19^3 Spin-+6 Bragg crystal with `live_direction` (when present)
        # to diffract the matching historical memory AND blend with the antipodal dark-shielded archive vessel!
        d_anti = B.unit(self.vessels[antipode_seat]) if self.active[antipode_seat] else self._compose_lighthouse_direction()
        q_vec = B.unit(live_direction) if (live_direction is not None and np.any(live_direction)) else d_anti
        bragg_hit = self.query_bragg_resonance(q_vec, current_breath=current_breath, min_gap=1)
        if bragg_hit["active"] and bragg_hit["direction"]:
            d_bragg = np.asarray(bragg_hit["direction"], dtype=np.float64)
            d_out = B.unit(0.75 * d_bragg + 0.25 * d_anti) if np.any(d_anti) else d_bragg
        elif self.stored_gratings and np.any(d_anti):
            q16 = self.encode_16(d_anti, update_adaptation=False)
            uq6 = self.spin6_wave(q16)
            v_hat = np.einsum("zyx,vzyx->v", uq6 * self.crystal_h, np.conj(self.bv3)).real
            d_bragg = self.decode_16(v_hat)
            d_out = B.unit(0.50 * d_anti + 0.50 * d_bragg) if np.any(d_bragg) else d_anti
        else:
            d_out = d_anti if np.any(d_anti) else self._ambient_shimmer_direction()
        self._update_telemetry(j_samples=None)
        return {
            "gesture": g,
            "direction": d_out.tolist(),
            "strength": self.max_strength * 0.95,
            "matched_breath": bragg_hit.get("matched_breath"),
            "resonance": bragg_hit.get("resonance", 0.0),
            "crystal_fidelity": bragg_hit.get("crystal_fidelity"),
            "telemetry": dict(self.last_telemetry),
        }
