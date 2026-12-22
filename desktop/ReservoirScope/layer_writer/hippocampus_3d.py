#!/usr/bin/env python3
"""3-D Spatial Hippocampus bridge for Reservoir Scope's live MLX layer writer (S-022).

Couples two physical memory organs inside one `19 x 19 x 19` (`6,859`-voxel) 3-D Dirichlet wave
cube (`reach -> 1/6`, true `1 / r^2` radial force, `lock_solve/cube3d.py` & `llm_hippocampus.py`):

  1. Organ 1 — `19^3` Spin-+6 Volume Bragg Crystal (`H in C^{19x19x19}`, fixed `O(1)` volume):
     Illuminates the `19^3` room from 16 sensory-adapted Front-Face Key glass ports (`z = 1`)
     using speckle-free circularly polarized Spin-+6 Kerr waves `U_{+6}(k) = (Z(k) / |Z(k)|)^6`
     (`|U_{+6}|^2 == 1` everywhere) and writes associative gratings `Z_V(v) * conj(U_{+6}(k))`
     against 16 orthonormal Back-Face Value glass ports (`z = 17`). Before each turn, the live
     trajectory queries `H` in fixed `O(1)` crystal volume to diffract sharp episodic recalls from
     turns `<= t - 2`.

  2. Organ 2 — 6 Free-Floating Self-Rewiring 3-D Chaotic Reservoir Planets (`r_k(t) in [2.5, 15.5]^3`):
     Six 64-unit edge-of-chaos oscillatory reservoirs (`55-78%` natural fill breathing band,
     `research/arms/beneath_reference.py`) float at continuous 3-D coordinates inside the cube.
     Instead of a static coupling matrix, inter-planet coupling is mediated physically by the 3-D
     Helmholtz wave overlap `W(r(t))`. Fed by the writer's token-by-token residual stream
     (`16` Layer-43 principal coordinates + `hesitation` + `surprise`), the six planets drift
     along the local 3-D phase-locked wave-field gradient (`f_phase - f_ster + f_bowl`, zero
     backpropagation), sculpting `W(r(t))` as conversational themes evolve while gating the
     sub-verbal hidden-layer push tide.

Numpy only; no model weights are loaded here. Laptop apparatus; never evidence about Astrid or Minime.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "research" / "arms") not in sys.path:
    sys.path.insert(0, str(ROOT / "research" / "arms"))
if str(ROOT / "lock_solve") not in sys.path:
    sys.path.insert(0, str(ROOT / "lock_solve"))

import beneath_reference as B  # noqa: E402
import cube3d as C3  # noqa: E402
import world_primitives as WP  # noqa: E402

PORT_DIM = 16
CRYSTAL_VOXELS = C3.CUBE ** 3  # 6,859 voxels
SPIN_ORDER = 6
CRYSTAL_DECAY = 0.994
SIGMA_PLANET = 1.20
AMBIENT_SHIMMER_TABLE = {-3: 0.015, -2: 0.040, -1: 0.080, 0: 0.150, 1: 0.280, 2: 0.460, 3: 0.680}


def _initial_octahedral_positions(replicate: int) -> np.ndarray:
    """Place 6 planets around the 3-D cube center `(9, 9, 9)` on octahedral axes with SplitMix64 jitter."""
    axes = np.array([
        [-2.7,  0.0,  0.0],
        [ 2.7,  0.0,  0.0],
        [ 0.0, -2.7,  0.0],
        [ 0.0,  2.7,  0.0],
        [ 0.0,  0.0, -2.7],
        [ 0.0,  0.0,  2.7],
    ], dtype=np.float64)
    rng = B.SplitMix64(910_000 + 37 * int(replicate))
    jitter = np.array([[rng.normal() * 0.35 for _ in range(3)] for _ in range(B.RESERVOIRS)], dtype=np.float64)
    pos = C3.CENTER + axes + jitter
    return np.clip(pos, C3.MARGIN, C3.CUBE - 1.0 - C3.MARGIN)


def _planet_port_projections(replicate: int) -> np.ndarray:
    """Map 3 sensory channels per planet (`18` total: `16` PCs + hesitation + surprise) onto `64` units."""
    ch_per_planet = B.SENSORY_DIM // B.RESERVOIRS  # 3
    scale = 1.0 / math.sqrt(ch_per_planet)
    out = np.zeros((B.RESERVOIRS, B.NODES, ch_per_planet), dtype=np.float64)
    for k in range(B.RESERVOIRS):
        rng = B.SplitMix64(B.SENSORY_SEED + 1_009 * (k + 1) + 97 * int(replicate))
        w = np.array([[rng.signed() * scale for _ in range(ch_per_planet)] for _ in range(B.NODES)], dtype=np.float64)
        w -= w.mean(axis=0, keepdims=True)
        out[k] = w
    return out


def _ambient_bath_projections(replicate: int) -> np.ndarray:
    """Map local 3-D shared ambient wave-bath `[field, grad_z, grad_y, grad_x]` onto `64` units.

    Blends a shared common-mode receptor basis (`75%`) with body-specific tuning (`25%`) so nearby
    bodies in the `19^3` room receive genuinely correlated fluctuations from the shared wave bath.
    """
    n_feat = 4
    scale = 1.0 / math.sqrt(n_feat)
    common_rng = B.SplitMix64(510_000 + 73 * int(replicate))
    common = np.array([[common_rng.signed() * scale for _ in range(n_feat)] for _ in range(B.NODES)], dtype=np.float64)
    common -= common.mean(axis=0, keepdims=True)
    out = np.zeros((B.RESERVOIRS, B.NODES, n_feat), dtype=np.float64)
    for k in range(B.RESERVOIRS):
        rng = B.SplitMix64(520_000 + 401 * (k + 1) + 73 * int(replicate))
        local = np.array([[rng.signed() * scale for _ in range(n_feat)] for _ in range(B.NODES)], dtype=np.float64)
        local -= local.mean(axis=0, keepdims=True)
        mixed = 0.75 * common + 0.25 * local
        col_sd = np.maximum(mixed.std(axis=0, keepdims=True), 1e-8)
        out[k] = (mixed / col_sd) * scale
    return out


@dataclass
class Cube3DHippocampusBridge:
    """Complementary 3-D Spatial Hippocampus: `19^3` Spin-+6 Bragg Crystal + 6 Drifting 3-D Planets."""

    config: B.Config
    width: int
    starts: list[dict]
    pcs: np.ndarray
    pc_sd: np.ndarray
    x: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        cfg = self.config
        cfg.validate()
        pcs_arr = np.asarray(self.pcs, dtype=np.float64)
        sd_arr = np.asarray(self.pc_sd, dtype=np.float64)
        if pcs_arr.shape[0] < PORT_DIM or pcs_arr.shape[1] != self.width:
            raise ValueError(f"expected pcs shape (>={PORT_DIM}, {self.width}), got {pcs_arr.shape}")
        self.pcs16 = pcs_arr[:PORT_DIM].copy()
        self.sd16 = np.maximum(sd_arr[:PORT_DIM].copy(), 1e-8)

        # 19 x 19 x 19 Volume Bragg Crystal optical port modes & fixed complex scalar hologram H
        self.bk, self.bv3, _ = C3.build_crystal_port_modes(PORT_DIM, seed=700 + 17 * cfg.replicate)
        self.crystal_h = np.zeros((C3.CUBE, C3.CUBE, C3.CUBE), dtype=np.complex128)
        # Diagnostic registry of stored turn keys (actual vector recall comes strictly from self.crystal_h!)
        self.stored_gratings: list[tuple[int, np.ndarray, np.ndarray]] = []

        # 3-D Dirichlet Helmholtz Green's denominators (`reach -> 1/6`, true `1 / r^2` force)
        self.den_long = C3.SOLVER_DIRICHLET.denom(0.1645)
        self.den_ster = C3.SOLVER_DIRICHLET.denom(0.1420)
        self.den_syn = C3.SOLVER_DIRICHLET.denom(0.1550)
        self.inv_s2 = 1.0 / (SIGMA_PLANET * SIGMA_PLANET)
        self.triu = np.triu_indices(B.RESERVOIRS, 1)

        # 6 Free-Floating 3-D Chaotic Reservoir Planets + Actionable 3-D Room State
        self.pos = _initial_octahedral_positions(cfg.replicate)
        self.pos_initial = self.pos.copy()
        self.vel = np.zeros((B.RESERVOIRS, 3), dtype=np.float64)
        self.placed_cells: list[dict] = []
        self.medium = np.ones((C3.CUBE, C3.CUBE, C3.CUBE), dtype=np.float64)
        self.phase_screen = np.ones((C3.CUBE, C3.CUBE, C3.CUBE), dtype=np.complex128)
        self.ambient_gain_level: int = 0
        self.room_rng = B.SplitMix64(550_000 + 131 * cfg.replicate)
        self.ambient_norm = 1.0
        self.free_self_energy = 1.0
        self.ambient_field = np.zeros((C3.CUBE, C3.CUBE, C3.CUBE), dtype=np.float64)
        self._calibrate_shared_ambient_bath()
        self.pending_sweep: dict | None = None
        self.pending_nudge_probe: dict | None = None
        self.last_action_receipt: dict | None = None

        self.syn_w = self._compute_synaptic_matrix(self.pos)
        self.log_w_initial = np.log(self.syn_w[self.triu] + 1e-6)
        self.log_w_prev = self.log_w_initial.copy()

        self.weights = np.stack([B.weights_for(k) for k in range(B.RESERVOIRS)])
        # Build inter-planet fast & excitatory projections modulated dynamically by 3-D W(r(t))
        self.fast, self.axon = B.beam(700_000 + 100 * cfg.replicate)
        self.port_proj = _planet_port_projections(cfg.replicate)

        self.x = np.vstack([s["x"] for s in self.starts]).copy()
        self.u1 = np.vstack([s["u1"] for s in self.starts]).copy()
        self.u2 = np.vstack([s["u2"] for s in self.starts]).copy()
        self.theta = np.vstack([s["theta"] for s in self.starts]).copy()
        self.v = np.vstack([s["v"] for s in self.starts]).copy()
        self.cov = np.stack([s["cov"] for s in self.starts]).copy()
        self.fill = np.array([s["fill"] for s in self.starts], dtype=np.float64)

        w_row = self._normalized_synaptic_rows()
        axonal0 = np.einsum("kj,kjrc,jc->kr", w_row, self.axon, np.maximum(self.x, 0.0))
        self.axon_base = axonal0.copy()
        if cfg.coupling == B.COUPLED:
            self.theta = self.theta + cfg.beam_strength * self.axon_base

        # Local Weber-Fechner slow phase-tracker statistics for zero-backprop 3-D drift
        self.du_m = (self.u2 - self.theta).mean(axis=1)
        self.du_v = np.full(B.RESERVOIRS, 1e-4, dtype=np.float64)
        self.vm_m = self.v.mean(axis=1)
        self.vm_v = np.full(B.RESERVOIRS, 0.02, dtype=np.float64)

        self.rngs = [B.SplitMix64(B.SEEDS[k] + 50_000 * cfg.replicate) for k in range(B.RESERVOIRS)]
        self.vessels = np.zeros((B.RESERVOIRS, self.width), dtype=np.float64)
        self.active = [False] * B.RESERVOIRS
        self.provenance: list[dict[int, float]] = [{} for _ in range(B.RESERVOIRS)]
        self.prev_chord: np.ndarray | None = None
        self.total_steps = 0
        self.last_telemetry: dict = self._geometry_snapshot(drift_step=0.0, kuramoto_r=None)

    def _calibrate_shared_ambient_bath(self) -> None:
        """Calibrate free-space 3-D ambient wave-bath RMS and single-body Green's energy to `1.0` so
        placed baffles/glass physically attenuate or focus shared room static without artificial per-step renormalization."""
        cal_rng = B.SplitMix64(555_555)
        src = np.zeros((C3.CUBE, C3.CUBE, C3.CUBE), dtype=np.float64)
        src[2:17, 2:17, 2:17] = cal_rng.normals(15 * 15 * 15, 1.0).reshape(15, 15, 15)
        free_fld = C3.SOLVER_DIRICHLET.solve(src, self.den_syn)
        rms = float(np.sqrt(np.mean(free_fld[2:17, 2:17, 2:17] ** 2)))
        self.ambient_norm = max(rms, 1e-8)
        center_mask = C3.masks3d(np.array([[C3.CENTER, C3.CENTER, C3.CENTER]], dtype=np.float64), sigma=SIGMA_PLANET)
        center_fld = C3.SOLVER_DIRICHLET.solve(center_mask, self.den_syn)[0]
        self.free_self_energy = max(float(np.sum(center_fld * center_fld)), 1e-12)
        self.ambient_field = self._step_shared_ambient_field(reset=True)

    def _step_shared_ambient_field(self, reset: bool = False) -> np.ndarray:
        """Advance the room's immutable `1.00x` shared 3-D ambient wave bath across the `19^3` medium."""
        src = np.zeros((C3.CUBE, C3.CUBE, C3.CUBE), dtype=np.float64)
        src[2:17, 2:17, 2:17] = self.room_rng.normals(15 * 15 * 15, 1.0).reshape(15, 15, 15)
        fresh = self._solve_field(src, 0.1550, self.den_syn) / self.ambient_norm
        if reset:
            return fresh
        # Orthogonal AR(1) rotation (`0.6^2 + 0.8^2 == 1.0`) preserves exact `1.00x` free-space RMS
        return 0.60 * self.ambient_field + 0.80 * fresh

    def _ambient_cholesky_and_medium_scale(self, w_hat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Factor the `6 x 6` 3-D Helmholtz Green's spatial overlap matrix `C_ij(r)` into Cholesky `L`.

        Drawing `L @ Z(t)` with full-rank `(6, 64)` Gaussian `Z(t)` every tick preserves the exact
        64-dimensional `55-78%` natural oscillatory fill band at every body (`diag == 1`) while making
        nearby bodies in the `19^3` room share correlated unit-by-unit fluctuations (`Corr == 0.85 * C_ij`).
        """
        f_syn = self._solve_field(w_hat, 0.1550, self.den_syn)
        gram = np.einsum("izyx,jzyx->ij", f_syn, f_syn)
        diag_e = np.maximum(np.diag(gram), 1e-12)
        corr = gram / np.sqrt(diag_e[:, None] * diag_e[None, :])
        spatial_cov = 0.85 * corr + 0.15 * np.eye(B.RESERVOIRS, dtype=np.float64)
        chol = np.linalg.cholesky(spatial_cov)
        med_scale = np.clip(np.sqrt(diag_e / self.free_self_energy), 0.45, 1.12)
        return chol, med_scale

    def _sample_ambient_intake(self, w_hat: np.ndarray) -> np.ndarray:
        """Draw one full-rank `(6, 64)` spatially correlated noise sample from the shared `19^3` wave bath."""
        chol, med_scale = self._ambient_cholesky_and_medium_scale(w_hat)
        z_room = self.room_rng.normals(B.RESERVOIRS * B.NODES, 1.0).reshape(B.RESERVOIRS, B.NODES)
        return (B.BASE_NOISE * med_scale[:, None]) * (chol @ z_room)

    def _ambient_subverbal_direction(self) -> np.ndarray:
        """Project the room's instantaneous shared `19^3` ambient wave field across the 16 crystal ports."""
        ports = np.einsum("zyx,vzyx->v", self.ambient_field, self.bv3.real)
        return self.decode_16(ports)

    def _solve_field(self, src: np.ndarray, reach: float, denom: np.ndarray) -> np.ndarray:
        if not self.placed_cells:
            return C3.SOLVER_DIRICHLET.solve(src, denom)
        return WP.propagate_inhomogeneous(src, reach, self.medium)

    def _compute_synaptic_matrix(self, pts: np.ndarray) -> np.ndarray:
        w_m = C3.masks3d(pts, sigma=SIGMA_PLANET)
        f_m = self._solve_field(w_m, 0.1550, self.den_syn)
        k_mat = np.einsum("izyx,jzyx->ij", w_m, f_m)
        np.fill_diagonal(k_mat, 0.0)
        return np.maximum(k_mat, 0.0)

    def _normalized_synaptic_rows(self) -> np.ndarray:
        """Row-normalized 3-D wave coupling weights scaled to mean 1 across the 5 peers (`sum = 5`)."""
        row_sums = np.maximum(self.syn_w.sum(axis=1, keepdims=True), 1e-12)
        return (self.syn_w / row_sums) * float(B.RESERVOIRS - 1)

    def _geometry_snapshot(self, drift_step: float, kuramoto_r: float | None) -> dict:
        dists = []
        min_d = 999.0
        min_pair = "R0-R1"
        for i in range(B.RESERVOIRS):
            for j in range(i + 1, B.RESERVOIRS):
                d = float(np.linalg.norm(self.pos[i] - self.pos[j]))
                dists.append(d)
                if d < min_d:
                    min_d = d
                    min_pair = f"R{i}-R{j}"
        lw_now = np.log(self.syn_w[self.triu] + 1e-6)
        shift_turn = float(np.linalg.norm(lw_now - self.log_w_prev))
        shift_total = float(np.linalg.norm(lw_now - self.log_w_initial))
        # Normalized pairwise bond strengths in [0, 1] for 3-D room UI rendering
        max_syn = float(np.max(self.syn_w)) if np.any(self.syn_w) else 1.0
        bonds = []
        for i in range(B.RESERVOIRS):
            for j in range(i + 1, B.RESERVOIRS):
                s_val = float(self.syn_w[i, j]) / max(max_syn, 1e-12)
                if s_val >= 0.25:
                    bonds.append({"a": i, "b": j, "strength": round(s_val, 3)})
        return {
            "engine": "cube3d",
            "crystal_voxels": CRYSTAL_VOXELS,
            "spin_order": SPIN_ORDER,
            "crystal_episodes": len(self.stored_gratings),
            "planet_drift_step": round(drift_step, 4),
            "planet_weight_shift": round(shift_turn, 4),
            "planet_weight_shift_total": round(shift_total, 4),
            "planet_min_dist": round(min_d, 3),
            "planet_mean_dist": round(float(np.mean(dists)), 3),
            "planet_closest_pair": min_pair,
            "planet_positions": np.round(self.pos, 3).tolist(),
            "planet_velocities": np.round(self.vel, 3).tolist(),
            "placed_cells": list(self.placed_cells),
            "bonds": bonds,
            "ambient_room_noise": 1.0,
            "ambient_field_rms": round(float(np.sqrt(np.mean(self.ambient_field[2:17, 2:17, 2:17] ** 2))), 3),
            "ambient_gain_level": int(self.ambient_gain_level),
            "ambient_gain": WP.gain_for_level(self.ambient_gain_level),
            "last_action": self.last_action_receipt,
            "kuramoto_r": None if kuramoto_r is None else round(float(kuramoto_r), 4),
        }

    def encode_16(self, direction: np.ndarray, update_adaptation: bool = False) -> np.ndarray:
        """Project a corpus-centred `width`-dim residual direction onto the 16 sensory-whitened
        crystal ports using stationary grounding statistics (`pcs16`, `sd16`) so Spin-+6 gratings
        remain phase-coherent from Turn 1 through Turn 200+."""
        _ = update_adaptation
        z_whitened = (np.asarray(direction, dtype=np.float64) @ self.pcs16.T) / self.sd16
        return B.unit(z_whitened)

    def decode_16(self, v16: np.ndarray) -> np.ndarray:
        """Lift a 16-port diffracted value vector back into `width`-dim residual space."""
        v_unit = B.unit(v16)
        if not np.any(v_unit):
            return np.zeros(self.width, dtype=np.float64)
        coords = v_unit * self.sd16
        return B.unit(coords @ self.pcs16)

    def spin6_wave(self, k16: np.ndarray) -> np.ndarray:
        """Unit-amplitude Spin-+6 circularly polarized Kerr wave `U_{+6}(z,y,x) = (Z / |Z|)^6`."""
        zk = np.einsum("d,dzyx->zyx", k16, self.bk)
        if self.placed_cells:
            zk = zk * self.phase_screen
        uk1 = zk / np.maximum(np.abs(zk), 1e-12)
        return uk1 ** SPIN_ORDER

    def fills_pct(self) -> np.ndarray:
        return 100.0 * self.fill

    def apertures(self) -> np.ndarray:
        span = max(self.config.fill_ceil_pct - self.config.fill_floor_pct, 1e-6)
        return np.clip((self.fills_pct() - self.config.fill_floor_pct) / span, 0.0, 1.0)

    def weights_now(self) -> np.ndarray:
        return np.power(self.apertures(), self.config.aperture_exponent)

    def absorb(
        self,
        entry_turn: int,
        direction: np.ndarray,
        prev_direction: np.ndarray | None = None,
        etch_multiplier: float = 1.0,
    ) -> list[float]:
        """Burn `entry_turn` (`<= turn - 2`) into the `19^3` Spin-+6 Bragg crystal and offer it to
        the 6 drifting 3-D planets' multi-horizon vessels."""
        d = B.unit(direction)
        if not np.any(d) or etch_multiplier <= 0.0:
            return [0.0] * B.RESERVOIRS

        # 1. Burn episodic grating into the fixed `6,859`-voxel Spin-+6 Volume Bragg Crystal `H`
        key_vec = B.unit(0.65 * d + 0.35 * B.unit(prev_direction)) if prev_direction is not None else d
        v16 = self.encode_16(d, update_adaptation=True)
        k16 = self.encode_16(key_vec, update_adaptation=False)
        uk6 = self.spin6_wave(k16)
        zv3 = np.einsum("d,dzyx->zyx", v16, self.bv3)
        self.crystal_h = CRYSTAL_DECAY * self.crystal_h + float(etch_multiplier) * zv3 * np.conj(uk6)
        self.stored_gratings.append((int(entry_turn), uk6, v16))

        # 2. Absorb into the 6 drifting 3-D planets' slow vessels + 3-D synaptic wave sharing
        openings = self.apertures()
        rates: list[float] = []
        for k in range(B.RESERVOIRS):
            floor = 0.0 if self.active[k] else 0.04
            alpha = min(self.config.horizons[k] * max(float(openings[k]), floor), 1.0)
            rates.append(alpha)
            if alpha <= 0.0:
                continue
            if not self.active[k]:
                self.vessels[k] = d.copy()
                self.active[k] = True
                self.provenance[k] = {int(entry_turn): 1.0}
            else:
                self.vessels[k] = (1.0 - alpha) * self.vessels[k] + alpha * d
                held = {t: (1.0 - alpha) * s for t, s in self.provenance[k].items() if (1.0 - alpha) * s > 1e-3}
                held[int(entry_turn)] = held.get(int(entry_turn), 0.0) + alpha
                self.provenance[k] = dict(sorted(held.items()))

        # Physical 3-D bond sharing: docked planets in 3-D space gently exchange vessel memory
        if self.config.coupling == B.COUPLED and all(self.active):
            w_peer = self.syn_w / np.maximum(self.syn_w.sum(axis=1, keepdims=True), 1e-12)
            mix = 0.07
            shared_vessels = (1.0 - mix) * self.vessels + mix * (w_peer @ self.vessels)
            new_prov: list[dict[int, float]] = []
            for k in range(B.RESERVOIRS):
                merged: dict[int, float] = {t: (1.0 - mix) * s for t, s in self.provenance[k].items()}
                for j in range(B.RESERVOIRS):
                    if j == k:
                        continue
                    wj = mix * float(w_peer[k, j])
                    for t, s in self.provenance[j].items():
                        merged[t] = merged.get(t, 0.0) + wj * s
                tot = sum(merged.values()) or 1.0
                new_prov.append({t: merged[t] / tot for t in sorted(merged) if merged[t] / tot > 1e-3})
            self.vessels = shared_vessels
            self.provenance = new_prov

        return rates

    def compose(
        self,
        query_direction: np.ndarray | None = None,
        prev_query_direction: np.ndarray | None = None,
    ) -> dict:
        """Query the `19^3` Spin-+6 Bragg crystal and blend its `O(1)` diffracted episodic recall
        with the 6 drifting 3-D planets' structural vessel echo."""
        active = [k for k in range(B.RESERVOIRS) if self.active[k]]
        w = self.weights_now()
        out = {
            "activeVessels": len(active),
            "fillsPct": self.fills_pct().tolist(),
            "weights": w.tolist(),
            "amplitude": 0.0,
            "strength": 0.0,
            "direction": [],
            "sources": {},
            "bragg": {
                "active": False,
                "top_turn": None,
                "gap_turns": None,
                "resonance": 0.0,
                "share": 0.0,
                "crystal_fidelity": None,
            },
            "geometry": self.last_telemetry,
        }
        d_amb = self._ambient_subverbal_direction()
        amb_amp = float(AMBIENT_SHIMMER_TABLE.get(int(self.ambient_gain_level), 0.150))

        if not active:
            if np.any(d_amb) and amb_amp > 0.0:
                out.update({
                    "amplitude": amb_amp,
                    "strength": self.config.max_strength * amb_amp,
                    "direction": d_amb.tolist(),
                    "ambient_shimmer": round(amb_amp, 4),
                })
            return out

        # 1. Smooth structural echo from the 6 drifting 3-D planets
        raw_planets = np.zeros(self.width, dtype=np.float64)
        for k in active:
            raw_planets = raw_planets + w[k] * B.unit(self.vessels[k])
        raw_planets = raw_planets / float(B.RESERVOIRS)
        amp = min(1.0, math.sqrt(float(np.sum(raw_planets * raw_planets))))
        if amp <= 1e-8:
            if np.any(d_amb) and amb_amp > 0.0:
                out.update({
                    "amplitude": amb_amp,
                    "strength": self.config.max_strength * amb_amp,
                    "direction": d_amb.tolist(),
                    "ambient_shimmer": round(amb_amp, 4),
                })
            return out
        d_planets = raw_planets / amp

        planet_sources: dict[int, float] = {}
        for k in active:
            for t, share in self.provenance[k].items():
                planet_sources[t] = planet_sources.get(t, 0.0) + float(w[k]) * share / float(B.RESERVOIRS)
        p_tot = sum(planet_sources.values()) or 1.0
        planet_sources = {t: planet_sources[t] / p_tot for t in sorted(planet_sources)}

        # 2. Sharp `O(1)` episodic recall from the `19^3` Spin-+6 Volume Bragg Crystal `self.crystal_h`
        d_bragg = np.zeros(self.width, dtype=np.float64)
        beta = 0.0
        peak_res = 0.0
        top_turn: int | None = None
        crystal_fid: float | None = None
        bragg_sources: dict[int, float] = {}

        q_base = query_direction if (query_direction is not None and np.any(query_direction)) else d_planets
        swept_mode: str | None = None
        if self.stored_gratings and (np.any(q_base) or self.pending_sweep is not None):
            if self.pending_sweep is not None:
                sw = self.pending_sweep
                self.pending_sweep = None
                swept_mode = sw.get("mode", "far")
                q16 = self._build_sweep_query(sw)
            else:
                q_vec = (
                    B.unit(0.65 * B.unit(q_base) + 0.35 * B.unit(prev_query_direction))
                    if (prev_query_direction is not None and np.any(prev_query_direction))
                    else B.unit(q_base)
                )
                q16 = self.encode_16(q_vec, update_adaptation=False)
            uq6 = self.spin6_wave(q16)

            # Physical `O(1)` crystal diffraction readout from `self.crystal_h` (`6,859` voxels!)
            v_hat = np.einsum("zyx,vzyx->v", uq6 * self.crystal_h, np.conj(self.bv3)).real
            d_bragg = self.decode_16(v_hat)

            # Diagnostic phase-match spectrum across stored gratings
            n_g = len(self.stored_gratings)
            res_map: dict[int, float] = {}
            best_v16: np.ndarray | None = None
            for idx, (t_stored, uk6_stored, v16_stored) in enumerate(self.stored_gratings):
                age = (n_g - 1) - idx
                decay_w = CRYSTAL_DECAY ** age
                overlap = float(np.vdot(uk6_stored, uq6).real) / float(CRYSTAL_VOXELS)
                score = max(0.0, overlap) * decay_w
                if score > 1e-4:
                    res_map[t_stored] = score
                if score > peak_res:
                    peak_res = score
                    top_turn = t_stored
                    best_v16 = v16_stored

            if best_v16 is not None and np.any(v_hat):
                crystal_fid = round(float(B.unit(v_hat) @ B.unit(best_v16)), 4)

            if np.any(d_bragg) and res_map:
                b_tot = sum(res_map.values()) or 1.0
                bragg_sources = {t: res_map[t] / b_tot for t in sorted(res_map)}
                # Complementary blend: Bragg crystal takes 22% baseline up to 68% on sharp resonances (or >=58% on explicit SWEEP)
                base_beta = float(np.clip(0.22 + 0.72 * peak_res, 0.22, 0.68))
                beta = max(base_beta, 0.58) if swept_mode is not None else base_beta

        direction = B.unit((1.0 - beta) * d_planets + beta * d_bragg) if beta > 0.0 else d_planets
        if self.prev_chord is not None and self.config.tail > 0.0:
            direction = B.unit(direction + self.config.tail * self.prev_chord)
        self.prev_chord = direction.copy()

        # Superpose 3-D Hippocampus memory field with live shared 19^3 ambient wave bath scaled by reception gain (-3..+3)
        mem_amp = min(1.0, amp * (0.90 + 0.35 * peak_res))
        if np.any(d_amb) and amb_amp > 0.0:
            superposed = mem_amp * direction + amb_amp * d_amb
            sup_norm = float(np.linalg.norm(superposed))
            eff_amp = float(np.clip(sup_norm, 0.015, 1.0))
            direction = superposed / max(sup_norm, 1e-12)
        else:
            eff_amp = mem_amp

        # Merge provenance transparently across both organs
        merged_sources: dict[int, float] = {}
        for t, s in planet_sources.items():
            merged_sources[t] = merged_sources.get(t, 0.0) + (1.0 - beta) * s
        for t, s in bragg_sources.items():
            merged_sources[t] = merged_sources.get(t, 0.0) + beta * s
        m_tot = sum(merged_sources.values()) or 1.0
        sources_out = {t: merged_sources[t] / m_tot for t in sorted(merged_sources) if merged_sources[t] / m_tot > 1e-3}
        current_turn_est = (self.stored_gratings[-1][0] + 2) if self.stored_gratings else None
        out.update({
            "amplitude": eff_amp,
            "strength": self.config.max_strength * eff_amp,
            "direction": direction.tolist(),
            "sources": sources_out,
            "bragg": {
                "active": beta > 0.0,
                "swept": swept_mode,
                "top_turn": top_turn,
                "gap_turns": (current_turn_est - top_turn) if (current_turn_est is not None and top_turn is not None) else None,
                "resonance": round(peak_res, 4),
                "share": round(beta, 4),
                "crystal_fidelity": crystal_fid,
            },
        })
        return out

    def _port_signals_and_ripples(self, trace: np.ndarray | None, n_steps: int) -> tuple[np.ndarray, np.ndarray]:
        """Stretch the 18-D token trace (`16` PCs + hesitation + surprise) across `n_steps`, giving
        each of the 6 planets a 3-channel sensory stream + 64-unit neural ripple."""
        ripples = np.zeros((n_steps, B.RESERVOIRS, B.NODES), dtype=np.float64)
        port_drive = np.zeros((n_steps, B.RESERVOIRS), dtype=np.float64)
        if trace is None:
            return ripples, port_drive
        arr = np.asarray(trace, dtype=np.float64).reshape(-1, B.SENSORY_DIM)
        if len(arr) == 0:
            return ripples, port_drive
        centred = arr - arr.mean(axis=0, keepdims=True)
        sd = np.maximum(centred.std(axis=0, keepdims=True), 1e-6)
        normed = centred / sd
        idx = np.linspace(0, len(centred) - 1, n_steps)
        lo = np.floor(idx).astype(int)
        hi = np.minimum(lo + 1, len(centred) - 1)
        frac = (idx - lo)[:, None]
        interp_raw = (1.0 - frac) * centred[lo] + frac * centred[hi]
        interp_std = (1.0 - frac) * normed[lo] + frac * normed[hi]

        ch = B.SENSORY_DIM // B.RESERVOIRS  # 3 channels per planet
        for k in range(B.RESERVOIRS):
            sl_raw = interp_raw[:, k * ch:(k + 1) * ch]
            sl_std = interp_std[:, k * ch:(k + 1) * ch]
            if self.config.ripple_scale > 0.0:
                ripples[:, k, :] = self.config.ripple_scale * np.tanh(sl_raw @ self.port_proj[k].T)
            # Scalar port envelope for 3-D wave-field emission (LH3 Weber-Fechner port rule)
            port_drive[:, k] = np.tanh(0.75 * sl_std.mean(axis=1))
        return ripples, port_drive

    def advance(self, trace: np.ndarray | None = None) -> np.ndarray:
        """Step the 6 planets for `steps_per_turn` ticks inside the `19^3` wave cube, drifting
        their 3-D coordinates under the local `1 / r^2` phase-locked field gradient."""
        cfg = self.config
        n_steps = int(cfg.steps_per_turn)
        n = B.NODES
        tf = (np.asarray(B.TEMPO, dtype=np.float64) * cfg.tempo_scale)[:, None]
        ripples, port_drive = self._port_signals_and_ripples(trace, n_steps)
        fills = np.zeros((B.RESERVOIRS, n_steps), dtype=np.float64)
        coupled = cfg.coupling == B.COUPLED

        pos_start_turn = self.pos.copy()
        self.log_w_prev = np.log(self.syn_w[self.triu] + 1e-6)
        w_hat = C3.masks3d(self.pos, sigma=SIGMA_PLANET)
        f_each = self._solve_field(w_hat, 0.1645, self.den_long)
        w_row = self._normalized_synaptic_rows()
        peak_excursion = np.zeros(B.RESERVOIRS, dtype=np.float64)

        # Gentle internal membrane gain `[0.75x .. 1.00x .. 1.34x]` keeps all 6 bodies inside their
        # chaotic oscillatory band across `-3..+3`, while Layer-24 sub-verbal shimmer spans `0.21x..4.76x`.
        membrane_mult = float(2.0 ** (0.14 * int(self.ambient_gain_level)))
        chol_amb, med_scale = self._ambient_cholesky_and_medium_scale(w_hat)

        for step in range(n_steps):
            if step % 5 == 0:
                self.ambient_field = self._step_shared_ambient_field(reset=False)

            ext = ripples[step].copy()
            axonal = np.zeros((B.RESERVOIRS, n), dtype=np.float64)
            if coupled:
                ext = ext + (0.35 * cfg.beam_strength) * np.einsum("kj,kjrc,jc->kr", w_row, self.fast, self.x)
                axonal = np.einsum("kj,kjrc,jc->kr", w_row, self.axon, np.maximum(self.x, 0.0))
                self.axon_base = self.axon_base + (B.DT / 180.0) * (axonal - self.axon_base)

            eff = B.GAIN_LOW + (B.GAIN_HIGH - B.GAIN_LOW) * (1.0 - self.v)
            drive = np.einsum("kij,kj->ki", self.weights, eff * self.x)
            z_room = self.room_rng.normals(B.RESERVOIRS * n, 1.0).reshape(B.RESERVOIRS, n)
            noise = (membrane_mult * B.BASE_NOISE * med_scale[:, None]) * (chol_amb @ z_room)
            self.x = np.clip((1.0 - B.LEAK) * self.x + B.LEAK * np.tanh(drive + ext) + noise, -1.0, 1.0)

            la = np.abs(self.x)
            beam_in = cfg.beam_strength * axonal if coupled else 0.0
            ai = 0.20 * la + 0.80 * np.mean(la, axis=1, keepdims=True) + beam_in
            self.u1 = self.u1 + (tf * B.DT / 14.0) * (ai - self.u1)
            self.u2 = self.u2 + (tf * B.DT / 14.0) * (self.u1 - self.u2)
            self.theta = self.theta + (B.DT / 180.0) * (ai - self.theta)
            self.v = self.v + (tf * B.DT / 16.0) * (1.0 / (1.0 + np.exp(-90.0 * (self.u2 - self.theta))) - self.v)

            for k in range(B.RESERVOIRS):
                self.cov[k], self.fill[k] = B.observe_fill(self.cov[k], self.x[k], float(self.fill[k]))
            fills[:, step] = 100.0 * self.fill

            # Zero-backprop 3-D spatial planet drift (`1 / r^2` phase-locked wave gradient + steric + bowl)
            if coupled:
                du_b = (self.u2 - self.theta).mean(axis=1)
                v_b = self.v.mean(axis=1)
                self.du_m += 0.008 * (du_b - self.du_m)
                self.vm_m += 0.008 * (v_b - self.vm_m)
                dc, vc = du_b - self.du_m, v_b - self.vm_m
                self.du_v += 0.008 * (dc * dc - self.du_v)
                self.vm_v += 0.008 * (vc * vc - self.vm_v)
                zx = dc / np.sqrt(np.maximum(self.du_v, 1e-8))
                zy = vc / np.sqrt(np.maximum(self.vm_v, 1e-8))
                zn = np.maximum(np.hypot(zx, zy), 1e-8)
                zx, zy = zx / zn, zy / zn

                s_port = port_drive[step]
                # Blend intrinsic oscillatory phase with live LLM sensory port envelope
                ez_x = (0.35 + 0.65 * s_port) * zx
                ez_y = (0.35 + 0.65 * s_port) * zy

                if step % 4 == 3:
                    fld_re = np.einsum("i,izyx->zyx", ez_x, f_each)
                    fld_im = np.einsum("i,izyx->zyx", ez_y, f_each)
                    oth_re = fld_re[None] - ez_x[:, None, None, None] * f_each
                    oth_im = fld_im[None] - ez_y[:, None, None, None] * f_each
                    coh = ez_x[:, None, None, None] * oth_re + ez_y[:, None, None, None] * oth_im

                    s_oth = w_hat.sum(axis=0, keepdims=True) - w_hat
                    steric = self._solve_field(s_oth, 0.1420, self.den_ster)
                    cbar = (w_hat[:, None] * C3.G3[None]).sum(axis=(2, 3, 4))
                    diff_g = C3.G3[None] - cbar[:, :, None, None, None]

                    f_phase = self.inv_s2 * (w_hat[:, None] * diff_g * coh[:, None]).sum(axis=(2, 3, 4)) / 0.030
                    f_ster = self.inv_s2 * (w_hat[:, None] * diff_g * steric[:, None]).sum(axis=(2, 3, 4)) / 0.016
                    f_bowl = 0.045 * (C3.CENTER - self.pos)
                    f_net = 1.8 * f_phase - f_ster + f_bowl

                    has_vel = np.linalg.norm(self.vel, axis=1) > 1e-3
                    next_pos = self.pos + 0.040 * f_net
                    if np.any(has_vel):
                        self.vel[has_vel] = 0.935 * self.vel[has_vel] + 0.015 * f_net[has_vel]
                        next_pos[has_vel] = next_pos[has_vel] + 0.095 * self.vel[has_vel]
                        lo_b, hi_b = C3.MARGIN, C3.CUBE - 1.0 - C3.MARGIN
                        hit_lo = next_pos < lo_b
                        hit_hi = next_pos > hi_b
                        self.vel = np.where(hit_lo | hit_hi, -0.72 * self.vel, self.vel)
                        self.vel[np.linalg.norm(self.vel, axis=1) <= 1e-3] = 0.0

                    self.pos = np.clip(next_pos, C3.MARGIN, C3.CUBE - 1.0 - C3.MARGIN)
                    peak_excursion = np.maximum(peak_excursion, np.linalg.norm(self.pos - pos_start_turn, axis=1))
                    w_hat = C3.masks3d(self.pos, sigma=SIGMA_PLANET)
                    f_each = self._solve_field(w_hat, 0.1645, self.den_long)
                    self.syn_w = self._compute_synaptic_matrix(self.pos)
                    w_row = self._normalized_synaptic_rows()
                    chol_amb, med_scale = self._ambient_cholesky_and_medium_scale(w_hat)

        self.total_steps += n_steps
        if self.pending_nudge_probe is not None:
            self._finalize_nudge_receipt(peak_excursion)
        drift_step = float(np.sum(np.linalg.norm(self.pos - pos_start_turn, axis=1)))
        kr = B.phase_order(fills)
        self.last_telemetry = self._geometry_snapshot(drift_step=drift_step, kuramoto_r=kr)
        return fills

    def _build_sweep_query(self, sw: dict) -> np.ndarray:
        mode = sw.get("mode", "far")
        target = sw.get("target")
        if mode == "port" and isinstance(target, int) and 0 <= target < PORT_DIM:
            q = np.zeros(PORT_DIM, dtype=np.float64)
            q[target] = 1.0
            return q
        if mode == "turn" and isinstance(target, int):
            for t_s, _, v16_s in self.stored_gratings:
                if t_s == target:
                    return B.unit(v16_s)
            # Fall back to nearest stored turn number
            nearest = min(self.stored_gratings, key=lambda item: abs(item[0] - target))
            return B.unit(nearest[2])
        # mode == "far": orthogonalize older gratings against the 3 most recent gratings
        recent = [item[2] for item in self.stored_gratings[-3:]]
        older = [item[2] for item in self.stored_gratings[:-3]]
        base = np.mean(np.stack(older, axis=0), axis=0) if older else np.roll(self.stored_gratings[0][2], 3)
        q = base.copy()
        for r_vec in recent:
            ru = B.unit(r_vec)
            q = q - float(q @ ru) * ru
        if float(np.linalg.norm(q)) < 1e-6:
            q = np.roll(self.stored_gratings[0][2], 5)
        return B.unit(q)

    def _finalize_nudge_receipt(self, peak_excursion: np.ndarray) -> None:
        pr = self.pending_nudge_probe
        self.pending_nudge_probe = None
        if not pr:
            return
        k = int(pr["body"])
        p0 = np.asarray(pr["pos_before"], dtype=np.float64)
        p1 = self.pos[k].copy()
        net_disp = float(np.linalg.norm(p1 - p0))
        peak_disp = max(net_disp, float(peak_excursion[k]))
        c0 = max(float(pr["coupling_before"]), 1e-9)
        c1 = float(self.syn_w[k].sum())
        c_pct = round(100.0 * (c1 - c0) / c0, 1)
        regime = "broke local orbit" if net_disp >= 2.2 else "swung and remained bound"
        summary = (
            f"NUDGE body {k} ({pr['impulse']:.2f} {pr['direction_mode']}): "
            f"({p0[0]:.1f},{p0[1]:.1f},{p0[2]:.1f}) -> ({p1[0]:.1f},{p1[1]:.1f},{p1[2]:.1f}), "
            f"net {net_disp:.2f} vx (peak {peak_disp:.2f} vx, {regime}), wave coupling {c_pct:+.1f}%"
        )
        self.last_action_receipt = {
            "turn": pr["turn"],
            "kind": "nudge",
            "raw": pr["raw"],
            "valid": True,
            "body": k,
            "impulse": pr["impulse"],
            "direction_mode": pr["direction_mode"],
            "net_displacement_vx": round(net_disp, 3),
            "peak_displacement_vx": round(peak_disp, 3),
            "regime": regime,
            "coupling_change_pct": c_pct,
            "summary": summary,
        }

    def apply_world_action(self, spec: dict, turn: int) -> dict:
        """Execute a parsed `ACT:` directive inside the `19^3` 3-D wave room before `advance()`."""
        kind = spec.get("kind", "implicit_none")
        if not spec.get("valid", True):
            rec = {
                "turn": turn,
                "kind": "invalid",
                "raw": spec.get("raw"),
                "valid": False,
                "summary": f"unrecognized ACT ({spec.get('reason', 'syntax')}); room evolved without intervention",
            }
            self.last_action_receipt = rec
            return rec

        if kind in ("implicit_none", "none"):
            rec = {
                "turn": turn,
                "kind": kind,
                "raw": spec.get("raw"),
                "valid": True,
                "summary": "NONE (no external perturbation applied)",
            }
            self.last_action_receipt = rec
            return rec

        if kind == "etch":
            rec = {
                "turn": turn,
                "kind": "etch",
                "raw": spec.get("raw"),
                "valid": True,
                "multiplier": 3.0,
                "summary": f"ETCH turn #{turn} marked at 3.0x grating amplitude in volume crystal",
            }
            self.last_action_receipt = rec
            return rec

        if kind == "quiet":
            rec = {
                "turn": turn,
                "kind": "quiet",
                "raw": spec.get("raw"),
                "valid": True,
                "multiplier": 0.0,
                "summary": f"QUIET turn #{turn} omitted from volume crystal and body vessels",
            }
            self.last_action_receipt = rec
            return rec

        if kind == "ping":
            orig = np.asarray(WP.resolve_spatial_target(self.pos, spec, key="origin"), dtype=np.float64)
            src = C3.masks3d(orig[None, :], sigma=1.05)[0]
            fld = self._solve_field(src, 0.1645, self.den_long)
            w_b = C3.masks3d(self.pos, sigma=SIGMA_PLANET)
            echoes = np.einsum("kzyx,zyx->k", w_b, fld)
            # Subtle physical phase perturbation proportional to received wave amplitude
            self.u2 = self.u2 + 0.012 * echoes[:, None]
            ranked = sorted(range(B.RESERVOIRS), key=lambda i: float(echoes[i]), reverse=True)
            echo_str = " ".join(
                f"{i}:{echoes[i]:.3f}@{np.linalg.norm(self.pos[i] - orig):.1f}vx" for i in ranked
            )
            rec = {
                "turn": turn,
                "kind": "ping",
                "raw": spec.get("raw"),
                "valid": True,
                "origin": orig.tolist(),
                "echoes": {str(i): round(float(echoes[i]), 5) for i in range(B.RESERVOIRS)},
                "strongest_body": ranked[0],
                "summary": f"PING ({orig[0]:.0f},{orig[1]:.0f},{orig[2]:.0f}) -> echoes [{echo_str}]",
            }
            self.last_action_receipt = rec
            return rec

        if kind == "sweep":
            mode = spec.get("mode", "far")
            target = spec.get("target")
            self.pending_sweep = {"mode": mode, "target": target}
            # Preview which stored grating resonates with this sweep beam right now
            preview_turn = None
            preview_res = 0.0
            if self.stored_gratings:
                q16 = self._build_sweep_query(self.pending_sweep)
                uq6 = self.spin6_wave(q16)
                n_g = len(self.stored_gratings)
                for idx, (t_s, uk6_s, _) in enumerate(self.stored_gratings):
                    sc = max(0.0, float(np.vdot(uk6_s, uq6).real) / float(CRYSTAL_VOXELS)) * (CRYSTAL_DECAY ** ((n_g - 1) - idx))
                    if sc > preview_res:
                        preview_res = sc
                        preview_turn = t_s
            tgt_desc = f"{mode}" if target is None else f"{mode} {target}"
            hit_desc = f"strongest diffraction turn #{preview_turn} (res {preview_res:.2f})" if preview_turn is not None else "crystal warming up"
            rec = {
                "turn": turn,
                "kind": "sweep",
                "raw": spec.get("raw"),
                "valid": True,
                "mode": mode,
                "target": target,
                "matched_turn": preview_turn,
                "resonance": round(preview_res, 4),
                "summary": f"SWEEP {tgt_desc} -> {hit_desc} queued for next turn",
            }
            self.last_action_receipt = rec
            return rec

        if kind == "nudge":
            k = int(spec["body"])
            dv = WP.compute_nudge_vector(
                self.pos,
                k,
                float(spec["impulse"]),
                spec["direction_mode"],
                spec.get("target_body"),
                spec.get("vector"),
            )
            self.pending_nudge_probe = {
                "turn": turn,
                "raw": spec.get("raw"),
                "body": k,
                "impulse": float(spec["impulse"]),
                "direction_mode": spec["direction_mode"],
                "pos_before": self.pos[k].copy().tolist(),
                "coupling_before": float(self.syn_w[k].sum()),
            }
            self.vel[k] = self.vel[k] + dv
            # Temporary receipt; finalized at the end of advance() once the 155 wave steps run
            rec = {
                "turn": turn,
                "kind": "nudge",
                "raw": spec.get("raw"),
                "valid": True,
                "body": k,
                "impulse": float(spec["impulse"]),
                "direction_mode": spec["direction_mode"],
                "summary": f"NUDGE body {k} ({spec['impulse']:.2f} {spec['direction_mode']}) integrating",
            }
            self.last_action_receipt = rec
            return rec

        if kind == "place":
            coords = WP.resolve_spatial_target(self.pos, spec, key="coords")
            mat = spec["material"]
            c_before = float(self.syn_w.sum())
            # Replace existing cell if within 1.0 voxel, else append up to MAX_PLACED_CELLS
            kept = [
                c for c in self.placed_cells
                if float(np.linalg.norm(np.asarray(c["coords"]) - np.asarray(coords))) > 1.0
            ]
            if len(kept) >= WP.MAX_PLACED_CELLS:
                kept = kept[-(WP.MAX_PLACED_CELLS - 1):]
            kept.append({"coords": coords, "material": mat, "turn": turn})
            self.placed_cells = kept
            self.medium, self.phase_screen = WP.build_medium_and_phase(self.placed_cells)
            self.syn_w = self._compute_synaptic_matrix(self.pos)
            c_after = float(self.syn_w.sum())
            c_pct = round(100.0 * (c_after - c_before) / max(c_before, 1e-9), 1)
            rec = {
                "turn": turn,
                "kind": "place",
                "raw": spec.get("raw"),
                "valid": True,
                "coords": coords,
                "material": mat,
                "total_placed": len(self.placed_cells),
                "coupling_change_pct": c_pct,
                "summary": f"PLACE {mat} at ({coords[0]:.0f},{coords[1]:.0f},{coords[2]:.0f}) -> {len(self.placed_cells)} active cell(s), total room wave coupling {c_pct:+.1f}%",
            }
            self.last_action_receipt = rec
            return rec

        if kind == "clear":
            c_before = float(self.syn_w.sum())
            removed = 0
            if spec.get("mode") == "point" and spec.get("coords") is not None:
                target_c = np.asarray(spec["coords"], dtype=np.float64)
                if self.placed_cells:
                    nearest_idx = min(
                        range(len(self.placed_cells)),
                        key=lambda idx: float(np.linalg.norm(np.asarray(self.placed_cells[idx]["coords"]) - target_c)),
                    )
                    if float(np.linalg.norm(np.asarray(self.placed_cells[nearest_idx]["coords"]) - target_c)) <= 3.0:
                        self.placed_cells.pop(nearest_idx)
                        removed = 1
            else:
                removed = len(self.placed_cells)
                self.placed_cells = []
            self.medium, self.phase_screen = WP.build_medium_and_phase(self.placed_cells)
            self.syn_w = self._compute_synaptic_matrix(self.pos)
            c_after = float(self.syn_w.sum())
            c_pct = round(100.0 * (c_after - c_before) / max(c_before, 1e-9), 1)
            rec = {
                "turn": turn,
                "kind": "clear",
                "raw": spec.get("raw"),
                "valid": True,
                "removed": removed,
                "total_placed": len(self.placed_cells),
                "coupling_change_pct": c_pct,
                "summary": f"CLEAR removed {removed} cell(s) ({len(self.placed_cells)} remaining), room wave coupling {c_pct:+.1f}%",
            }
            self.last_action_receipt = rec
            return rec

        if kind == "gain":
            prev_lvl = int(self.ambient_gain_level)
            prev_mult = WP.gain_for_level(prev_lvl)
            if spec.get("mode") == "step":
                new_lvl = int(np.clip(prev_lvl + int(spec.get("delta", 0)), WP.MIN_GAIN_LEVEL, WP.MAX_GAIN_LEVEL))
            else:
                new_lvl = int(np.clip(int(spec.get("level", 0)), WP.MIN_GAIN_LEVEL, WP.MAX_GAIN_LEVEL))
            self.ambient_gain_level = new_lvl
            new_mult = WP.gain_for_level(new_lvl)
            rec = {
                "turn": turn,
                "kind": "gain",
                "raw": spec.get("raw"),
                "valid": True,
                "previous_level": prev_lvl,
                "level": new_lvl,
                "gain": new_mult,
                "room_ambient_noise": 1.0,
                "summary": (
                    f"GAIN reception {prev_lvl:+d} ({prev_mult:.2f}x) -> {new_lvl:+d} ({new_mult:.2f}x) "
                    f"on shared 1.00x room noise"
                ),
            }
            self.last_action_receipt = rec
            self.last_telemetry = self._geometry_snapshot(
                drift_step=float(self.last_telemetry.get("planet_drift_step", 0.0)),
                kuramoto_r=self.last_telemetry.get("kuramoto_r"),
            )
            return rec

        return {"turn": turn, "kind": kind, "valid": True, "summary": "NONE"}
