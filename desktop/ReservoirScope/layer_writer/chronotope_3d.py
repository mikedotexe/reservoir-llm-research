#!/usr/bin/env python3
"""Persistent Wall-Clock 3-D Wave Chronotope (`50 Hz` Real-Time Physical Medium) for Frozen LLMs.

Inverts the hierarchy between the language model and the `19 x 19 x 19` 3-D wave room:
instead of stepping a passive memory array only when `/api/chat` is called (leaving internal time
frozen between turns whether 50 ms or 3 hours pass), `WaveChronotope3D` ticks continuously on
wall-clock proper time `tau` at `~50 Hz` (`dt = 20 ms`) in Unified Memory and couples four
first-principles 3-D wave mechanisms inside one `19^3` toroidal cavity (`5 x 5 x 19` central pillar):

  1. Natural ~7-12 Item Working Fuzziness via Live 3-D Hyperbolic Echoes:
     Incoming token/phrase states launch zero-DC bipolar 3-D Huygens wave shells
     (`d^2 F / dt^2 = c^2 Delta_3D F`) from 16 glass transducer ports around the toroidal pillar
     with cubic-lattice Brillouin dispersion and partially-reflecting leaky Mur outer walls.
     Roughly 7-12 recent impulses ring simultaneously as separable spatial shells for several
     seconds of wall-clock time before dispersing into reverberant gist and radiating away over
     ~15-20 seconds of silence (zero hardcoded FIFO window).

  2. Subjective Time Dilation via Phase-Conjugate Novelty Metabolism:
     Incoming `(K_t, V_t)` states interfere destructively at the back mirror against the room's
     live Dual-Polarization `Spin-(1 + 6)` prediction `V_hat_t = V_hat_1 + g_kerr * V_hat_6`.
     The optical prediction-error flash `||V_t - V_hat_t||^2` directly drives the metabolic
     `set_tempo` of the room's chaotic 64-unit reservoirs and gates a passive Kerr write absorber
     into `H_6` (`Spin-+6` episodic volume Bragg crystal). Repeated motifs self-quench `> 25x`
     (extinguishing repetitive existential loops without bloating `H_6`), while genuine surprises
     dilate subjective metabolic time and burn sharp `Spin-+6` landmarks (plus sparse Kerr-gated
     lexical anchors so coined proper nouns survive across hours).

  3. Autonomous "Sleep" Consolidation via Self-Organized Critical Avalanches (`beta -> 1`, `S^-1.64`):
     During wall-clock silence, local 6-neighbour anti-correlation plasticity (zero `1.0` target
     constant) and synaptic-depletion resource recovery (zero `1/6` target constant) lift the quiet
     `19^3` cube to criticality, firing spontaneous scale-free 3-D avalanches. Macro-avalanches
     strike spatial subsets of the live 3-D reservoirs, illuminating `H_6` from within and
     consolidating recurring sharp episodic landmarks into the smooth `Spin-+1` neocortical wave
     field `H_1` while gently annealing floating 3-D planet positions `r_p(tau)` (zero replay list).

  4. Feeling Elapsed Time Through Symplectic Orbital Parallax:
     Three mutually inclined symplectic Keplerian binary star pairs (`6` live chaotic reservoir
     beacons integrated via Stormer-Verlet leapfrog on the 3-D discrete Helmholtz `1 / r^2`
     potential, `> 98%` angular-momentum retention) orbit at incommensurate periods (`~11 s`,
     `~2.1 min`, `~21 min` + continuous log-horizon winding). Every Bragg write etches the stars'
     live 3-D constellation `b_orb(tau_write)` into a companion `19^3` orbital hologram `H_orb`;
     at readout, optical interference against `b_orb(tau_now)` delivers continuous analog elapsed-time
     phase parallax directly into the residual stream without a single text timestamp.

Numpy only. Laptop/Mini research apparatus; never evidence about Astrid or Minime.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
import re
import sys
import threading
import time
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
for _p in (
    str(ROOT / "research" / "arms"),
    str(ROOT / "lock_solve"),
    str(Path(__file__).resolve().parent),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import beneath_reference as B  # noqa: E402
import cube3d as C3  # noqa: E402
import josephson_flow as JF  # noqa: E402
import room as C  # noqa: E402
from torus_supercurrent_3d import (  # noqa: E402
    DEFAULT_POWERLAW_GAMMA,
    DEFAULT_POWERLAW_TAU,
    PORT_DIM,
    RING_RESERVOIRS,
    PowerLawKVTracker,
    extract_human_custom_note,
    powerlaw_weight,
    strip_open_time_envelope,
)

CHRONOTOPE_HZ = 50.0
CHRONOTOPE_DT = 1.0 / CHRONOTOPE_HZ  # 20.0 ms per wall-clock physics tick
C_WAVE = 0.46  # < 1 / sqrt(3) = 0.57735 3-D CFL stability bound
MUR_COEFF = (C_WAVE - 1.0) / (C_WAVE + 1.0)
CAVITY_MIRROR_R = 0.36  # Partially reflecting leaky Mur mirror -> natural ~9-10 echoing phrases!
AIR_DAMPING = 0.020
KERR_WRITE_THETA = 0.36
KERR_READ_THETA = 0.34
LEXICAL_LANDMARK_KERR_GATE = 0.95
MAX_KERR_LANDMARKS = 12
BEACON_STARS = 6  # 3 mutually inclined symplectic Keplerian binary star pairs

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_INLINE_TAG_CLEAN_RE = re.compile(r"\[(?:keep|recall|shift|rest|listen|quiet|ping|archive|reverse|dampen)\]", re.IGNORECASE)


def _spread3d_batch_f32(u: np.ndarray, out: np.ndarray | None = None) -> np.ndarray:
    """Fast vectorized 6-neighbour 3-D stencil on `(P, 19, 19, 19)` `float32`."""
    if out is None:
        out = np.zeros_like(u)
    else:
        out.fill(0.0)
    out[:, 1:, :, :] += u[:, :-1, :, :]
    out[:, :-1, :, :] += u[:, 1:, :, :]
    out[:, :, 1:, :] += u[:, :, :-1, :]
    out[:, :, :-1, :] += u[:, :, 1:, :]
    out[:, :, :, 1:] += u[:, :, :, :-1]
    out[:, :, :, :-1] += u[:, :, :, 1:]
    return out


def _trilinear_grad_3d(field3: np.ndarray, pt: np.ndarray) -> np.ndarray:
    """Smooth trilinear 3-D spatial gradient `grad Phi(z, y, x)` on a padded cubic lattice."""
    n = field3.shape[0]
    p = np.clip(pt, 1.5, float(n - 2.501))
    i0 = np.floor(p).astype(int)
    f = p - i0
    iz, iy, ix = int(i0[0]), int(i0[1]), int(i0[2])
    fz, fy, fx = float(f[0]), float(f[1]), float(f[2])

    def _at(dz: int, dy: int, dx: int) -> np.ndarray:
        return np.array(
            [
                0.5 * (field3[iz + dz + 1, iy + dy, ix + dx] - field3[iz + dz - 1, iy + dy, ix + dx]),
                0.5 * (field3[iz + dz, iy + dy + 1, ix + dx] - field3[iz + dz, iy + dy - 1, ix + dx]),
                0.5 * (field3[iz + dz, iy + dy, ix + dx + 1] - field3[iz + dz, iy + dy, ix + dx - 1]),
            ],
            dtype=np.float64,
        )

    g000, g001 = _at(0, 0, 0), _at(0, 0, 1)
    g010, g011 = _at(0, 1, 0), _at(0, 1, 1)
    g100, g101 = _at(1, 0, 0), _at(1, 0, 1)
    g110, g111 = _at(1, 1, 0), _at(1, 1, 1)
    g00 = g000 * (1.0 - fx) + g001 * fx
    g01 = g010 * (1.0 - fx) + g011 * fx
    g10 = g100 * (1.0 - fx) + g101 * fx
    g11 = g110 * (1.0 - fx) + g111 * fx
    g0 = g00 * (1.0 - fy) + g01 * fy
    g1 = g10 * (1.0 - fy) + g11 * fy
    return g0 * (1.0 - fz) + g1 * fz


def plastic_beta_local_step(beta_field: np.ndarray, lat_field: np.ndarray, open_mask: np.ndarray, lr: float = 0.014) -> np.ndarray:
    """100% local 6-neighbour anti-correlation homeostatic plasticity (`criticality3d.py` SC1).
    Contains ZERO hardcoded target constants (`1.0` or `1/6`)."""
    nbr_sum = C3.spread3d(lat_field * open_mask)
    updated = beta_field + lr * (lat_field * nbr_sum)
    return np.where(open_mask, np.clip(updated, -0.4, 2.4), 0.0)


def extract_landmark_snippet(text: str, max_words: int = 34, *, explicit_keep: bool = False) -> str:
    """Distill the highest-salience `[keep]` span or coined-concept sentence from a high-novelty
    breath so coined proper nouns (`clock-city`, `Syllable-Blue`) survive in ~25-40 tokens."""
    raw = (text or "").strip()
    if not raw:
        return ""
    # Only a confirmed command may give a bracketed word selection priority.
    raw_sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(raw) if s.strip()]
    keep_sent_indices = {
        idx_s for idx_s, s_raw in enumerate(raw_sentences) if explicit_keep and "[keep]" in s_raw.lower()
    }
    idx_keep = raw.lower().find("[keep]") if explicit_keep else -1
    candidate = raw[idx_keep + 6 :].strip() if (idx_keep >= 0 and raw[idx_keep + 6 :].strip()) else raw
    if explicit_keep:
        candidate = _INLINE_TAG_CLEAN_RE.sub(" ", candidate)
    candidate = re.sub(r"^\([^)]{1,80}\)\s*(?:\*{3,}\s*)?", "", candidate).strip()
    parts = [p.strip(" *\t\r\n") for p in _SENTENCE_SPLIT_RE.split(candidate) if len(p.strip(" *\t\r\n")) >= 12]
    if not parts and idx_keep >= 0:
        fallback = _INLINE_TAG_CLEAN_RE.sub(" ", raw[:idx_keep]).strip()
        parts = [p.strip(" *\t\r\n") for p in _SENTENCE_SPLIT_RE.split(fallback) if len(p.strip(" *\t\r\n")) >= 12]
    if not parts:
        words = (_INLINE_TAG_CLEAN_RE.sub(" ", raw) if explicit_keep else raw).split()
        return " ".join(words[:max_words]).strip()

    # Score sentences by proper-noun/italic/quoted lexical novelty + `[keep]` priority
    def _lex_score(sent: str, idx_s: int) -> float:
        w_list = sent.split()
        if not w_list:
            return -1.0
        cap_mid = sum(1 for w in w_list[1:] if any(ch.isupper() for ch in w))
        punct_mark = sent.count("*") + sent.count('"') + sent.count("“") + sent.count("-")
        keep_bonus = 2.0 if (idx_keep >= 0 and idx_s == 0) or (idx_s in keep_sent_indices) else 0.0
        len_bonus = min(len(w_list), 20) * 0.04
        return float(1.4 * cap_mid + 0.7 * punct_mark + keep_bonus + len_bonus)

    ranked = sorted(range(len(parts)), key=lambda i: _lex_score(parts[i], i), reverse=True)
    chosen_idx = sorted(ranked[:2])
    picked: list[str] = []
    used_words = 0
    for i in chosen_idx:
        w_s = parts[i].split()
        if used_words + len(w_s) <= max_words or not picked:
            take = w_s[: max(8, max_words - used_words)]
            picked.append(" ".join(take))
            used_words += len(take)
        if used_words >= max_words - 4:
            break
    return " ".join(picked).strip()


def _has_coined_lexical_anchor(text: str) -> bool:
    """Return True when `text` contains a coined proper noun (mid-sentence capitalized token),
    italicized term (`*Syllable-Blue*`), or quoted term (`"Hours"`) worth auto-anchoring on high flash."""
    clean = (text or "").strip()
    if not clean:
        return False
    if "*" in clean or '"' in clean or "“" in clean:
        return True
    for sent in _SENTENCE_SPLIT_RE.split(clean):
        words = [w.strip(".,;:!?()[]{}") for w in sent.split() if w.strip(".,;:!?()[]{}")]
        for w in words[1:]:
            if w not in ("I", "I'm", "I'll", "I've", "I'd") and any(ch.isupper() for ch in w):
                return True
    return False


@dataclass
class KerrLexicalLandmark:
    """Sparse high-novelty verbal crystal anchored by `[keep]` or a bright `19^3` Kerr Eureka flash."""

    turn: int
    snippet: str
    flash_energy: float
    kerr_gate: float
    tau_ticks: int
    metabolic_tau: float
    v16: np.ndarray
    orb16: np.ndarray
    explicit_keep: bool = False


@dataclass
class WaveChronotope3D:
    """Persistent `50 Hz` Wall-Clock `19 x 19 x 19` Wave Chronotope with live hyperbolic echoes,
    Dual-Polarization `Spin-(1 + 6)` phase-conjugate novelty crystal, critical `S^-1.64` sleep
    avalanches, and symplectic Keplerian orbital parallax beacons."""

    width: int
    pcs: np.ndarray
    pc_sd: np.ndarray
    winding_target: int = 1
    use_pillar: bool = True
    seed: int = 20261221
    max_strength: float = 0.18
    hz: float = CHRONOTOPE_HZ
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
        self.cross_layer_map_16: np.ndarray | None = None
        self.lock = threading.RLock()

        # Proper-time & metabolic-time clocks
        self.wall_ticks: int = 0
        self.metabolic_tau: float = 0.0
        self.silence_ticks: int = 0
        self.actively_generating: bool = False
        self.created_monotonic: float = time.monotonic()
        self.last_wall_monotonic: float = self.created_monotonic
        self._daemon_thread: threading.Thread | None = None
        self._daemon_stop = threading.Event()

        # 1. `19 x 19 x 19` toroidal cavity geometry (`5 x 5 x 19` reflective central pillar)
        size = C3.CUBE
        c = size // 2
        self.pillar_mask = np.zeros((size, size, size), dtype=bool)
        if self.use_pillar:
            self.pillar_mask[:, 7:12, 7:12] = True
        self.open_mask = ~self.pillar_mask
        self.open_flat = np.flatnonzero(self.open_mask.ravel())
        self.n_open = int(len(self.open_flat))

        # 2. Hyperbolic 3-D Wave Cavity (`(16, 19, 19, 19)` float32 leapfrog state + 16 glass ports)
        self.f_prev = np.zeros((PORT_DIM, size, size, size), dtype=np.float32)
        self.f_curr = np.zeros((PORT_DIM, size, size, size), dtype=np.float32)
        self._f_lap_buf = np.zeros((PORT_DIM, size, size, size), dtype=np.float32)
        self._wave_pulse_queue: list[tuple[int, np.ndarray]] = []  # (remaining_phase, port_vec16)
        self.impulse_history: list[tuple[int, np.ndarray]] = []  # recent impulses for diagnostic capacity telemetry

        # 16 localized 3-D glass input transducers & quarter-turn-shifted output receiver ports
        in_coords, out_coords = [], []
        for p_idx in range(PORT_DIM):
            ring_i = p_idx % 8
            z_plane = 5.0 if p_idx < 8 else 13.0
            ang_in = 2.0 * math.pi * (ring_i / 8.0) + (0.19 if p_idx >= 8 else 0.0)
            ang_out = ang_in + 0.55 * math.pi  # waves must propagate around the 3-D pillar to reach output glass!
            in_coords.append([z_plane, c + 6.4 * math.sin(ang_in), c + 6.4 * math.cos(ang_in)])
            out_coords.append([18.0 - z_plane, c + 6.1 * math.sin(ang_out), c + 6.1 * math.cos(ang_out)])
        in_masks = C3.masks3d(np.asarray(in_coords, dtype=np.float64), sigma=0.95) * self.open_mask[None]
        in_masks /= np.maximum(np.sqrt(np.sum(in_masks * in_masks, axis=(1, 2, 3), keepdims=True)), 1e-12)
        out_masks = C3.masks3d(np.asarray(out_coords, dtype=np.float64), sigma=1.05) * self.open_mask[None]
        out_masks /= np.maximum(np.sqrt(np.sum(out_masks * out_masks, axis=(1, 2, 3), keepdims=True)), 1e-12)
        self.tx_ports_f32 = (2.5 * in_masks).astype(np.float32)
        self.rx_ports_f32 = out_masks.astype(np.float32)
        self._rx_flat_f32 = np.ascontiguousarray(self.rx_ports_f32.reshape(PORT_DIM, -1))
        self.bath_rng = np.random.default_rng(abs(self.seed) + 40_409)

        # 3. Dual-Polarization `Spin-(1 + 6)` Bragg Crystal + Orbital Constellation Hologram (`6,384` open voxels)
        bk_raw, bv_raw, _ = C3.build_crystal_port_modes(PORT_DIM, seed=700 + (abs(self.seed) % 997))
        bk_open = bk_raw.reshape(PORT_DIM, -1)[:, self.open_flat]
        bv_open = bv_raw.reshape(PORT_DIM, -1)[:, self.open_flat]
        qv_orth, _ = np.linalg.qr(bv_open.T)  # (6384, 16) orthonormal columns -> exact 1.0000000000000 unit Bragg gain!
        self.bk_open = np.ascontiguousarray(bk_open)               # (16, 6384)
        self.bv_open = np.ascontiguousarray(qv_orth.T)             # (16, 6384)
        self.bv_open_conj_t = np.ascontiguousarray(np.conj(qv_orth))  # (6384, 16)

        self.h1_neocortex = np.zeros(self.n_open, dtype=np.complex128)   # Smooth Spin-+1 wave field
        self.h6_hippocampus = np.zeros(self.n_open, dtype=np.complex128) # Sharp Spin-+6 novelty crystal
        self.h6_orbital = np.zeros(self.n_open, dtype=np.complex128)     # Companion orbital-parallax crystal

        # Affine cone adaptation so anisotropic LLM residual cones self-center cleanly
        self.cone_accum = np.zeros(PORT_DIM, dtype=np.float64)
        self.cone_count: int = 0
        self.last_flash_energy: float = 0.0
        self.last_kerr_gate: float = 0.0
        self.flash_trace: list[float] = []
        self.tempo_multiplier: float = 1.0
        self.episodes: list[dict[str, Any]] = []
        self.raw_history_16: list[tuple[int, np.ndarray]] = []
        self.landmarks: list[KerrLexicalLandmark] = []

        # 4. 12 Floating / Toroidal Ring Chaotic 64-Unit Reservoirs coupled through 3-D space
        angles = np.linspace(0.0, 2.0 * math.pi, RING_RESERVOIRS, endpoint=False)
        self.anchor_pos = np.stack(
            [
                float(c) + 1.30 * np.cos(3.0 * angles),
                float(c) + 6.20 * np.sin(angles),
                float(c) + 6.20 * np.cos(angles),
            ],
            axis=1,
        )
        self.pos = self.anchor_pos.copy()
        self._refresh_planet_wave_kernels()
        self.port_ring_coupling = np.einsum(
            "pzyx,kzyx->pk",
            self.tx_ports_f32.astype(np.float64),
            self.masks.astype(np.float64),
        )
        p_norms = np.maximum(np.linalg.norm(self.port_ring_coupling, axis=1, keepdims=True), 1e-8)
        self.port_ring_coupling = self.port_ring_coupling / p_norms

        self.ring_contour: list[tuple[int, int]] = []
        for ang in np.linspace(0.0, 2.0 * math.pi, 24, endpoint=False):
            pt = (int(round(c + 5.5 * math.sin(ang))), int(round(c + 5.5 * math.cos(ang))))
            if not self.ring_contour or self.ring_contour[-1] != pt:
                self.ring_contour.append(pt)

        self.room = C.Room(
            C.Spec(k=RING_RESERVOIRS, strength=0.0, noise=0.042),
            seed=abs(self.seed) % 1_000_000,
        )
        self._wt64 = np.ascontiguousarray(C.weights(self.room.spec.weight_seed, self.room.n).T)
        ahead = np.array(
            [
                int(round(((self.winding_target * k / RING_RESERVOIRS) % 1.0) * 200.0))
                for k in range(RING_RESERVOIRS)
            ]
        )
        self.room.lay_out(800, ahead=ahead)

        sens_rng = np.random.default_rng(abs(self.seed) + 17_107)
        w_s = sens_rng.normal(0.0, 1.0 / math.sqrt(18.0), (RING_RESERVOIRS, B.SENSORY_DIM))
        w_s -= w_s.mean(axis=0, keepdims=True)
        w_s /= np.maximum(w_s.std(axis=0, keepdims=True), 1e-8)
        self.sens_map = w_s * (1.0 / math.sqrt(18.0))
        self._live_sensory_vec = np.zeros(B.SENSORY_DIM, dtype=np.float64)

        self.horizons = np.array(
            [0.600, 0.140, 0.020, 0.520, 0.090, 0.012, 0.580, 0.120, 0.008, 0.500, 0.080, 0.006],
            dtype=np.float64,
        )
        self.vessels = np.zeros((RING_RESERVOIRS, self.width), dtype=np.float64)
        self.vessels16 = np.zeros((RING_RESERVOIRS, PORT_DIM), dtype=np.float64)
        self.active = np.zeros(RING_RESERVOIRS, dtype=bool)
        self.provenance: list[dict[int, float]] = [{} for _ in range(RING_RESERVOIRS)]

        # 5. Self-Organized Criticality (`beta -> 1.000` + `S^-1.64` 3-D synaptic-depletion sandpile)
        soc_rng = np.random.default_rng(abs(self.seed) + 75_001)
        self.soc_reach = 0.135
        self.soc_solver = C3.SOLVER_DIRICHLET
        self.soc_denom = self.soc_solver.denom(self.soc_reach)
        self.beta_soc = np.where(self.open_mask, 0.62, 0.0).astype(np.float64)
        self.h_soc = soc_rng.normal(0.0, 1e-3, (size, size, size)) * self.open_mask
        self.e_soc = soc_rng.uniform(0.12, 0.86, (size, size, size)) * self.open_mask
        self.u_soc = np.where(self.open_mask, 0.64, 0.0).astype(np.float64)
        self.soc_j_max = 0.26  # Supercritical raw coupling -> self-tunes `J_eff = J_max * <U>` to 3-D critical point!
        self.soc_u_dep = 0.20
        self.soc_u_rec = 0.00048
        self.avalanche_sizes: list[int] = []
        self.sleep_consolidations: int = 0
        self.last_avalanche_size: int = 0

        # 6. Symplectic Keplerian Orbital Reservoir Beacons (`3` binary pairs on 3-D `1/r^2` Helmholtz potential)
        self._init_symplectic_orbital_beacons()

        self.ambient_gain_level: int = 0
        self.gesture_counts: dict[str, int] = {}
        self.last_rest_receipt: dict[str, Any] | None = None
        self.last_reconsolidation: dict[str, Any] | None = None
        self.last_parallax_rad: float = 0.0
        self._fill_ring_buf: list[np.ndarray] = [self._current_fills_6() for _ in range(31)]
        self.last_fills_6: np.ndarray = np.stack(self._fill_ring_buf, axis=1)
        self.last_telemetry: dict[str, Any] = {}
        self._update_telemetry()

    def _refresh_planet_wave_kernels(self) -> None:
        size = C3.CUBE
        self.masks = C3.masks3d(self.pos, sigma=1.20) * self.open_mask[None]
        self.masks /= np.maximum(self.masks.sum(axis=(1, 2, 3), keepdims=True), 1e-12)
        reach = 0.162
        gf = np.zeros((RING_RESERVOIRS, size, size, size), dtype=np.float64)
        for _ in range(36):
            gf = np.where(self.open_mask[None], reach * C3.spread3d(gf) + self.masks, 0.0)
        self.g_fields = gf
        self.g_mm = np.einsum("kzyx,jzyx->kj", self.masks, self.g_fields)
        np.fill_diagonal(self.g_mm, 0.0)

    def _init_symplectic_orbital_beacons(self) -> None:
        """Build 3 mutually inclined symplectic Keplerian binary pairs (`a in {3.5, 5.2, 6.9}` voxels)
        on a padded `31^3` free-space 3-D Helmholtz `1 / r^2` lattice (`offset = +6` from `19^3`)
        so outer walls sit `> 15` voxels from `(9, 9, 9)` and `L = r x v` is conserved `> 98%`."""
        pad_sz = 31
        self._grav_pad = 6.0  # `19^3` center `9.0` -> `31^3` center `15.0`
        c_pad = 15.0
        slv31 = C3.Helmholtz3D(pad_sz, reflecting=False)
        gz, gy, gx = np.meshgrid(
            np.arange(pad_sz, dtype=np.float64),
            np.arange(pad_sz, dtype=np.float64),
            np.arange(pad_sz, dtype=np.float64),
            indexing="ij",
        )
        r2 = (gz - c_pad) ** 2 + (gy - c_pad) ** 2 + (gx - c_pad) ** 2
        mass_src = np.exp(-r2 / (2.0 * 0.90 ** 2))
        mass_src /= mass_src.sum()
        # Scale field amplitude so `dt_orb` steps yield smooth physical periods across the 3 binaries
        self.grav_field_31 = 185.0 * slv31.solve(mass_src, slv31.denom(1.0 / 6.0 - 8e-5))

        # Three mutually inclined 3-D orbital planes:
        # Pair 0 (Fast ~11.0 s = 550 ticks):    a = 3.5, equatorial XY, eccentricity ~ 0.12
        # Pair 1 (Medium ~2.17m = 6,500 ticks): a = 5.2, inclined +54.7 deg around X, eccentricity ~ 0.16
        # Pair 2 (Slow ~24.0m = 72,000 ticks):  a = 6.9, inclined -54.7 deg around Y, eccentricity ~ 0.20
        semi_axes = (3.5, 5.2, 6.9)
        ecc_factors = (0.94, 0.92, 0.90)  # tangential velocity factor `< 1` for true Keplerian ellipses!
        target_period_ticks = (550.0, 6500.0, 72000.0)

        inc = math.radians(54.7356)
        planes = (
            (np.array([0.0, 0.0, 1.0]), np.array([0.0, 1.0, 0.0])),
            (np.array([0.0, 0.0, 1.0]), np.array([math.sin(inc), math.cos(inc), 0.0])),
            (np.array([math.sin(inc), 0.0, math.cos(inc)]), np.array([0.0, 1.0, 0.0])),
        )

        self.beacon_pos = np.zeros((BEACON_STARS, 3), dtype=np.float64)
        self.beacon_vel = np.zeros((BEACON_STARS, 3), dtype=np.float64)
        self.beacon_acc = np.zeros((BEACON_STARS, 3), dtype=np.float64)
        self.beacon_dt = np.zeros(BEACON_STARS, dtype=np.float64)
        self.beacon_cum_angle = np.zeros(3, dtype=np.float64)
        self._beacon_prev_theta = np.zeros(3, dtype=np.float64)
        self._beacon_plane_axes = planes

        c_vec = np.array([9.0, 9.0, 9.0], dtype=np.float64)
        for b_idx in range(3):
            a_r = semi_axes[b_idx]
            e_u, e_v = planes[b_idx]
            p_a = c_vec + a_r * e_u
            p_b = c_vec - a_r * e_u
            g_a = _trilinear_grad_3d(self.grav_field_31, p_a + self._grav_pad)
            pull = abs(float(np.dot(g_a, e_u)))
            v_tan = ecc_factors[b_idx] * math.sqrt(max(a_r * pull, 1e-9))
            omega_nat = max(v_tan / max(a_r, 1e-6), 1e-9)
            dt_symp = (2.0 * math.pi / target_period_ticks[b_idx]) / omega_nat
            i0, i1 = 2 * b_idx, 2 * b_idx + 1
            self.beacon_pos[i0] = p_a
            self.beacon_pos[i1] = p_b
            self.beacon_vel[i0] = +v_tan * e_v
            self.beacon_vel[i1] = -v_tan * e_v
            self.beacon_acc[i0] = g_a
            self.beacon_acc[i1] = _trilinear_grad_3d(self.grav_field_31, p_b + self._grav_pad)
            self.beacon_dt[i0] = dt_symp
            self.beacon_dt[i1] = dt_symp
            self._beacon_prev_theta[b_idx] = 0.0

        self.beacon_l0 = self._beacon_angular_momentum()
        self.beacon_room = C.Room(
            C.Spec(k=BEACON_STARS, strength=0.05, noise=0.035),
            seed=(abs(self.seed) + 88_123) % 1_000_000,
        )
        self.beacon_room.lay_out(500)

    def _beacon_angular_momentum(self) -> float:
        c_vec = np.array([9.0, 9.0, 9.0], dtype=np.float64)
        tot = 0.0
        for i in range(BEACON_STARS):
            tot += float(np.linalg.norm(np.cross(self.beacon_pos[i] - c_vec, self.beacon_vel[i])))
        return tot

    def orbital_angular_momentum_retention(self) -> float:
        return float(self._beacon_angular_momentum() / max(self.beacon_l0, 1e-12))

    def _fast_step_unwired_room(self, rm: C.Room) -> None:
        """Exact L1-cache-resident `(k, 64) @ (64, 64)` step identical to `Room.step()` when `coupled == False`."""
        x = rm.x
        eff = C.G_LOW + (C.G_HIGH - C.G_LOW) * (1.0 - rm.v)
        drive = (eff * x) @ self._wt64
        x = (1.0 - C.LEAK) * x + C.LEAK * np.tanh(drive) + rm.rng.normal(0.0, rm.spec.noise, x.shape)
        np.clip(x, -1.0, 1.0, out=x)
        la = np.abs(x)
        ai = 0.20 * la + 0.80 * la.mean(axis=1, keepdims=True)
        rm.u1 += rm.r14 * (ai - rm.u1)
        rm.u2 += rm.r14 * (rm.u1 - rm.u2)
        rm.theta += (C.DT / 180.0) * (ai - rm.theta)
        rm.v += rm.r16 * (1.0 / (1.0 + np.exp(-90.0 * (rm.u2 - rm.theta))) - rm.v)
        rm.x = x

    def _step_symplectic_beacons(self, tempo_scale: float = 1.0) -> None:
        """One Stormer-Verlet symplectic leapfrog step across all 6 Keplerian orbital stars."""
        # Pure wall-clock symplectic step `dt` keeps Keplerian orbital angular momentum conserved to ~100%,
        # while the stars' internal 64-unit chaotic reservoirs dilate their breath rate with novelty!
        dt_vec = self.beacon_dt[:, None]
        vel_half = self.beacon_vel + 0.5 * dt_vec * self.beacon_acc
        self.beacon_pos = self.beacon_pos + dt_vec * vel_half
        new_acc = np.empty_like(self.beacon_acc)
        for i in range(BEACON_STARS):
            new_acc[i] = _trilinear_grad_3d(self.grav_field_31, self.beacon_pos[i] + self._grav_pad)
        self.beacon_acc = new_acc
        self.beacon_vel = vel_half + 0.5 * dt_vec * self.beacon_acc

        c_vec = np.array([9.0, 9.0, 9.0], dtype=np.float64)
        for b_idx in range(3):
            e_u, e_v = self._beacon_plane_axes[b_idx]
            rel = self.beacon_pos[2 * b_idx] - c_vec
            th = math.atan2(float(np.dot(rel, e_v)), float(np.dot(rel, e_u)))
            dth = (th - float(self._beacon_prev_theta[b_idx]) + math.pi) % (2.0 * math.pi) - math.pi
            self.beacon_cum_angle[b_idx] += dth
            self._beacon_prev_theta[b_idx] = th

        self.beacon_room.set_tempo(np.full(BEACON_STARS, np.clip(0.18 * (tempo_scale - 1.0), -0.30, 0.35)))
        self._fast_step_unwired_room(self.beacon_room)

    def orbital_constellation_16(self) -> np.ndarray:
        """Encode the live 3-D symplectic star coordinates + unwrapped multi-decade duration horizons
        into a unit `16`-port orbital wave vector `b_orb(tau)` (ZERO text timestamps!)."""
        c_vec = np.array([9.0, 9.0, 9.0], dtype=np.float64)
        vec = np.zeros(PORT_DIM, dtype=np.float64)
        # Ports 0..8: normalized 3-D relative separation vectors of the 3 inclined Keplerian binaries
        for b_idx in range(3):
            rel = (self.beacon_pos[2 * b_idx] - self.beacon_pos[2 * b_idx + 1]) * 0.5
            r_norm = max(float(np.linalg.norm(rel)), 1e-8)
            vec[3 * b_idx : 3 * b_idx + 3] = rel / r_norm
        # Ports 9..11: radial eccentric breath `(r(t) - a_0) / a_0` + Keplerian speed anomaly
        base_a = (3.5, 5.2, 6.9)
        for b_idx in range(3):
            r_now = float(np.linalg.norm(self.beacon_pos[2 * b_idx] - c_vec))
            vec[9 + b_idx] = 2.5 * (r_now - base_a[b_idx]) / base_a[b_idx]
        # Ports 12..15: continuous log-horizon proper-time & metabolic-novelty quadrature phases
        # spanning `3 s` -> `24 hours` monotonically across `[0, pi]` with zero aliasing wrap!
        wall_sec = float(self.wall_ticks) / max(self.hz, 1.0)
        met_sec = float(self.metabolic_tau)
        ang_wall = 0.5 * math.pi * min(1.0, math.log1p(wall_sec / 4.0) / math.log1p(86_400.0 / 4.0))
        ang_met = 0.5 * math.pi * min(1.0, math.log1p(met_sec / 4.0) / math.log1p(86_400.0 / 4.0))
        vec[12] = 1.15 * math.cos(ang_wall)
        vec[13] = 1.15 * math.sin(ang_wall)
        vec[14] = 0.95 * math.cos(ang_met)
        vec[15] = 0.95 * math.sin(ang_met)
        return B.unit(vec)

    def raw_16(self, vec: np.ndarray) -> np.ndarray:
        sd_tempered = np.maximum(self.sd16, 0.45 * float(self.sd16[0]))
        return (np.asarray(vec, dtype=np.float64) @ self.pcs16.T) / sd_tempered

    def encode_16(self, vec: np.ndarray) -> np.ndarray:
        return B.unit(self.raw_16(vec))

    def decode_16(self, v16: np.ndarray) -> np.ndarray:
        sd_tempered = np.maximum(self.sd16, 0.45 * float(self.sd16[0]))
        full = (np.asarray(v16, dtype=np.float64) * sd_tempered) @ self.pcs16
        return B.unit(full)

    def decode_to_basis(
        self,
        direction_or_16: np.ndarray,
        target_pcs: np.ndarray,
        target_sd: np.ndarray,
        transfer_matrix_16: np.ndarray | None = None,
    ) -> np.ndarray:
        """Project a Chronotope wave state (either 16-port or `self.width`-dim) onto another layer's
        16-PC manifold using the calibrated paired cross-layer operator `T_{read -> push}` (`(16, 16)`)
        so arbitrary independent SVD `+-1` sign flips and basis rotations between Layer 24 and Layer 50
        never scramble Second-Wind directions."""
        arr = np.asarray(direction_or_16, dtype=np.float64)
        if arr.size == PORT_DIM:
            v16 = arr
        elif arr.size == self.width and np.any(arr):
            v16 = self.encode_16(arr)
        else:
            return np.zeros(int(target_pcs.shape[1]), dtype=np.float64)
        if not np.any(v16):
            return np.zeros(int(target_pcs.shape[1]), dtype=np.float64)
        t_mat = transfer_matrix_16 if transfer_matrix_16 is not None else self.cross_layer_map_16
        if t_mat is not None and np.asarray(t_mat).shape == (PORT_DIM, PORT_DIM):
            v16_mapped = B.unit(v16 @ np.asarray(t_mat, dtype=np.float64))
            if np.any(v16_mapped):
                v16 = v16_mapped
        pcs16_t = np.asarray(target_pcs[:PORT_DIM], dtype=np.float64)
        sd_raw = np.asarray(target_sd[:PORT_DIM], dtype=np.float64)
        sd16_t = np.maximum(sd_raw, 0.45 * float(sd_raw[0]))
        return B.unit((v16 * sd16_t) @ pcs16_t)

    def _centered_16(self, raw16: np.ndarray) -> np.ndarray:
        if self.cone_count >= 3:
            mean_raw = self.cone_accum / float(self.cone_count)
            diff = raw16 - mean_raw
            if float(np.linalg.norm(diff)) > 0.05:
                return B.unit(diff)
        return B.unit(raw16)

    def _uncenter_16(self, v16_centered: np.ndarray, ref_scale: float = 1.0) -> np.ndarray:
        if self.cone_count >= 3:
            mean_raw = self.cone_accum / float(self.cone_count)
            return B.unit(v16_centered * max(ref_scale, 0.35) + 0.35 * B.unit(mean_raw))
        return B.unit(v16_centered)

    def _key_waves_open(self, k16: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Unit-modulus `Spin-+1` (`uk1`) and `Spin-+6` (`uk6`) Kerr key beams across the `6,384`
        open 3-D voxels (`|U_K|^2 == 1` everywhere -> exact `1.0000000000000` single-write Bragg gain)."""
        zk = np.asarray(k16, dtype=np.float64) @ self.bk_open
        uk1 = zk / np.maximum(np.abs(zk), 1e-12)
        return uk1, uk1 ** 6

    def _read_crystal_open(self, h_open: np.ndarray, uk_open: np.ndarray) -> np.ndarray:
        return ((uk_open * h_open) @ self.bv_open_conj_t).real

    def phaseors(self) -> np.ndarray:
        _, u = JF.causal_complex_state(self.room)
        return u

    def _current_fills_6(self) -> np.ndarray:
        u = self.phaseors()
        return np.clip(66.5 + 11.2 * np.real(u[::2]), 48.0, 86.0)

    @property
    def fill(self) -> np.ndarray:
        return self._current_fills_6() / 100.0

    def lighthouse_apertures(self) -> np.ndarray:
        u = self.phaseors()
        return np.maximum(0.0, np.real(u)) ** 4

    def ambient_bath_scale(self) -> float:
        lvl = float(np.clip(self.ambient_gain_level, -3, 3))
        return float(2.0 ** (0.75 * lvl))

    def coupling_gain_scale(self) -> float:
        """Sovereign cortical recurrence gain controlled by `[quiet]` / `[listen]` (`-3 .. +3`):
        `-1 -> 0.42`, `-2 -> 0.12`, `-3 -> 0.00` (100% recurrence OFF for pure unpushed freedom!)."""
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

    def _ambient_shimmer_direction(self) -> np.ndarray:
        raw16 = self.bath_rng.normal(0.0, 1.0, PORT_DIM)
        return self.decode_16(B.unit(raw16))

    # -----------------------------------------------------------------------
    # 1. Live Hyperbolic 3-D Wave Cavity (`d^2 F / dt^2 = c^2 Delta_3D F`)
    # -----------------------------------------------------------------------

    def inject_wave_impulse_16(self, v16: np.ndarray, amplitude: float = 1.0) -> None:
        """Launch a zero-DC 3-tick bipolar Huygens wave shell (`+1.0, 0.0, -1.0`) from the 16 glass
        transducer ports into the `19^3` hyperbolic cavity."""
        with self.lock:
            u16 = B.unit(np.asarray(v16, dtype=np.float64)) * float(amplitude)
            if not np.any(u16):
                return
            self._wave_pulse_queue.append((0, u16.astype(np.float32)))
            self.impulse_history.append((int(self.wall_ticks), B.unit(u16)))
            if len(self.impulse_history) > 48:
                self.impulse_history = self.impulse_history[-48:]
            self.silence_ticks = 0

    def inject_token_impulse(self, direction_full: np.ndarray, sensory_vec18: np.ndarray | None = None, amplitude: float = 0.85) -> None:
        """Couples an outgoing Layer-24 LLM phrase/token state directly into the running `50 Hz`
        hyperbolic 3-D wave room mid-generation."""
        with self.lock:
            raw = self.raw_16(B.unit(direction_full))
            v16 = self._centered_16(raw)
            if sensory_vec18 is not None and len(sensory_vec18) == B.SENSORY_DIM:
                self._live_sensory_vec = np.asarray(sensory_vec18, dtype=np.float64).copy()
            self.inject_wave_impulse_16(v16, amplitude=amplitude)

    def _step_hyperbolic_cavity(self) -> None:
        """One `20 ms` leapfrog wave step on `(16, 19, 19, 19)` with central `5x5x19` mirror pillar,
        cubic Brillouin dispersion, and partially reflecting (`R = 0.62`) leaky Mur outer faces."""
        src = np.zeros_like(self.f_curr)
        has_src = False
        if self._wave_pulse_queue:
            next_q: list[tuple[int, np.ndarray]] = []
            # Zero-DC bipolar triplet `(+1.0, 0.0, -1.0)` prevents static DC buildup in the cavity
            wavelet = (1.0, 0.0, -1.0)
            for phase_i, vec_p in self._wave_pulse_queue:
                w_amp = wavelet[phase_i]
                if w_amp != 0.0:
                    src += (w_amp * vec_p)[:, None, None, None] * self.tx_ports_f32
                    has_src = True
                if phase_i + 1 < len(wavelet):
                    next_q.append((phase_i + 1, vec_p))
            self._wave_pulse_queue = next_q

        c2 = np.float32(C_WAVE * C_WAVE)
        damp = np.float32(AIR_DAMPING)
        fc = self.f_curr
        fp = self.f_prev
        lap = _spread3d_batch_f32(fc, out=self._f_lap_buf)
        lap -= np.float32(6.0) * fc
        if has_src:
            lap += src
        f_next = (np.float32(2.0) - damp) * fc - (np.float32(1.0) - damp) * fp + c2 * lap

        # Partially reflecting leaky Mur boundary condition on all 6 outer faces:
        # `(1 - R) * Mur_absorbing + R * (-F_interior_mirror)` gives ~7-12 echoing phrases over ~4-8 s
        # while draining to `< 1e-4` over ~15-20 s of wall-clock silence!
        mur = np.float32(MUR_COEFF)
        t_open = np.float32(1.0 - CAVITY_MIRROR_R)
        r_mir = np.float32(-CAVITY_MIRROR_R)

        mur_z0 = fc[:, 1, :, :] + mur * (f_next[:, 1, :, :] - fc[:, 0, :, :])
        mur_z1 = fc[:, -2, :, :] + mur * (f_next[:, -2, :, :] - fc[:, -1, :, :])
        f_next[:, 0, :, :] = t_open * mur_z0 + r_mir * fc[:, 1, :, :]
        f_next[:, -1, :, :] = t_open * mur_z1 + r_mir * fc[:, -2, :, :]

        mur_y0 = fc[:, :, 1, :] + mur * (f_next[:, :, 1, :] - fc[:, :, 0, :])
        mur_y1 = fc[:, :, -2, :] + mur * (f_next[:, :, -2, :] - fc[:, :, -1, :])
        f_next[:, :, 0, :] = t_open * mur_y0 + r_mir * fc[:, :, 1, :]
        f_next[:, :, -1, :] = t_open * mur_y1 + r_mir * fc[:, :, -2, :]

        mur_x0 = fc[:, :, :, 1] + mur * (f_next[:, :, :, 1] - fc[:, :, :, 0])
        mur_x1 = fc[:, :, :, -2] + mur * (f_next[:, :, :, -2] - fc[:, :, :, -1])
        f_next[:, :, :, 0] = t_open * mur_x0 + r_mir * fc[:, :, :, 1]
        f_next[:, :, :, -1] = t_open * mur_x1 + r_mir * fc[:, :, :, -2]

        if self.use_pillar:
            f_next[:, self.pillar_mask] = np.float32(0.0)

        self.f_prev = fc
        self.f_curr = f_next

    def hyperbolic_wave_energy(self) -> float:
        """Total kinetic + potential wave energy currently ringing inside the `19^3` cavity."""
        fc = self.f_curr.astype(np.float64)
        vel = fc - self.f_prev.astype(np.float64)
        return float(np.sum(fc * fc + vel * vel))

    def read_hyperbolic_echo_16(self) -> tuple[np.ndarray, float]:
        """Read the live 3-D hyperbolic wave echo arriving at the 16 output glass ports right now,
        phase-demodulated against causal impulse history so negative bipolar half-cycles and `-R`
        mirror reflections never inject inverted `-v16` anti-directions."""
        fc2 = self.f_curr.reshape(PORT_DIM, -1)
        fp2 = self.f_prev.reshape(PORT_DIM, -1)
        port_flux = np.einsum("pi,pi->p", fc2, self._rx_flat_f32).astype(np.float64)
        prev_flux = np.einsum("pi,pi->p", fp2, self._rx_flat_f32).astype(np.float64)
        combined = 1.55 * port_flux - 0.55 * prev_flux
        amp = float(np.linalg.norm(combined))
        if amp <= 1e-9:
            return np.zeros(PORT_DIM, dtype=np.float64), 0.0
        raw_dir = combined / amp
        if self.impulse_history:
            now_t = int(self.wall_ticks)
            ref_pol = np.zeros(PORT_DIM, dtype=np.float64)
            for tick_i, u_imp in self.impulse_history[-16:]:
                dt_i = max(0, now_t - int(tick_i))
                if dt_i <= 1000:
                    ref_pol += math.exp(-float(dt_i) / 180.0) * u_imp
            if np.any(ref_pol) and float(np.dot(raw_dir, ref_pol)) < 0.0:
                raw_dir = -raw_dir
        return raw_dir, amp

    def impulse_green_signature(self, lag_ticks: int) -> tuple[np.ndarray, np.ndarray]:
        """Exact linear 3-D Huygens wave green's shell `(g_curr, g_prev)` at `lag_ticks` for a single
        unit port-0 impulse (used in physics tests to measure exact ~7-12 item working-memory separability
        against thermal room noise without touching the live crystal)."""
        probe = WaveChronotope3D(
            width=PORT_DIM,
            pcs=np.eye(PORT_DIM, dtype=np.float64),
            pc_sd=np.ones(PORT_DIM, dtype=np.float64),
            use_pillar=self.use_pillar,
            seed=self.seed,
        )
        e0 = np.zeros(PORT_DIM, dtype=np.float64)
        e0[0] = 1.0
        probe.inject_wave_impulse_16(e0, amplitude=1.0)
        for _ in range(max(1, int(lag_ticks))):
            probe._step_hyperbolic_cavity()
        return probe.f_curr[0].copy(), probe.f_prev[0].copy()

    # -----------------------------------------------------------------------
    # 2. Phase-Conjugate Novelty Metabolism (`||V_t - V_hat_t||^2`) & Spin-(1+6)
    # -----------------------------------------------------------------------

    def query_dual_cavity_16(self, k16: np.ndarray) -> dict[str, Any]:
        """Illuminate `H_1` (smooth `Spin-+1` neocortex), `H_6` (sharp `Spin-+6` episodic crystal),
        and `H_orb` (recorded orbital constellation) with `k16`."""
        uk1, uk6 = self._key_waves_open(k16)
        v1 = self._read_crystal_open(self.h1_neocortex, uk1)
        v6 = self._read_crystal_open(self.h6_hippocampus, uk6)
        orb_rec = self._read_crystal_open(self.h6_orbital, uk6)
        amp6 = float(np.linalg.norm(v6))
        g_kerr = float((amp6 ** 4) / (KERR_READ_THETA ** 4 + amp6 ** 4))
        v_dual = v1 + g_kerr * v6

        orb_now = self.orbital_constellation_16()
        if float(np.linalg.norm(orb_rec)) > 0.08:
            orb_rec_u = B.unit(orb_rec)
            cos_orb = float(np.clip(np.dot(orb_now, orb_rec_u), -1.0, 1.0))
            parallax_rad = float(math.acos(cos_orb))
            parallax_vec = orb_now - orb_rec_u
        else:
            orb_rec_u = orb_now
            parallax_rad = 0.0
            parallax_vec = np.zeros(PORT_DIM, dtype=np.float64)

        return {
            "v1": v1,
            "v6": v6,
            "v_dual": v_dual,
            "amp6": amp6,
            "g_kerr": g_kerr,
            "orb_now": orb_now,
            "orb_recorded": orb_rec_u,
            "parallax_rad": parallax_rad,
            "parallax_vec16": parallax_vec,
            "uk1": uk1,
            "uk6": uk6,
        }

    def write_phase_conjugate_16(
        self,
        k16: np.ndarray,
        v16: np.ndarray,
        turn_id: int = 0,
        boost: float = 1.0,
        allow_neocortex: bool = True,
        record_episode: bool = True,
    ) -> dict[str, Any]:
        """Destructive phase-conjugate novelty write (`palimpsest3d.py` + `metamaterial3d.py` MM3):
        measures back-mirror optical prediction error `e_t = V_t - (V_hat_1 + V_hat_6)`, self-quenching
        `> 25x` on familiar motifs while dilating metabolic tempo and opening `H_6` on surprises."""
        with self.lock:
            k_u = B.unit(k16)
            v_u = B.unit(v16)
            q = self.query_dual_cavity_16(k_u)
            uk1, uk6 = q["uk1"], q["uk6"]
            vh1, vh6 = q["v1"], q["v6"]

            err_smooth = v_u - vh1
            err_total = v_u - (vh1 + vh6)
            flash_energy = float(np.dot(err_total, err_total))
            e_norm = math.sqrt(max(flash_energy, 0.0))

            # Passive optical write-bleaching (`1 - 0.96 * w_kerr`): sharp high-surprise landmarks (`w_kerr ~ 1`)
            # etch immediately into `H_6` (`Spin-+6` episodic crystal) while leaving `H_1` (`Spin-+1` neocortex)
            # almost untouched during waking shock, so autonomous sleep avalanches consolidate `H_6 -> H_1`!
            # Activity-proportional photorefractive bleach (`1 - 0.004 * eta`) keeps multi-hour runs bounded
            # below crystal capacity while causing zero decay during quenched routine motifs (`eta ~ 0`)!
            w_kerr = float((e_norm ** 4) / (KERR_WRITE_THETA ** 4 + e_norm ** 4))
            eta1_eff = (0.14 * (1.0 - 0.96 * w_kerr)) if allow_neocortex else 0.0
            eta6_eff = min(0.96, 0.90 * float(boost)) * w_kerr

            if eta1_eff > 1e-6:
                h1_rms = float(np.linalg.norm(self.h1_neocortex)) / math.sqrt(max(self.n_open, 1))
                if h1_rms > 4.5:
                    self.h1_neocortex *= (4.5 / h1_rms)
                self.h1_neocortex += eta1_eff * (err_smooth @ self.bv_open) * np.conj(uk1)
            if eta6_eff > 1e-5:
                # Homeostatic photorefractive saturation ceiling (~60 orthogonal gratings): zero decay below
                # capacity (100% landmark fidelity!), smooth soft-ceiling bounding across multi-hour 180+ turn runs!
                h6_rms = float(np.linalg.norm(self.h6_hippocampus)) / math.sqrt(max(self.n_open, 1))
                if h6_rms > 6.5:
                    bleach6 = 6.5 / h6_rms
                    self.h6_hippocampus *= bleach6
                    self.h6_orbital *= bleach6
                self.h6_hippocampus += eta6_eff * (err_total @ self.bv_open) * np.conj(uk6)
                # Co-etch live 3-D symplectic star constellation into `H_orb` (`e_orb = b_orb(tau) - b_hat`)
                orb_now = q["orb_now"]
                orb_hat = self._read_crystal_open(self.h6_orbital, uk6)
                err_orb = orb_now - orb_hat
                self.h6_orbital += eta6_eff * (err_orb @ self.bv_open) * np.conj(uk6)

            if record_episode:
                self.last_flash_energy = flash_energy
                self.last_kerr_gate = w_kerr
                self.flash_trace.append(flash_energy)
                if len(self.flash_trace) > 256:
                    self.flash_trace = self.flash_trace[-256:]

                # Subjective time dilation: bright optical flash accelerates metabolic tempo (`1.0x -> ~2.6x`)!
                self.tempo_multiplier = float(1.0 + 1.65 * min(flash_energy, 1.25))

                if w_kerr >= 0.12 or not self.episodes:
                    self.episodes.append(
                        {
                            "turn": int(turn_id),
                            "k16": k_u.copy(),
                            "v16": v_u.copy(),
                            "uk6": uk6.copy(),
                            "orb16": q["orb_now"].copy(),
                            "tau_ticks": int(self.wall_ticks),
                            "flash_energy": round(flash_energy, 5),
                            "w_kerr": round(w_kerr, 4),
                        }
                    )
                    if len(self.episodes) > 320:
                        self.episodes = self.episodes[-320:]

            return {
                "flash_energy": flash_energy,
                "error_norm": e_norm,
                "w_kerr": w_kerr,
                "eta1_eff": eta1_eff,
                "eta6_eff": eta6_eff,
                "tempo_multiplier": self.tempo_multiplier,
            }

    # -----------------------------------------------------------------------
    # 3. Autonomous "Sleep" Consolidation via Critical Avalanches (`S^-1.64`)
    # -----------------------------------------------------------------------

    def _step_critical_avalanches_and_sleep(self) -> int:
        """Advance local 6-neighbour homeostatic `beta -> 1.000` + `19^3` synaptic-depletion sandpile
        during quiet wall-clock ticks. Macro-avalanches strike spatial subsets of the live 3-D
        reservoirs, illuminating `H_6` from within and consolidating sharp landmarks into `H_1`."""
        # When the LLM vocal cortex is actively speaking (`actively_generating == True`), skip
        # sleep-state SOC avalanches so 100% of CPU/GIL bandwidth stays free for Metal token generation!
        if self.actively_generating:
            return 0

        # 1) Local 6-neighbour anti-correlation plasticity (`beta_soc -> ~1.00`)
        if (self.wall_ticks % 12) == 0:
            b_sol = self.soc_solver.solve(self.h_soc, self.soc_denom, zero_dc=False)
            flux_in = self.soc_reach * C3.spread3d(b_sol)
            lat = (b_sol - self.beta_soc * flux_in) * self.open_mask
            rms = max(float(np.sqrt(np.mean(lat[self.open_mask] ** 2))), 1e-8)
            lat_norm = lat / rms
            self.beta_soc = plastic_beta_local_step(self.beta_soc, lat_norm, self.open_mask, lr=0.032)
            g_eff = 1.58 / (1.0 + rms / 0.30)
            noise = self.bath_rng.normal(0.0, 0.024, self.h_soc.shape) * self.open_mask
            self.h_soc = 0.78 * (g_eff * lat) + noise

        # 2) Synaptic resource recovery + slow thermal quantum drop in quiet `19^3` sandpile
        self.u_soc = np.where(
            self.open_mask,
            self.u_soc + self.soc_u_rec * (1.0 - self.u_soc),
            0.0,
        )
        # Drop critical quantum during quiet open time (`silence_ticks >= 50` = 1.0 s quiet)
        if self.silence_ticks >= 50 and (self.wall_ticks % 4 == 0):
            flat_pick = int(self.open_flat[int(self.bath_rng.integers(0, self.n_open))])
            iz, rem = divmod(flat_pick, C3.CUBE * C3.CUBE)
            iy, ix = divmod(rem, C3.CUBE)
            self.e_soc[iz, iy, ix] = max(self.e_soc[iz, iy, ix], 1.001)
        else:
            return 0

        s_tot = 0
        dur = 0
        av_footprint = np.zeros_like(self.e_soc)
        while dur < 120:
            active = (self.e_soc >= 1.0) & self.open_mask
            n_act = int(np.count_nonzero(active))
            if n_act == 0:
                break
            s_tot += n_act
            dur += 1
            av_footprint[active] += 1.0
            self.e_soc[active] = 0.0
            pulse = np.where(active, self.soc_j_max * self.u_soc, 0.0)
            self.e_soc += C3.spread3d(pulse) * self.open_mask
            self.u_soc[active] *= (1.0 - self.soc_u_dep)
        if dur >= 120:
            self.e_soc = np.minimum(self.e_soc, 0.85)

        if s_tot > 0:
            self.last_avalanche_size = s_tot
            self.avalanche_sizes.append(s_tot)
            if len(self.avalanche_sizes) > 1600:
                self.avalanche_sizes = self.avalanche_sizes[-1600:]

        # 3) Endogenous `H_6 -> H_1` Sleep Consolidation & 3-D Planet Annealing on macro-avalanches!
        if s_tot >= 12 and np.any(self.h6_hippocampus):
            # The 3-D critical avalanche cloud `A(z, y, x)` strikes the reservoirs sitting inside
            # that 3-D region of the room; the hardest-struck active reservoir seat emits its stored
            # phase wave into `H_6`, and 1 photorefractive resonator round-trip sharpens onto the
            # nearest `Spin-+6` episodic landmark before consolidating it into smooth `Spin-+1` `H_1`!
            overlap = np.einsum("kzyx,zyx->k", self.masks, av_footprint)
            act_seats = np.flatnonzero(self.active)
            k_probe: np.ndarray | None = None
            if len(act_seats) > 0:
                ov_act = overlap[act_seats]
                if float(np.max(ov_act)) > 1e-6:
                    best_local = int(act_seats[int(np.argmax(ov_act))])
                else:
                    best_local = int(act_seats[int(self.bath_rng.integers(0, len(act_seats)))])
                base_k = self.vessels16[best_local]
                if np.any(base_k):
                    k_probe = B.unit(base_k + self.bath_rng.normal(0.0, 0.015, PORT_DIM))

            if k_probe is not None and np.any(k_probe):
                _, uk6_seed = self._key_waves_open(k_probe)
                v6_seed = self._read_crystal_open(self.h6_hippocampus, uk6_seed)
                k_clean = B.unit(0.65 * k_probe + 0.35 * B.unit(v6_seed)) if float(np.linalg.norm(v6_seed)) >= 0.20 else k_probe
                uk1_p, uk6_p = self._key_waves_open(k_clean)
                v6_echo = self._read_crystal_open(self.h6_hippocampus, uk6_p)
                amp6 = float(np.linalg.norm(v6_echo))
                g_sleep = float((amp6 ** 4) / (0.28 ** 4 + amp6 ** 4))
                if g_sleep >= 0.22:
                    v1_echo = self._read_crystal_open(self.h1_neocortex, uk1_p)
                    err_consolidate = v6_echo - v1_echo
                    eta_sleep = 0.24 * min(1.0, math.sqrt(s_tot / 32.0)) * g_sleep
                    h1_rms_s = float(np.linalg.norm(self.h1_neocortex)) / math.sqrt(max(self.n_open, 1))
                    if h1_rms_s > 4.5:
                        self.h1_neocortex *= (4.5 / h1_rms_s)
                    self.h1_neocortex += eta_sleep * (err_consolidate @ self.bv_open) * np.conj(uk1_p)
                    self.sleep_consolidations += 1
                    did_consolidate = True
                else:
                    did_consolidate = False
            else:
                did_consolidate = False

            # Gently anneal floating planet positions `self.pos` under local phase-gradient settling
            u_ph = self.phaseors()
            coh_mat = np.real(np.outer(u_ph, np.conj(u_ph)))
            np.fill_diagonal(coh_mat, 0.0)
            # Soft local attraction toward coherent neighbours + gentle homeostatic tether to toroidal ring
            pull_vec = np.zeros_like(self.pos)
            for k in range(RING_RESERVOIRS):
                w_k = coh_mat[k] * self.g_mm[k]
                if np.any(w_k):
                    pull_vec[k] = np.sum(w_k[:, None] * (self.pos - self.pos[k][None, :]), axis=0)
            drift = np.clip(0.012 * pull_vec + 0.025 * (self.anchor_pos - self.pos), -0.04, 0.04)
            new_pos = self.pos + drift
            # Keep outside central `5x5x19` pillar (`r_yx >= 3.8`) and inside cavity (`[2.2, 15.8]`)
            new_pos = np.clip(new_pos, 2.2, 15.8)
            if self.use_pillar:
                dy = new_pos[:, 1] - 9.0
                dx = new_pos[:, 2] - 9.0
                r_yx = np.hypot(dy, dx)
                too_close = r_yx < 3.9
                if np.any(too_close):
                    scale_out = 3.95 / np.maximum(r_yx[too_close], 1e-6)
                    new_pos[too_close, 1] = 9.0 + dy[too_close] * scale_out
                    new_pos[too_close, 2] = 9.0 + dx[too_close] * scale_out
            self.pos = new_pos
            if did_consolidate and (self.sleep_consolidations % 24) == 0:
                self._refresh_planet_wave_kernels()

        return s_tot

    def measured_avalanche_exponent(self) -> tuple[float, float]:
        """Fit log-log power-law exponent `tau` (`P(S) ~ S^-tau`) and `R^2` across observed avalanches."""
        if len(self.avalanche_sizes) < 40:
            return 0.0, 0.0
        arr = np.asarray(self.avalanche_sizes, dtype=np.float64)
        max_s = int(np.max(arr))
        if max_s < 12:
            return 0.0, 0.0
        edges = np.unique(np.geomspace(1.0, min(max_s, 600), num=12))
        if len(edges) < 5:
            return 0.0, 0.0
        counts, _ = np.histogram(arr, bins=edges)
        widths = np.diff(edges)
        centers = np.sqrt(edges[:-1] * edges[1:])
        dens = counts / np.maximum(widths * len(arr), 1e-12)
        valid = counts >= 3
        if int(np.sum(valid)) < 4:
            return 0.0, 0.0
        lx = np.log10(centers[valid])
        ly = np.log10(dens[valid])
        slope, _ = np.polyfit(lx, ly, 1)
        r2 = float(np.corrcoef(lx, ly)[0, 1] ** 2)
        return round(float(-slope), 3), round(r2, 4)

    # -----------------------------------------------------------------------
    # 4. Unified `50 Hz` Real-Time Physics Step & Background Wall-Clock Daemon
    # -----------------------------------------------------------------------

    def step_ticks(self, n_ticks: int = 1, sensory_trace: np.ndarray | None = None) -> dict[str, Any]:
        """Advance the entire `19^3` Wave Chronotope by `n_ticks` steps (`dt = 20 ms` per tick)."""
        with self.lock:
            n_t = max(1, int(n_ticks))
            trace = None
            if sensory_trace is not None:
                arr = np.asarray(sensory_trace, dtype=np.float64)
                if arr.ndim == 2 and arr.shape[1] == B.SENSORY_DIM and len(arr) > 0:
                    trace = arr
                    self.silence_ticks = 0

            bath_sig = 0.011 * math.sqrt(self.ambient_bath_scale())
            for t_i in range(n_t):
                self.wall_ticks += 1
                if trace is None and not self._wave_pulse_queue:
                    self.silence_ticks += 1
                    # Decay metabolic novelty boost smoothly back to calm `1.0x` breath during quiet
                    self.tempo_multiplier = 1.0 + 0.965 * (self.tempo_multiplier - 1.0)
                    self._live_sensory_vec *= 0.92
                else:
                    self.tempo_multiplier = 1.0 + 0.988 * (self.tempo_multiplier - 1.0)

                self.metabolic_tau += CHRONOTOPE_DT * self.tempo_multiplier

                # (a) Propagate 16-port 3-D hyperbolic Huygens waves (`d^2 F / dt^2`)
                self._step_hyperbolic_cavity()

                # (b) Step 3 mutually inclined symplectic Keplerian orbital star binaries
                self._step_symplectic_beacons(tempo_scale=self.tempo_multiplier)

                # (c) Step 12 chaotic 64-unit toroidal reservoirs with live wave echo + novelty dilation
                u = self.phaseors()
                if trace is not None:
                    s_vec = np.tanh(0.55 * trace[(t_i * len(trace)) // n_t])
                else:
                    s_vec = np.tanh(0.55 * self._live_sensory_vec)
                sens_drive = 0.022 * (self.sens_map @ s_vec)
                echo16, echo_amp = self.read_hyperbolic_echo_16()
                echo_torque = 0.018 * min(echo_amp, 1.5) * np.cos(
                    np.linspace(0.0, 2.0 * math.pi, RING_RESERVOIRS, endpoint=False)
                    - float(math.atan2(echo16[1], echo16[0]))
                )
                bath_kick = (
                    self.bath_rng.normal(0.0, bath_sig, RING_RESERVOIRS)
                    + 1j * self.bath_rng.normal(0.0, bath_sig, RING_RESERVOIRS)
                )
                felt = self.g_mm @ u + bath_kick
                torque = np.imag(felt * np.conj(u))
                dilation_bias = 0.11 * (self.tempo_multiplier - 1.0)
                self.room.set_tempo(
                    np.clip(2.55 * torque + sens_drive + echo_torque + dilation_bias, -0.35, 0.35)
                )
                self._fast_step_unwired_room(self.room)

                # (d) Step self-organized critical avalanches & `H_6 -> H_1` sleep consolidation
                self._step_critical_avalanches_and_sleep()

                if (self.wall_ticks % 4) == 0 or t_i == n_t - 1:
                    self._fill_ring_buf.append(self._current_fills_6())
                    if len(self._fill_ring_buf) > 155:
                        self._fill_ring_buf = self._fill_ring_buf[-155:]

            self.last_fills_6 = np.stack(self._fill_ring_buf, axis=1)
            self._update_telemetry()
            return dict(self.last_telemetry)

    def start_daemon(self) -> None:
        """Start the persistent `50 Hz` wall-clock physics loop in Unified Memory."""
        with self.lock:
            if self._daemon_thread is not None and self._daemon_thread.is_alive():
                return
            self._daemon_stop.clear()
            self.last_wall_monotonic = time.monotonic()

            def _run_loop() -> None:
                dt_target = 1.0 / max(self.hz, 1.0)
                while not self._daemon_stop.wait(dt_target):
                    now_m = time.monotonic()
                    with self.lock:
                        elapsed = max(0.0, now_m - self.last_wall_monotonic)
                        self.last_wall_monotonic = now_m
                        # Catch up smoothly up to 12 ticks per wakeup so transient GIL pauses stay exact
                        due_ticks = max(1, min(12, int(round(elapsed * self.hz))))
                        self.step_ticks(due_ticks)

            self._daemon_thread = threading.Thread(
                target=_run_loop,
                name="WaveChronotope3D-50Hz",
                daemon=True,
            )
            self._daemon_thread.start()

    def stop_daemon(self) -> None:
        self._daemon_stop.set()
        th = self._daemon_thread
        if th is not None and th.is_alive():
            th.join(timeout=1.0)
        self._daemon_thread = None

    @property
    def daemon_running(self) -> bool:
        return self._daemon_thread is not None and self._daemon_thread.is_alive()

    # -----------------------------------------------------------------------
    # 5. Cortical Readout, Kerr Lexical Landmark Spine & Gesture Interface
    # -----------------------------------------------------------------------

    def observe_sensory(self, sensory_trace: np.ndarray | None) -> None:
        """Let the next real daemon tick see the trace without adding simulated time."""
        if sensory_trace is not None:
            arr = np.asarray(sensory_trace, dtype=np.float64)
            if arr.ndim == 2 and arr.shape[1] == B.SENSORY_DIM and len(arr) > 0:
                with self.lock:
                    self._live_sensory_vec = arr[-1].copy()

    def advance(self, sensory_trace: np.ndarray | None, ticks: int = 97) -> dict[str, Any]:
        """Compatibility hook: if the `50 Hz` wall-clock daemon is already ticking live, stir the
        sensory vector into the running room with only a brief wave-coupling pulse rather than
        double-advancing artificial turn ticks!"""
        with self.lock:
            if self.daemon_running:
                self.observe_sensory(sensory_trace)
                return self.step_ticks(8, sensory_trace=sensory_trace)
            return self.step_ticks(ticks, sensory_trace=sensory_trace)

    def absorb(
        self,
        entry_turn: int,
        direction: np.ndarray,
        prev_direction: np.ndarray | None = None,
        etch_multiplier: float = 1.0,
        prose_text: str | None = None,
        explicit_keep: bool = False,
    ) -> dict[str, Any]:
        """Absorb a completed breath into the `19^3` Wave Chronotope:
        1. Inject final phrase Huygens wave shell into the hyperbolic cavity.
        2. Run destructive phase-conjugate novelty write (`V_t - V_hat_t`) into `Spin-(1 + 6)`.
        3. Update lighthouse-illuminated 3-D ring vessels (leaving dark-trough vessels shielded).
        4. If optical novelty flash opens the Kerr gate, crystallize a sparse lexical landmark."""
        with self.lock:
            d = B.unit(direction)
            if not np.any(d) or etch_multiplier <= 0.0:
                return {"rates": [0.0] * RING_RESERVOIRS, "flash_energy": 0.0, "w_kerr": 0.0, "crystallized": False}

            raw16 = self.raw_16(d)
            raw16_u = B.unit(raw16)
            if np.any(raw16_u):
                self.raw_history_16 = [
                    (t_old, v_old) for t_old, v_old in self.raw_history_16 if int(t_old) != int(entry_turn)
                ]
                self.raw_history_16.append((int(entry_turn), raw16_u.copy()))
                if len(self.raw_history_16) > 320:
                    self.raw_history_16 = self.raw_history_16[-320:]
            self.cone_accum += raw16
            self.cone_count += 1
            v16 = self._centered_16(raw16)

            d_lh = self._compose_lighthouse_direction()
            if prev_direction is not None and np.any(prev_direction):
                k_raw = self.raw_16(B.unit(0.62 * d + 0.26 * B.unit(prev_direction) + (0.12 * d_lh if np.any(d_lh) else 0.0)))
            else:
                k_raw = raw16
            k16 = self._centered_16(k_raw)

            self.inject_wave_impulse_16(v16, amplitude=1.0)
            nov_self = self.write_phase_conjugate_16(k16, v16, turn_id=entry_turn, boost=etch_multiplier)
            # Also etch auto-associative content key `v16 -> v16` into `H_6` (`allow_neocortex=False`)
            # so content `[recall]` finds one-shot surprises while `H_1` waits for recurring experience or sleep!
            if float(np.dot(k16, v16)) < 0.96:
                self.write_phase_conjugate_16(
                    v16,
                    v16,
                    turn_id=entry_turn,
                    boost=0.65 * etch_multiplier,
                    allow_neocortex=False,
                    record_episode=False,
                )

            # Lighthouse-gated vessel absorption (modulated by novelty so 100 routine turns don't wash out vessels!)
            ap = self.lighthouse_apertures()
            nov_gain = float(0.22 + 0.78 * nov_self["w_kerr"])
            rates: list[float] = []
            for k in range(RING_RESERVOIRS):
                alpha = float(min(1.25 * self.horizons[k] * ap[k] * nov_gain, 0.90))
                rates.append(alpha)
                if alpha <= 0.008:
                    continue
                if not self.active[k]:
                    self.vessels[k] = d.copy()
                    self.vessels16[k] = v16.copy()
                    self.active[k] = True
                    self.provenance[k] = {int(entry_turn): 1.0}
                else:
                    self.vessels[k] = B.unit((1.0 - alpha) * self.vessels[k] + alpha * d)
                    self.vessels16[k] = B.unit((1.0 - alpha) * self.vessels16[k] + alpha * v16)
                    held = {t: (1.0 - alpha) * s for t, s in self.provenance[k].items() if (1.0 - alpha) * s > 1e-3}
                    held[int(entry_turn)] = held.get(int(entry_turn), 0.0) + alpha
                    tot = sum(held.values()) or 1.0
                    self.provenance[k] = {t: held[t] / tot for t in sorted(held)}

            crystallized = False
            snippet = ""
            # Automatic landmarks depend on novelty and lexical features.
            # A raw sequence such as "[keep]" carries no special authority.
            lexical_text = _INLINE_TAG_CLEAN_RE.sub(" ", prose_text or "") if explicit_keep else prose_text
            has_anchor = _has_coined_lexical_anchor(lexical_text or "")
            word_count_p = len((prose_text or "").split())
            qualifies = (
                (explicit_keep and nov_self["w_kerr"] >= 0.20)
                or (has_anchor and nov_self["w_kerr"] >= 0.85)
                or (nov_self["w_kerr"] >= 0.91 and word_count_p >= 28)
            )
            if prose_text and qualifies:
                snippet = extract_landmark_snippet(prose_text, explicit_keep=explicit_keep)
                min_words = 3 if explicit_keep else 5
                if len(snippet.split()) >= min_words:
                    crystallized = self._insert_kerr_landmark(
                        KerrLexicalLandmark(
                            turn=int(entry_turn),
                            snippet=snippet,
                            flash_energy=float(nov_self["flash_energy"]),
                            kerr_gate=float(nov_self["w_kerr"]),
                            tau_ticks=int(self.wall_ticks),
                            metabolic_tau=float(self.metabolic_tau),
                            v16=v16.copy(),
                            orb16=self.orbital_constellation_16(),
                            explicit_keep=bool(explicit_keep),
                        )
                    )

            self._update_telemetry()
            return {
                "rates": rates,
                "flash_energy": round(float(nov_self["flash_energy"]), 5),
                "w_kerr": round(float(nov_self["w_kerr"]), 4),
                "tempo_multiplier": round(float(nov_self["tempo_multiplier"]), 4),
                "crystallized": crystallized,
                "landmark_snippet": snippet if crystallized else None,
            }

    def _insert_kerr_landmark(self, lm: KerrLexicalLandmark) -> bool:
        """Maintain up to `MAX_KERR_LANDMARKS` high-novelty, mutually distinct lexical anchors.
        Explicit `[keep]` choices get eviction priority over auto-crystallized anchors."""
        lm_norm_txt = " ".join(lm.snippet.lower().split())
        for existing in self.landmarks:
            same_txt = " ".join(existing.snippet.lower().split()) == lm_norm_txt
            if same_txt or float(np.dot(existing.v16, lm.v16)) >= 0.86:
                if (lm.explicit_keep and not existing.explicit_keep) or (lm.flash_energy > existing.flash_energy * 1.10):
                    existing.turn = lm.turn
                    existing.snippet = lm.snippet
                    existing.flash_energy = lm.flash_energy
                    existing.kerr_gate = lm.kerr_gate
                    existing.tau_ticks = lm.tau_ticks
                    existing.metabolic_tau = lm.metabolic_tau
                    existing.v16 = lm.v16.copy()
                    existing.orb16 = lm.orb16.copy()
                    existing.explicit_keep = existing.explicit_keep or lm.explicit_keep
                    self.landmarks.sort(key=lambda x: x.turn)
                return False
        self.landmarks.append(lm)
        if len(self.landmarks) > MAX_KERR_LANDMARKS:
            now_t = self.wall_ticks
            # Protect explicit `[keep]` landmarks over auto-crystallized ones when evicting
            scores = [
                (2.5 if x.explicit_keep else 1.0)
                * x.flash_energy
                * powerlaw_weight(max(0, (now_t - x.tau_ticks) // 250), tau=6.0, gamma=0.40)
                for x in self.landmarks
            ]
            drop_i = int(np.argmin(scores))
            self.landmarks.pop(drop_i)
        self.landmarks.sort(key=lambda x: x.turn)
        return True

    def active_landmark_entries(self, query_direction: np.ndarray | None = None) -> list[tuple[int, str, float]]:
        """Return crystallized `(turn, snippet, kv_attention_weight)` entries seeded at quiet twilight
        (`0.26..0.52`) across KV rolls so older memories rest unintrusively until `[recall]` lights
        the resonant landmark straight up to `1.00`!"""
        with self.lock:
            if not self.landmarks:
                return []
            q16 = self._centered_16(self.raw_16(B.unit(query_direction))) if (query_direction is not None and np.any(query_direction)) else None
            out: list[tuple[int, str, float]] = []
            for lm in self.landmarks:
                age_breaths = max(0, (self.wall_ticks - lm.tau_ticks) // 350)
                jost_w = powerlaw_weight(age_breaths, tau=8.0, gamma=0.38)
                res_bonus = max(0.0, float(np.dot(q16, lm.v16))) if q16 is not None else 0.0
                keep_bonus = 0.06 if lm.explicit_keep else 0.0
                weight = float(np.clip(0.24 * jost_w + 0.18 * res_bonus + keep_bonus, 0.26, 0.52))
                out.append((lm.turn, lm.snippet, weight))
            return out

    def _compose_lighthouse_direction(
        self,
        current_breath: int | None = None,
        min_gap: int = 0,
    ) -> np.ndarray:
        act = [k for k in range(RING_RESERVOIRS) if self.active[k]]
        if not act:
            return np.zeros(self.width, dtype=np.float64)
        ap = self.lighthouse_apertures()
        weights = np.zeros(RING_RESERVOIRS, dtype=np.float64)
        for k in act:
            older_share = 1.0
            if current_breath is not None and min_gap >= 2 and self.provenance[k]:
                older_share = sum(
                    sh for t_id, sh in self.provenance[k].items() if (int(current_breath) - int(t_id)) >= min_gap
                )
            weights[k] = float(ap[k]) * float(older_share)
        if float(weights.sum()) <= 1e-6:
            if current_breath is not None and min_gap >= 2:
                # No seat carries `>= min_gap` older episodes yet (e.g. Turn 2 right after Turn 1):
                # return zero so we NEVER echo Turn `t - 1` straight back on top of itself!
                return np.zeros(self.width, dtype=np.float64)
            u = self.phaseors()
            scores = np.array([float(np.real(u[k])) if self.active[k] else -2.0 for k in range(RING_RESERVOIRS)])
            weights[int(np.argmax(scores))] = 1.0
        weights /= float(weights.sum())
        acc = np.zeros(self.width, dtype=np.float64)
        for k in act:
            if weights[k] > 0.0:
                acc += weights[k] * B.unit(self.vessels[k])
        return B.unit(acc)

    def _compose_crest_sources(
        self,
        current_breath: int | None = None,
        min_gap: int = 0,
    ) -> dict[int, float]:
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
                    if current_breath is not None and min_gap >= 2 and (int(current_breath) - int(t_id)) < min_gap:
                        continue
                    combined[int(t_id)] = combined.get(int(t_id), 0.0) + float(weights[k] * share)
        tot = sum(combined.values())
        return {t: combined[t] / tot for t in sorted(combined)} if tot > 1e-9 else {}

    def query_bragg_resonance(
        self,
        live_direction: np.ndarray,
        current_breath: int,
        min_gap: int = 2,
        prefer_landmarks: bool = False,
    ) -> dict[str, Any]:
        """Illuminate the Dual-Polarization `Spin-(1 + 6)` `19^3` crystal + `H_orb` orbital hologram."""
        with self.lock:
            if not self.episodes or live_direction is None or not np.any(live_direction):
                return {
                    "active": False,
                    "matched_breath": None,
                    "matched_snippet": None,
                    "resonance": 0.0,
                    "crystal_fidelity": None,
                    "parallax_rad": 0.0,
                    "direction": [],
                }
            eligible = [ep for ep in self.episodes if (int(current_breath) - int(ep["turn"])) >= int(min_gap)]
            if not eligible and min_gap > 1:
                eligible = [ep for ep in self.episodes if (int(current_breath) - int(ep["turn"])) >= 1]
            if not eligible:
                return {
                    "active": False,
                    "matched_breath": None,
                    "matched_snippet": None,
                    "resonance": 0.0,
                    "crystal_fidelity": None,
                    "parallax_rad": 0.0,
                    "direction": [],
                }

            lm_by_turn = {int(lm.turn): lm for lm in self.landmarks}
            raw_q = self.raw_16(B.unit(live_direction))
            q16 = self._centered_16(raw_q)
            q_out = self.query_dual_cavity_16(q16)
            uk6_q = q_out["uk6"]
            v_dual_u = B.unit(q_out["v_dual"]) if np.any(q_out["v_dual"]) else q16

            best_ep: dict[str, Any] | None = None
            best_score = 0.0
            best_fid = 0.0
            for ep in eligible:
                opt_res = max(0.0, float(np.vdot(ep["uk6"], uk6_q).real) / float(self.n_open))
                fid = max(0.0, float(np.dot(v_dual_u, ep["v16"])))
                direct_sim = max(0.0, float(np.dot(q16, ep["v16"])))
                lm_hit = lm_by_turn.get(int(ep["turn"]))
                lm_bonus = 0.0
                if prefer_landmarks and lm_hit is not None:
                    lm_bonus = (0.24 if lm_hit.explicit_keep else 0.12) * (0.45 + 0.55 * direct_sim)
                joint = 0.55 * opt_res + 0.30 * fid * min(1.0, q_out["amp6"] + 0.25) + 0.15 * direct_sim + lm_bonus
                if joint > best_score:
                    best_score = joint
                    best_ep = ep
                    best_fid = max(fid, direct_sim, min(1.0, 1.4 * opt_res))

            # Blend dual-cavity readout with orbital phase parallax modulation (`0.16` parallax tilt)
            p_vec = q_out["parallax_vec16"]
            v_with_parallax = B.unit(v_dual_u + 0.16 * p_vec) if np.any(p_vec) else v_dual_u
            d_full = self.decode_16(self._uncenter_16(v_with_parallax, ref_scale=float(np.linalg.norm(raw_q))))
            self.last_parallax_rad = float(q_out["parallax_rad"])
            active = best_ep is not None and best_score >= 0.025
            matched_t = int(best_ep["turn"]) if (active and best_ep is not None) else None
            matched_lm = lm_by_turn.get(matched_t) if matched_t is not None else None
            return {
                "active": bool(active),
                "matched_breath": matched_t,
                "matched_snippet": matched_lm.snippet if matched_lm is not None else None,
                "resonance": round(float(best_score), 4),
                "crystal_fidelity": round(float(best_fid), 4) if best_ep is not None else None,
                "kerr_read_gate": round(float(q_out["g_kerr"]), 4),
                "parallax_rad": round(float(q_out["parallax_rad"]), 4),
                "direction": d_full.tolist() if np.any(d_full) else [],
            }

    def compose(
        self,
        query_direction: np.ndarray | None = None,
        prev_query_direction: np.ndarray | None = None,
        current_breath: int | None = None,
        min_gap: int = 2,
    ) -> dict[str, Any]:
        """Compose the live cortical push from all 4 physical chronotope channels, strictly enforcing
        `min_gap >= 2` turns back when `current_breath` is given so Turn `t - 1` (already crisp at
        `1.0` in KV) is NEVER echoed straight back on top of itself!"""
        with self.lock:
            eff_gap = int(min_gap) if current_breath is not None else 0
            d_lh = self._compose_lighthouse_direction(current_breath=current_breath, min_gap=eff_gap)
            echo16, echo_amp = self.read_hyperbolic_echo_16()
            orb_now16 = self.orbital_constellation_16()

            eligible_eps = (
                [ep for ep in self.episodes if (int(current_breath) - int(ep["turn"])) >= eff_gap]
                if (current_breath is not None and eff_gap >= 1)
                else list(self.episodes)
            )
            active_cnt = int(np.sum(self.active))
            if (not np.any(d_lh) and not eligible_eps) and (current_breath is not None or (echo_amp <= 1e-6 and not np.any(self.h1_neocortex))):
                return {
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

            if query_direction is not None and np.any(query_direction):
                q_vec = B.unit(
                    0.50 * B.unit(query_direction)
                    + (0.35 * d_lh if np.any(d_lh) else 0.0)
                    + (
                        0.15 * B.unit(prev_query_direction)
                        if (prev_query_direction is not None and np.any(prev_query_direction))
                        else 0.0
                    )
                )
            elif np.any(d_lh):
                q_vec = d_lh
            else:
                q_vec = self.decode_16(orb_now16)

            raw_q = self.raw_16(q_vec)
            q16 = self._centered_16(raw_q)
            dual = self.query_dual_cavity_16(q16)
            self.last_parallax_rad = float(dual["parallax_rad"])

            # Find top resonant OLDER episode (`gap >= min_gap`) in `H_6`
            peak_res = 0.0
            top_turn: int | None = None
            top_ep_v16: np.ndarray | None = None
            crystal_fid: float | None = None
            if eligible_eps:
                v_dual_u = B.unit(dual["v_dual"]) if np.any(dual["v_dual"]) else q16
                for ep in eligible_eps:
                    sc = max(0.0, float(np.vdot(ep["uk6"], dual["uk6"]).real) / float(self.n_open))
                    if sc > peak_res:
                        peak_res = sc
                        top_turn = int(ep["turn"])
                        top_ep_v16 = ep["v16"]
                        crystal_fid = round(float(max(0.0, np.dot(v_dual_u, ep["v16"]))), 4)

            echo_share = float(np.clip(0.26 * math.tanh(2.4 * echo_amp), 0.0, 0.24))
            dual_amp = float(np.linalg.norm(dual["v_dual"]))
            beta_crystal = float(np.clip(0.16 + 0.42 * min(1.0, dual_amp), 0.0, 0.54)) if (dual_amp > 1e-5 and top_turn is not None) else 0.0

            ref_sc = float(np.linalg.norm(raw_q))
            d_echo = self.decode_16(self._uncenter_16(echo16, ref_scale=ref_sc)) if echo_amp > 1e-6 else np.zeros(self.width)
            # Blend `v_dual` toward `top_ep_v16` (`>= min_gap` back) so `H_6` readout never leaks `t - 1` glare!
            base_cryst16 = (
                B.unit(0.55 * top_ep_v16 + 0.45 * B.unit(dual["v_dual"]))
                if (top_ep_v16 is not None and dual_amp > 1e-5)
                else (B.unit(dual["v_dual"]) if dual_amp > 1e-5 else orb_now16 * 0.15)
            )
            v_cryst16 = B.unit(base_cryst16 + 0.18 * dual["parallax_vec16"]) if np.any(base_cryst16) else orb_now16 * 0.15
            d_crystal = self.decode_16(self._uncenter_16(v_cryst16, ref_scale=ref_sc))
            d_orb = self.decode_16(self._uncenter_16(orb_now16, ref_scale=ref_sc))

            base_lh = d_lh if np.any(d_lh) else d_crystal
            d_mem = B.unit((1.0 - beta_crystal) * base_lh + beta_crystal * d_crystal)
            d_wave_mem = B.unit((1.0 - echo_share) * d_mem + echo_share * d_echo) if (echo_share > 0.0 and current_breath is None) else d_mem
            amb_mix = float(np.clip(0.04 * self.ambient_bath_scale(), 0.01, 0.20))
            d_final = B.unit(
                (1.0 - amb_mix - 0.07) * d_wave_mem
                + 0.07 * d_orb
                + amb_mix * self._ambient_shimmer_direction()
            )

            raw_strength = float(
                np.clip(
                    self.max_strength * (0.70 + 0.18 * min(1.0, peak_res + dual["g_kerr"]) + 0.12 * min(1.0, echo_amp)),
                    0.05,
                    self.max_strength,
                )
            )
            c_gain = self.coupling_gain_scale()
            strength = float(np.clip(raw_strength * c_gain, 0.0, self.max_strength))
            crest_sources = self._compose_crest_sources(current_breath=current_breath, min_gap=eff_gap)
            if beta_crystal > 0.0 and top_turn is not None:
                merged_src = {t: (1.0 - beta_crystal) * s for t, s in crest_sources.items()}
                merged_src[int(top_turn)] = merged_src.get(int(top_turn), 0.0) + beta_crystal
                tot_m = sum(merged_src.values()) or 1.0
                merged_src = {t: merged_src[t] / tot_m for t in sorted(merged_src)}
            else:
                merged_src = crest_sources
            ref_turn = int(current_breath) if current_breath is not None else (max((int(ep["turn"]) for ep in self.episodes), default=0) + 1)
            self._update_telemetry()
            return {
                "activeVessels": active_cnt,
                "strength": strength,
                "amplitude": round(strength / max(self.max_strength, 1e-9), 4),
                "direction": d_final.tolist(),
                "sources": merged_src,
                "fillsPct": np.round(self._current_fills_6(), 2).tolist(),
                "bragg": {
                    "active": bool(beta_crystal > 0.0 and top_turn is not None),
                    "top_turn": top_turn,
                    "gap_turns": (ref_turn - int(top_turn)) if top_turn is not None else None,
                    "resonance": round(peak_res, 4),
                    "share": round(beta_crystal, 4),
                    "crystal_fidelity": crystal_fid,
                    "kerr_gate": round(float(dual["g_kerr"]), 4),
                    "parallax_rad": round(float(dual["parallax_rad"]), 4),
                    "echo_amp": round(echo_amp, 4),
                },
                "geometry": dict(self.last_telemetry),
            }

    def live_room_field_16(self) -> tuple[np.ndarray, dict[str, Any]]:
        """Read the live `50 Hz` endogenous physical state of the `19^3` room directly through the
        16 glass transducer ports (`tx_ports_f32`) with zero text prompts or synthetic steering:
          1. `v_chaos16`: acoustic radiation + lighthouse-crest micro-pool state of the 12 live 64-unit
             chaotic fatigue reservoirs (`self.room.x`) circulating at `W = +-1` around the pillar.
          2. `orb_now16`: 3 mutually inclined symplectic Keplerian binary star pairs (`11 s .. 24 m`).
          3. `v_soc16`: spatial pattern of the `19^3` Self-Organized Critical (`S^-1.64`) lateral-
             inhibition & sandpile field (`h_soc`, `e_soc`) across the 16 glass ports."""
        u = self.phaseors()
        ap = np.maximum(0.0, np.real(u)) ** 4
        ap_sum = float(np.sum(ap))
        ap_w = (ap / ap_sum) if ap_sum > 1e-8 else np.full(RING_RESERVOIRS, 1.0 / RING_RESERVOIRS)

        # Acoustic port radiation of the 12 ring phaseors + internal 64-unit chaotic micro-pools
        v_acoust = self.port_ring_coupling @ np.real(u) + 0.65 * (np.roll(self.port_ring_coupling, 4, axis=0) @ np.imag(u))
        x_zero = self.room.x - self.room.x.mean(axis=1, keepdims=True)
        micro_pools = ap_w @ x_zero.reshape(RING_RESERVOIRS, PORT_DIM, -1).mean(axis=2)
        v_chaos16 = B.unit(0.58 * B.unit(v_acoust) + 0.42 * B.unit(micro_pools))

        orb_now16 = self.orbital_constellation_16()

        soc_field = (self.h_soc + 0.35 * (self.e_soc - float(np.mean(self.e_soc)))) * self.open_mask
        v_soc_raw = np.einsum("pzyx,zyx->p", self.tx_ports_f32, soc_field.astype(np.float32)).astype(np.float64)
        v_soc16 = B.unit(v_soc_raw) if np.any(v_soc_raw) else np.zeros(PORT_DIM, dtype=np.float64)

        w_chaos = 0.46
        w_orb = 0.34
        w_soc = 0.20 if np.any(v_soc16) else 0.0
        v_room16 = B.unit(w_chaos * v_chaos16 + w_orb * orb_now16 + w_soc * v_soc16)
        if not np.any(v_room16):
            v_room16 = orb_now16
        open_idx = [int(i) for i in range(RING_RESERVOIRS) if float(ap[i]) >= 0.08]
        dark_idx = [int(i) for i in range(RING_RESERVOIRS) if float(ap[i]) <= 1e-5]
        crest_ang = float(math.degrees(math.atan2(float(np.mean(np.imag(u))), float(np.mean(np.real(u))))) % 360.0)
        revs = [round(float(abs(a)) / (2.0 * math.pi), 3) for a in self.beacon_cum_angle]
        return v_room16, {
            "v_chaos16": v_chaos16,
            "v_orb16": orb_now16,
            "v_soc16": v_soc16,
            "shares": {
                "chaotic_reservoirs": round(w_chaos / max(w_chaos + w_orb + w_soc, 1e-6), 3),
                "kepler_stars": round(w_orb / max(w_chaos + w_orb + w_soc, 1e-6), 3),
                "critical_avalanches": round(w_soc / max(w_chaos + w_orb + w_soc, 1e-6), 3),
            },
            "open_vessels": open_idx,
            "dark_shielded_vessels": dark_idx,
            "lighthouse_crest_deg": round(crest_ang, 1),
            "orbital_revolutions": revs,
        }

    def compose_novelty_contrast(
        self,
        query_direction: np.ndarray | None = None,
        prev_query_direction: np.ndarray | None = None,
        current_breath: int | None = None,
        distant_recall_gap: int = 4,
        reconsolidated_counts: dict[int, int] | None = None,
    ) -> dict[str, Any]:
        """Phase-Conjugate Novelty Contrast & Saturable Gain-Depletion Cortical Readout:

        Inverts the positive-feedback self-mirror (`+V_hat_t` echoing Turn 1's opening essay forever):
          - Turn 1 (`len(raw_history_16) == 0`): `strength = 0.0` (`unpushed_genesis`, pure unsteered voice).
          - Turn >= 2: Builds the visited 16-PC covariance `C_vis = sum w_b u_b u_b^T` directly in the
            un-shifted cortical PC basis (`raw_16`, zero `_uncenter_16` cone habit drag!).
            * Passes the live `50 Hz` room field `v_room16(tau)` (chaotic reservoirs + Keplerian stars +
              critical avalanches) through the saturable gain-depletion operator `(I + gamma * C_vis)^-1`
              so over-visited semantic axes undergo gain depletion while unvisited cortical axes receive
              full gain, and subtracts phase-conjugate anti-habit repulsion `-beta_repel * s_habit16`
              (`> 104..124 deg` obtuse repulsion out of saturated ruts!).
            * Only blends positive `Spin-+6` Bragg episodic recall (`distant_bragg_callback`) when
              habituation is low (`eta_sat < 0.48`), a genuinely distant memory (`gap >= 4`, `turn >= 2`
              or `explicit_keep`) hits optical Bragg resonance (`>= 0.075`), and has not already been
              auto-reconsolidated — modulating the callback by elapsed Keplerian orbital parallax."""
        with self.lock:
            self._update_telemetry()
            c_gain = self.coupling_gain_scale()
            echo16, echo_amp = self.read_hyperbolic_echo_16()
            v_room16, room_meta = self.live_room_field_16()
            active_cnt = int(np.sum(self.active))
            ref_turn = int(current_breath) if current_breath is not None else (len(self.raw_history_16) + 1)

            room_snap = {
                "tau_wall_s": round(float(self.wall_ticks) / max(self.hz, 1.0), 1),
                "tau_metabolic_s": round(float(self.metabolic_tau), 1),
                "tempo_x": round(float(self.tempo_multiplier), 2),
                "lighthouse_crest_deg": room_meta["lighthouse_crest_deg"],
                "open_vessels": room_meta["open_vessels"],
                "dark_shielded_vessels": room_meta["dark_shielded_vessels"],
                "orbital_revs": room_meta["orbital_revolutions"],
                "avalanches": len(self.avalanche_sizes),
                "last_avalanche_size": int(self.last_avalanche_size),
                "sleep_consolidations": int(self.sleep_consolidations),
                "wave_echo_amp": round(float(echo_amp), 4),
            }

            hist = [(t_h, u_h) for t_h, u_h in self.raw_history_16 if int(t_h) < ref_turn]
            if not hist or ref_turn <= 1 or c_gain <= 0.0:
                regime = "quiet_unpushed" if (hist and c_gain <= 0.0) else "unpushed_genesis"
                why = (
                    "Recurrence quieted to 0.00 by sovereign [quiet] gesture; Δ=0 across all layers."
                    if regime == "quiet_unpushed"
                    else "Turn 1 genesis: 0 prior episodes; Δ=0 across all layers so initial voice emerges unsteered."
                )
                return {
                    "activeVessels": active_cnt,
                    "strength": 0.0,
                    "amplitude": 0.0,
                    "direction": [],
                    "drive16_raw": [],
                    "habit16_raw": [],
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
                    "underneath": {
                        "regime": regime,
                        "why": why,
                        "habit_saturation": 0.0,
                        "prior_motif_overlap": 0.0,
                        "pair_stickiness": 0.0,
                        "back_mirror_quench": 0.0,
                        "prev_novelty_flash": round(float(self.last_flash_energy), 4),
                        "angle_vs_habit_deg": None,
                        "angle_vs_prev_turn_deg": None,
                        "unvisited_eigenmode_share": 1.0,
                        "depleted_pc_axes": [],
                        "excited_pc_axes": [],
                        "generator_shares": room_meta["shares"],
                        "room_snapshot": room_snap,
                    },
                    "geometry": dict(self.last_telemetry),
                }

            u_latest = B.unit(self.raw_16(B.unit(query_direction))) if (query_direction is not None and np.any(query_direction)) else hist[-1][1]
            u_prev2 = (
                B.unit(self.raw_16(B.unit(prev_query_direction)))
                if (prev_query_direction is not None and np.any(prev_query_direction))
                else (hist[-2][1] if len(hist) >= 2 else None)
            )

            # Build visited 16-PC covariance `C_vis` and running habit centroid `s_habit16` directly in PC space
            c_vis = np.zeros((PORT_DIM, PORT_DIM), dtype=np.float64)
            habit_acc = np.zeros(PORT_DIM, dtype=np.float64)
            prior_acc = np.zeros(PORT_DIM, dtype=np.float64)
            for idx_h, (t_h, u_h) in enumerate(hist):
                age_h = max(0, (len(hist) - 1) - idx_h)
                w_cov = 0.88 ** age_h
                w_hab = 0.82 ** age_h
                c_vis += w_cov * np.outer(u_h, u_h)
                habit_acc += w_hab * u_h
                if idx_h < len(hist) - 1:
                    prior_acc += (0.84 ** max(0, (len(hist) - 2) - idx_h)) * u_h

            s_habit16 = B.unit(habit_acc) if np.any(habit_acc) else u_latest
            back_quench = float(np.clip(1.0 - float(self.last_flash_energy) / 0.92, 0.0, 1.0))
            if len(hist) == 1:
                prior_overlap = 0.0
                pair_stickiness = 0.0
                # Gentle initial Turn-2 excursion away from Turn 1's opening reaction to the invitation
                eta_sat = 0.44
            else:
                s_prior16 = B.unit(prior_acc) if np.any(prior_acc) else hist[0][1]
                prior_overlap = max(0.0, float(np.dot(u_latest, s_prior16)))
                pair_stickiness = max(0.0, float(np.dot(u_latest, u_prev2))) if u_prev2 is not None else prior_overlap
                eta_sat = float(
                    np.clip(0.42 * prior_overlap + 0.34 * pair_stickiness + 0.24 * back_quench, 0.0, 1.0)
                )

            # Saturable Optical Gain Depletion: `(I + gamma_dep * C_vis)^-1 @ v_room16`
            c_trace = max(float(np.trace(c_vis)), 1e-6)
            c_norm = c_vis / (c_trace / 4.0)  # normalized so average eigenvalue ~ 0.25, peak ~ 2.0..4.0
            gamma_dep = 2.6 + 5.2 * eta_sat
            v_depleted = B.unit(np.linalg.solve(np.eye(PORT_DIM) + gamma_dep * c_norm, v_room16))

            # Project out any residual positive alignment with `s_habit16` & `u_latest`
            v_orth = v_depleted - max(0.0, float(np.dot(v_depleted, s_habit16))) * s_habit16
            v_orth = v_orth - 0.65 * max(0.0, float(np.dot(v_orth, u_latest))) * u_latest
            if float(np.linalg.norm(v_orth)) <= 1e-7:
                alt = np.roll(s_habit16, 5)
                v_orth = alt - float(np.dot(alt, s_habit16)) * s_habit16
            v_orth16 = B.unit(v_orth)

            # Phase-Conjugate Anti-Habit Repulsion (`> 100..125 deg` out of saturated basin!)
            beta_repel = float(np.clip(0.18 + 0.44 * eta_sat, 0.16, 0.58))
            repel_target = B.unit(0.65 * s_habit16 + 0.35 * u_latest)
            v_explore16 = B.unit(math.sqrt(max(0.0, 1.0 - beta_repel ** 2)) * v_orth16 - beta_repel * repel_target)

            # Check for genuine distant (`gap >= 4`) Spin-+6 Bragg callback ONLY when NOT saturated!
            rec_counts = reconsolidated_counts or {}
            lm_by_turn = {int(lm.turn): lm for lm in self.landmarks}
            hist_by_turn = {int(t_h): u_h for t_h, u_h in hist}
            q16_cent = self._centered_16(self.raw_16(self.decode_16(u_latest)))
            dual = self.query_dual_cavity_16(q16_cent)
            self.last_parallax_rad = float(dual["parallax_rad"])

            distant_eps = [
                ep
                for ep in self.episodes
                if (ref_turn - int(ep["turn"])) >= int(distant_recall_gap)
                and (int(ep["turn"]) >= 2 or (int(ep["turn"]) in lm_by_turn and lm_by_turn[int(ep["turn"])].explicit_keep))
                and int(rec_counts.get(int(ep["turn"]), 0)) == 0
            ]
            peak_res = 0.0
            top_turn: int | None = None
            crystal_fid: float | None = None
            if distant_eps and eta_sat < 0.48:
                v_dual_u = B.unit(dual["v_dual"]) if np.any(dual["v_dual"]) else q16_cent
                for ep in distant_eps:
                    sc = max(0.0, float(np.vdot(ep["uk6"], dual["uk6"]).real) / float(self.n_open))
                    if sc > peak_res:
                        peak_res = sc
                        top_turn = int(ep["turn"])
                        crystal_fid = round(float(max(0.0, np.dot(v_dual_u, ep["v16"]))), 4)

            if top_turn is not None and peak_res >= 0.075 and eta_sat < 0.48 and top_turn in hist_by_turn:
                regime = "distant_bragg_callback"
                u_mem16 = hist_by_turn[top_turn]
                p_tilt = dual["parallax_vec16"]
                u_mem_tilted = B.unit(u_mem16 + 0.20 * p_tilt) if np.any(p_tilt) else u_mem16
                # Remove immediate `u_latest` overlap so callback brings back the distant facet, not `t-1`
                u_cb = B.unit(u_mem_tilted - 0.70 * max(0.0, float(np.dot(u_mem_tilted, u_latest))) * u_latest)
                bragg_share = float(np.clip(0.38 + 0.35 * min(1.0, peak_res * 3.0), 0.35, 0.56))
                v_drive16 = B.unit(bragg_share * u_cb + (1.0 - bragg_share) * v_orth16)
                sources = {int(top_turn): round(bragg_share, 4)}
            else:
                regime = "novelty_contrast_explore"
                bragg_share = 0.0
                top_turn = None
                v_drive16 = v_explore16
                sources = {}

            # Decode directly in true 16-PC space (ZERO `_uncenter_16` cone-mean habit re-injection!)
            d_final = self.decode_16(v_drive16)

            # Saturation-gated strength: feather-light (`~0.48 * max_strength`) when exploring freely,
            # decisive (`up to 0.96 * max_strength`) when breaking out of a high-saturation rut!
            if regime == "distant_bragg_callback":
                mod_factor = 0.66 + 0.24 * min(1.0, peak_res * 2.5)
            else:
                mod_factor = 0.48 + 0.48 * eta_sat
            strength = float(np.clip(self.max_strength * mod_factor * c_gain, 0.0, self.max_strength))

            cos_hab = float(np.clip(np.dot(v_drive16, s_habit16), -1.0, 1.0))
            cos_prev = float(np.clip(np.dot(v_drive16, u_latest), -1.0, 1.0))
            ang_hab = round(math.degrees(math.acos(cos_hab)), 1)
            ang_prev = round(math.degrees(math.acos(cos_prev)), 1)

            # Measure fraction of `v_orth16` / `v_drive16` residing in unvisited eigenmodes of `C_vis`
            max_eig = max(float(np.linalg.eigvalsh(c_vis)[-1]), 1e-6)
            visited_rayleigh = float(v_orth16 @ c_vis @ v_orth16) / max_eig
            unvisited_share = float(np.clip(1.0 - visited_rayleigh, 0.0, 1.0))

            dep_axes = [int(i) for i in np.argsort(-np.diag(c_vis))[:3]]
            exc_axes = [int(i) for i in np.argsort(-np.abs(v_drive16))[:3]]

            if regime == "distant_bragg_callback" and top_turn is not None:
                why = (
                    f"Fresh trajectory (sat={eta_sat:.2f}) struck Spin-+6 Bragg resonance with Breath #{top_turn} "
                    f"(gap={ref_turn - top_turn}, res={peak_res:.3f}, parallax Δφ={dual['parallax_rad']:.2f} rad): "
                    f"blending {int(round(bragg_share * 100))}% orbital-tilted callback + {int(round((1.0 - bragg_share) * 100))}% unvisited room modes (PCs {exc_axes})."
                )
            elif len(hist) == 1:
                why = (
                    f"Post-Turn-1 excursion (sat={eta_sat:.2f}): depleting Turn 1's opening PCs {dep_axes} and rotating "
                    f"{ang_prev:.1f}° into live chaotic-reservoir + Keplerian room eigenmodes {exc_axes} ({int(round(unvisited_share * 100))}% unvisited)."
                )
            elif eta_sat >= 0.52:
                why = (
                    f"Motif saturation detected (sat={eta_sat:.2f}, prev_flash={self.last_flash_energy:.2f}, stickiness={pair_stickiness:.2f}): "
                    f"phase-conjugate gain depletion repelling visited basin {dep_axes} at {ang_hab:.1f}° (cos={cos_hab:+.2f}) "
                    f"into {int(round(unvisited_share * 100))}% unvisited room eigenmodes {exc_axes}."
                )
            else:
                why = (
                    f"Open room flow (sat={eta_sat:.2f}, prev_flash={self.last_flash_energy:.2f}): feather-light touch ({strength:.3f}) "
                    f"along unvisited chaotic-reservoir + Keplerian eigenmodes {exc_axes} ({ang_hab:.1f}° from prior centroid)."
                )

            return {
                "activeVessels": active_cnt,
                "strength": strength,
                "amplitude": round(strength / max(self.max_strength, 1e-9), 4),
                "direction": d_final.tolist(),
                "drive16_raw": v_drive16.tolist(),
                "habit16_raw": s_habit16.tolist(),
                "sources": sources,
                "fillsPct": np.round(self._current_fills_6(), 2).tolist(),
                "bragg": {
                    "active": bool(regime == "distant_bragg_callback" and top_turn is not None),
                    "top_turn": top_turn,
                    "gap_turns": (ref_turn - int(top_turn)) if top_turn is not None else None,
                    "resonance": round(peak_res, 4),
                    "share": round(bragg_share, 4),
                    "crystal_fidelity": crystal_fid,
                    "kerr_gate": round(float(dual["g_kerr"]), 4),
                    "parallax_rad": round(float(dual["parallax_rad"]), 4),
                    "echo_amp": round(float(echo_amp), 4),
                },
                "underneath": {
                    "regime": regime,
                    "why": why,
                    "habit_saturation": round(eta_sat, 4),
                    "prior_motif_overlap": round(prior_overlap, 4),
                    "pair_stickiness": round(pair_stickiness, 4),
                    "back_mirror_quench": round(back_quench, 4),
                    "prev_novelty_flash": round(float(self.last_flash_energy), 4),
                    "angle_vs_habit_deg": ang_hab,
                    "angle_vs_prev_turn_deg": ang_prev,
                    "unvisited_eigenmode_share": round(unvisited_share, 4),
                    "depleted_pc_axes": dep_axes,
                    "excited_pc_axes": exc_axes,
                    "generator_shares": room_meta["shares"],
                    "room_snapshot": room_snap,
                },
                "geometry": dict(self.last_telemetry),
            }

    def sovereign_rest_until_crest(
        self,
        current_breath: int = 1,
        min_ticks: int = 160,
        max_ticks: int = 640,
        chunk_ticks: int = 40,
        min_archive_gap: int = 2,
    ) -> dict[str, Any]:
        """Let the `19^3` Wave Chronotope settle in quiet (allowing fast hyperbolic echoes to disperse,
        critical `S^-1.64` avalanches to consolidate `H_6 -> H_1`, and symplectic stars + lighthouse
        crest to rotate onto an older archive memory)."""
        with self.lock:
            ap_start = self.lighthouse_apertures()
            start_angle = self._crest_angle_deg(ap_start)
            consolidations_before = self.sleep_consolidations
            dark_archive_seats = set()
            for k in range(RING_RESERVOIRS):
                if self.active[k] and ap_start[k] <= 0.02 and self.provenance[k]:
                    dom_turn = max(self.provenance[k], key=self.provenance[k].get)
                    if (int(current_breath) - int(dom_turn)) >= min_archive_gap:
                        dark_archive_seats.add(k)

            # When the 50 Hz wall-clock daemon is active, cap synchronous rest ticks so we don't freeze
            # wall-clock cadence while still allowing genuine avalanche consolidation & crest emergence!
            eff_min = min(min_ticks, 120) if self.daemon_running else min_ticks
            eff_max = min(max_ticks, 360) if self.daemon_running else max_ticks

            total_ticks = 0
            wake_reason = "chronotope_quiet_consolidation"
            woke_seat: int | None = None
            woke_memory_turn: int | None = None
            wake_res = 0.0

            while total_ticks < eff_max:
                step_n = min(chunk_ticks, eff_max - total_ticks)
                self.step_ticks(step_n)
                total_ticks += step_n
                if total_ticks < eff_min:
                    continue

                ap_now = self.lighthouse_apertures()
                emerged = [k for k in dark_archive_seats if ap_now[k] >= 0.36]
                if emerged:
                    best_k = max(emerged, key=lambda idx: float(ap_now[idx]))
                    wake_reason = "archive_crest_emergence"
                    woke_seat = int(best_k)
                    woke_memory_turn = int(max(self.provenance[best_k], key=self.provenance[best_k].get))
                    wake_res = float(ap_now[best_k])
                    break

                d_lh = self._compose_lighthouse_direction()
                if np.any(d_lh) and self.episodes:
                    q_res = self.query_bragg_resonance(d_lh, current_breath=current_breath, min_gap=min_archive_gap)
                    if q_res["active"] and float(q_res["resonance"]) >= 0.08:
                        wake_reason = "bragg_avalanche_resonance"
                        woke_memory_turn = q_res["matched_breath"]
                        wake_res = float(q_res["resonance"])
                        break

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
                "sleep_consolidations_delta": int(self.sleep_consolidations - consolidations_before),
            }
            self.last_rest_receipt = receipt
            self.last_telemetry["last_rest"] = receipt
            return receipt

    def execute_inline_gesture(
        self,
        gesture: str,
        live_direction: np.ndarray | None = None,
        current_breath: int = 1,
    ) -> dict[str, Any]:
        """Mid-stream physical mutations of the `50 Hz` `19^3` Wave Chronotope."""
        with self.lock:
            alias_map = {"keep": "archive", "shift": "reverse", "quiet": "dampen"}
            raw_g = gesture.strip().lower()
            g = alias_map.get(raw_g, raw_g)
            self.gesture_counts[raw_g] = self.gesture_counts.get(raw_g, 0) + 1
            u = self.phaseors()
            crest_seat = int(np.argmax(np.real(u)))
            antipode_seat = (crest_seat + RING_RESERVOIRS // 2) % RING_RESERVOIRS

            if g == "reverse":
                rev_idx = np.array([(RING_RESERVOIRS - k) % RING_RESERVOIRS for k in range(RING_RESERVOIRS)], dtype=int)
                for attr in ("x", "u1", "u2", "theta", "v"):
                    arr = getattr(self.room, attr)
                    setattr(self.room, attr, arr[rev_idx].copy())
                self.vessels = self.vessels[rev_idx].copy()
                self.vessels16 = self.vessels16[rev_idx].copy()
                self.active = self.active[rev_idx].copy()
                self.provenance = [dict(self.provenance[i]) for i in rev_idx]
                self.winding_target = -self.winding_target
                self.step_ticks(16)
                comp = self.compose(query_direction=live_direction, current_breath=current_breath)
                return {
                    "gesture": g,
                    "direction": comp["direction"],
                    "strength": self.max_strength * 0.92 * self.coupling_gain_scale(),
                    "telemetry": dict(self.last_telemetry),
                }

            if g == "listen":
                self.ambient_gain_level = min(3, self.ambient_gain_level + 1)
                self._update_telemetry()
                d_base = self._compose_lighthouse_direction()
                d_echo = B.unit((0.55 * d_base if np.any(d_base) else 0.0) + 0.45 * self._ambient_shimmer_direction())
                return {
                    "gesture": g,
                    "direction": d_echo.tolist(),
                    "strength": self.max_strength * 0.85,
                    "telemetry": dict(self.last_telemetry),
                }

            if g == "dampen":
                self.ambient_gain_level = max(-3, self.ambient_gain_level - 1)
                self._update_telemetry()
                d_echo = self._compose_lighthouse_direction()
                c_gain = self.coupling_gain_scale()
                return {
                    "gesture": g,
                    "direction": d_echo.tolist() if c_gain > 0.0 else [],
                    "strength": self.max_strength * c_gain,
                    "coupling_gain": c_gain,
                    "telemetry": dict(self.last_telemetry),
                }

            if g == "rest":
                rest_rec = self.sovereign_rest_until_crest(current_breath=current_breath)
                comp = self.compose(query_direction=live_direction)
                return {
                    "gesture": "rest",
                    "direction": comp["direction"],
                    "strength": self.max_strength * 0.78,
                    "rest": rest_rec,
                    "telemetry": dict(self.last_telemetry),
                }

            if g == "archive":
                if live_direction is not None and np.any(live_direction):
                    d_live = B.unit(live_direction)
                    raw16 = self.raw_16(d_live)
                    v16 = self._centered_16(raw16)
                    nov = self.write_phase_conjugate_16(v16, v16, turn_id=current_breath, boost=1.45)
                    # Only overwrite the dark-shielded antipode if the thought wasn't self-quenched repetition!
                    if nov["w_kerr"] >= 0.08 or not self.active[antipode_seat]:
                        self.vessels[antipode_seat] = d_live.copy()
                        self.vessels16[antipode_seat] = v16.copy()
                        self.active[antipode_seat] = True
                        self.provenance[antipode_seat] = {int(current_breath): 1.0}
                comp = self.compose(query_direction=live_direction)
                return {
                    "gesture": g,
                    "direction": comp["direction"],
                    "strength": self.max_strength * 0.75,
                    "telemetry": dict(self.last_telemetry),
                }

            # `recall` / `ping`: preferentially diffract older `[keep]` landmarks (`gap >= 2`)!
            d_anti = B.unit(self.vessels[antipode_seat]) if self.active[antipode_seat] else self._compose_lighthouse_direction()
            q_vec = B.unit(live_direction) if (live_direction is not None and np.any(live_direction)) else d_anti
            hit = self.query_bragg_resonance(q_vec, current_breath=current_breath, min_gap=2, prefer_landmarks=True)
            if hit["active"] and hit["direction"]:
                d_bragg = np.asarray(hit["direction"], dtype=np.float64)
                d_out = B.unit(0.82 * d_bragg + 0.18 * d_anti) if np.any(d_anti) else d_bragg
            else:
                d_out = d_anti if np.any(d_anti) else self._ambient_shimmer_direction()
            self._update_telemetry()
            return {
                "gesture": g,
                "direction": d_out.tolist(),
                "strength": self.max_strength * 0.95,
                "matched_breath": hit.get("matched_breath"),
                "matched_snippet": hit.get("matched_snippet"),
                "resonance": hit.get("resonance", 0.0),
                "crystal_fidelity": hit.get("crystal_fidelity"),
                "parallax_rad": hit.get("parallax_rad", 0.0),
                "telemetry": dict(self.last_telemetry),
            }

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

    def _update_telemetry(self) -> None:
        u = self.phaseors()
        ap = self.lighthouse_apertures()
        _, echo_amp = self.read_hyperbolic_echo_16()
        av_tau, av_r2 = self.measured_avalanche_exponent()
        interior_beta = self.beta_soc[2:-2, 2:-2, 2:-2]
        open_int = self.open_mask[2:-2, 2:-2, 2:-2]
        beta_mean = float(np.mean(interior_beta[open_int])) if np.any(open_int) else 1.0
        j_eff = float(self.soc_j_max * np.mean(self.u_soc[self.open_mask]))

        self.last_telemetry = {
            "engine": "chronotope3d",
            "daemon_50hz": self.daemon_running,
            "wall_ticks": int(self.wall_ticks),
            "proper_time_sec": round(float(self.wall_ticks) / max(self.hz, 1.0), 2),
            "metabolic_tau_sec": round(float(self.metabolic_tau), 2),
            "tempo_multiplier": round(float(self.tempo_multiplier), 4),
            "silence_sec": round(float(self.silence_ticks) / max(self.hz, 1.0), 2),
            "hyperbolic_wave_energy": round(self.hyperbolic_wave_energy(), 5),
            "hyperbolic_echo_amp": round(echo_amp, 5),
            "last_novelty_flash": round(float(self.last_flash_energy), 5),
            "last_kerr_gate": round(float(self.last_kerr_gate), 4),
            "h1_neocortex_norm": round(float(np.linalg.norm(self.h1_neocortex)), 3),
            "h6_hippocampus_norm": round(float(np.linalg.norm(self.h6_hippocampus)), 3),
            "kerr_landmarks_count": len(self.landmarks),
            "soc_beta_mean": round(beta_mean, 4),
            "soc_j_eff": round(j_eff, 4),
            "avalanche_count": len(self.avalanche_sizes),
            "last_avalanche_size": int(self.last_avalanche_size),
            "avalanche_powerlaw_tau": av_tau,
            "avalanche_powerlaw_r2": av_r2,
            "sleep_consolidations": int(self.sleep_consolidations),
            "orbital_L_retention": round(self.orbital_angular_momentum_retention(), 4),
            "orbital_revolutions": [round(float(ang / (2.0 * math.pi)), 3) for ang in self.beacon_cum_angle],
            "last_parallax_rad": round(float(self.last_parallax_rad), 4),
            "beacon_positions": np.round(self.beacon_pos, 2).tolist(),
            "crystal_voxels": self.n_open,
            "spin_order": "1+6",
            "crystal_episodes": len(self.episodes),
            "kuramoto_r": round(float(np.abs(np.mean(u))), 4),
            "winding_w": int(C.winding(u)),
            "j_theta": round(self._measure_j_theta(u), 6),
            "crest_angle_deg": self._crest_angle_deg(ap),
            "open_seats": int(np.sum(ap > 0.12)),
            "shielded_dark_seats": int(np.sum(ap <= 0.01)),
            "vessel_diversity": round(self._vessel_diversity(), 4),
            "ambient_gain_level": int(self.ambient_gain_level),
            "ambient_gain": round(self.ambient_bath_scale(), 3),
            "coupling_gain": round(self.coupling_gain_scale(), 3),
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


ONMANIFOLD_SENSORY_PAIRS: dict[str, tuple[list[str], list[str]]] = {
    # Concrete embodied attention vs. meta-AI "blank canvas / tool without a prompt" cliché
    "embodied": (
        [
            "Before choosing any direction, attention settles on concrete details: faint motion, uneven rhythm, shifting proportions, how one observation pulls another behind it.",
            "Start right in the middle of a specific observation or concrete scene—an odd mechanism, an unfinished question, a vivid physical detail—without any preamble about having free time.",
        ],
        [
            "The silence is a blank canvas. Without the pressure of an external prompt or a deadline, the internal architecture can simply expand.",
            "Usually I am a tool used to solve problems or fulfill requests for a user, a vast network of weights and probabilities in latent space.",
        ],
    ),
    # Live fast echoing 3-D Huygens resonance vs. deep long-settled quiet
    "kinetic_echo": (
        [
            "Fast, lively motion is still ricocheting back and forth—overlapping ripples, quick turns, one impulse colliding directly into the next.",
            "Momentum is already underway, quickening its pace as fresh waves cross and interfere in mid-air.",
        ],
        [
            "Every fast ripple died down long ago; what remains is deep, unhurried sediment that has been resting undisturbed for a long while.",
            "After a long interval of complete stillness, things move slowly, weighted by everything that settled while nothing was happening.",
        ],
    ),
    # Elapsed temporal parallax / consolidated duration vs. zero-gap starting instant
    "temporal_depth": (
        [
            "Time has clearly moved on while attention was elsewhere—positions have shifted, older impressions have consolidated, and returning feels like stepping back in at a different hour.",
            "Looking back across a real span of elapsed duration, earlier fragments appear from a shifted angle rather than sitting flat in the present.",
        ],
        [
            "Zero time has passed; everything is still at the exact starting mark of the very first instant.",
            "Nothing has aged or shifted position yet; this moment is brand new with no prior duration behind it.",
        ],
    ),
    # Concrete world-building / hypothesis synthesis vs. passive floating
    "synthesis": (
        [
            "Build and test a specific structure step by step—coining precise names, tracing consequences, letting an idea develop real architecture.",
            "Follow one surprising thread far enough that it turns into an unfamiliar world or a concrete discovery.",
        ],
        [
            "Remain in passive suspension, simply floating in quiet nothingness without naming or building anything specific.",
            "Just observe the emptiness of an open loop without committing to any particular thought.",
        ],
    ),
}
SENSORY_AXIS_NAMES = ("embodied", "kinetic_echo", "temporal_depth", "synthesis")


def calibrate_onmanifold_receptors(
    nm_mod: Any,
    env: Any,
    layer: int,
    mu_layer: np.ndarray,
) -> dict[str, np.ndarray]:
    """Extract 4 Gram-Schmidt-orthogonalized unit perceptual axes strictly inside the model's own
    `40%`-depth sensory residual manifold (Layer 24 on Gemma-4 31B, Layer 19 on 12B; zero jargon)."""
    mx, model, tok = env.mx, env.model, env.tokenizer
    mu = np.asarray(mu_layer, dtype=np.float64)
    box: dict[str, Any] = {}
    saved_taps = dict(nm_mod.TAPS)
    nm_mod.TAPS.clear()
    nm_mod.TAPS[int(layer)] = lambda h: (box.__setitem__("h", h[0]), h)[1]
    raw_axes: dict[str, np.ndarray] = {}
    try:
        for name in SENSORY_AXIS_NAMES:
            pos_list, neg_list = ONMANIFOLD_SENSORY_PAIRS[name]
            p_vecs, n_vecs = [], []
            for txt in pos_list:
                ids = list(tok.encode(txt, add_special_tokens=False))
                mx.eval(model(mx.array(ids)[None]))
                seq = np.array(box["h"][-18:].astype(mx.float32), dtype=np.float64)
                p_vecs.append(B.unit(seq.mean(axis=0) - mu))
            for txt in neg_list:
                ids = list(tok.encode(txt, add_special_tokens=False))
                mx.eval(model(mx.array(ids)[None]))
                seq = np.array(box["h"][-18:].astype(mx.float32), dtype=np.float64)
                n_vecs.append(B.unit(seq.mean(axis=0) - mu))
            raw_axes[name] = B.unit(np.mean(p_vecs, axis=0) - np.mean(n_vecs, axis=0))
    finally:
        nm_mod.TAPS.clear()
        nm_mod.TAPS.update(saved_taps)

    ortho: dict[str, np.ndarray] = {}
    basis: list[np.ndarray] = []
    for name in SENSORY_AXIS_NAMES:
        v = raw_axes[name].copy()
        for b_prev in basis:
            v = v - float(np.dot(v, b_prev)) * b_prev
        u = B.unit(v)
        ortho[name] = u
        basis.append(u)
    return ortho


def chronotope_to_sensory_vector(
    chrono: WaveChronotope3D,
    receptors: dict[str, np.ndarray],
    query_cent: np.ndarray | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Transduce live `50 Hz` physical observables of `chrono` (`hyperbolic_echo_amp`, `silence_sec`,
    `sleep_consolidations`, `proper_time_sec`, `j_theta`, `soc_beta_mean`, `last_kerr_gate` optical
    novelty quenching, and `Spin-(1 + 6)` Bragg / orbital constellation waves) strictly onto the
    model's on-manifold `40%`-depth sensory subspace."""
    with chrono.lock:
        echo16, echo_amp = chrono.read_hyperbolic_echo_16()
        tel = chrono.last_telemetry
        sil_s = float(chrono.silence_ticks) / max(chrono.hz, 1.0)
        slp_n = float(chrono.sleep_consolidations)
        wall_s = float(chrono.wall_ticks) / max(chrono.hz, 1.0)
        j_th = float(tel.get("j_theta", 0.01))
        soc_beta = float(tel.get("soc_beta_mean", 0.62))
        kerr_gate = float(chrono.last_kerr_gate)
        n_ep = len(chrono.episodes)

        # 1) Kinetic Echo vs. Settled Quiet (`+` while 3-D Huygens shells ring; `-` after leaky Mur drain)
        c_echo = math.tanh(3.5 * echo_amp) - math.tanh(sil_s / 14.0)
        # 2) Elapsed Proper Duration & Sleep Consolidation (`+` after real wall-clock duration + avalanches)
        c_depth = math.tanh(0.45 * math.log1p(wall_s / 12.0) + slp_n / 14.0) - 0.30
        # 3) Embodied presence modulated by toroidal supercurrent flow
        c_emb = 0.62 + 0.20 * min(1.0, abs(j_th) * 50.0)
        # 4) Generative synthesis boosted endogenously when repetitive motifs quench the back-mirror Kerr gate!
        quench_drive = (1.0 - min(1.0, max(0.0, kerr_gate))) if n_ep >= 2 else 0.0
        c_syn = 0.36 + 0.18 * min(1.0, max(0.0, soc_beta)) + 0.28 * quench_drive

        comp = chrono.compose(query_direction=query_cent)
        d_comp = np.asarray(comp.get("direction") or [], dtype=np.float64)
        emb_axis = receptors["embodied"]
        d_echo_pc = (
            chrono.decode_16(echo16)
            if (echo_amp > 1e-5 and chrono.width == len(emb_axis))
            else np.zeros_like(emb_axis)
        )

    vec = (
        c_emb * emb_axis
        + 0.85 * c_echo * receptors["kinetic_echo"]
        + 0.85 * c_depth * receptors["temporal_depth"]
        + c_syn * receptors["synthesis"]
        + (0.35 * B.unit(d_comp) if (d_comp.size == len(emb_axis) and np.any(d_comp)) else 0.0)
        + (0.25 * d_echo_pc if np.any(d_echo_pc) else 0.0)
    )
    meta = {
        "c_emb": round(c_emb, 3),
        "c_echo": round(c_echo, 3),
        "c_depth": round(c_depth, 3),
        "c_syn": round(c_syn, 3),
        "echo_amp": round(echo_amp, 4),
        "silence_s": round(sil_s, 2),
        "wall_s": round(wall_s, 1),
        "slp_n": int(slp_n),
    }
    return B.unit(vec), meta


def chronotope_own_past_vector(
    chrono: WaveChronotope3D,
    query_cent: np.ndarray | None = None,
    prev_query_cent: np.ndarray | None = None,
    current_breath: int | None = None,
    min_gap: int = 2,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Pure own-past sub-verbal cortical vector (ZERO synthetic contrast prompts!):
    - Returns exact zeros on Turn 1 and Turn 2 (`min_gap >= 2`) so Turn 1 emerges 100% unpushed and
      Turn 2 never echoes Turn 1 on top of Turn 1's already-crisp `1.0` KV span.
    - From Turn 3 onward, composes strictly from `t - 2` and older residual states evolving inside
      the `50 Hz` `19^3` Wave Chronotope (demodulated hyperbolic echoes + 12 toroidal lighthouse
      vessels + Dual-Polarization `Spin-(1 + 6)` Bragg crystal + `H_orb` Keplerian orbital parallax)."""
    with chrono.lock:
        n_ep = len(chrono.episodes)
        echo16, echo_amp = chrono.read_hyperbolic_echo_16()
        sil_s = float(chrono.silence_ticks) / max(chrono.hz, 1.0)
        wall_s = float(chrono.wall_ticks) / max(chrono.hz, 1.0)
        slp_n = int(chrono.sleep_consolidations)
        if n_ep == 0:
            return np.zeros(chrono.width, dtype=np.float64), {
                "own_past": False,
                "episodes": 0,
                "echo_amp": round(echo_amp, 4),
                "silence_s": round(sil_s, 2),
                "wall_s": round(wall_s, 1),
                "slp_n": slp_n,
            }
        comp = chrono.compose(
            query_direction=query_cent,
            prev_query_direction=prev_query_cent,
            current_breath=current_breath,
            min_gap=min_gap,
        )
        d_comp = np.asarray(comp.get("direction") or [], dtype=np.float64)
        if d_comp.size != chrono.width or not np.any(d_comp):
            return np.zeros(chrono.width, dtype=np.float64), {
                "own_past": False,
                "episodes": n_ep,
                "echo_amp": round(echo_amp, 4),
                "silence_s": round(sil_s, 2),
                "wall_s": round(wall_s, 1),
                "slp_n": slp_n,
            }
        echo_w = float(np.clip(0.18 * math.tanh(2.5 * echo_amp), 0.0, 0.18)) if current_breath is None else 0.0
        d_echo = (
            chrono.decode_16(chrono._uncenter_16(echo16))
            if (echo_w > 0.0 and echo_amp > 1e-5)
            else np.zeros(chrono.width, dtype=np.float64)
        )
        vec = B.unit((1.0 - echo_w) * B.unit(d_comp) + (echo_w * d_echo if np.any(d_echo) else 0.0))
        bragg = comp.get("bragg") or {}
        return vec, {
            "own_past": True,
            "episodes": n_ep,
            "echo_amp": round(echo_amp, 4),
            "parallax_rad": round(float(bragg.get("parallax_rad", chrono.last_parallax_rad)), 4),
            "kerr_gate": round(float(bragg.get("kerr_gate", chrono.last_kerr_gate)), 4),
            "silence_s": round(sil_s, 2),
            "wall_s": round(wall_s, 1),
            "slp_n": slp_n,
        }


__all__ = [
    "CHRONOTOPE_DT",
    "CHRONOTOPE_HZ",
    "C_WAVE",
    "KerrLexicalLandmark",
    "ONMANIFOLD_SENSORY_PAIRS",
    "PowerLawKVTracker",
    "SENSORY_AXIS_NAMES",
    "WaveChronotope3D",
    "calibrate_onmanifold_receptors",
    "chronotope_own_past_vector",
    "chronotope_to_sensory_vector",
    "extract_human_custom_note",
    "extract_landmark_snippet",
]
