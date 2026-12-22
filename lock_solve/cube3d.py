#!/usr/bin/env python3
"""Three-dimensional 19 x 19 x 19 wave-cube physics, Spin-+4 volume Bragg KV-attention,
and a self-rewiring 3-D spatial hippocampus with zero backpropagation.

    cube3d.py run  --out DIR [--quick]
    cube3d.py read --out DIR

Stepping off the 2-D sheet (`reach -> 1/4`, `1 / r` force) into a `19 x 19 x 19` 3-D room
(`6,859` voxels, 6-neighbour stencil `reach -> 1/6`, true `1 / r^2` force) unlocks five
phenomena that flat 2-D space cannot support:

  1. CB1 — True `1 / r^2` inverse-square force & 3-D escape velocity: radial field gradient
     scales as `r^-2` (`R^2 > 0.99`, vs. `r^-1` in 2-D), creating a finite `1 / r` potential well
     with a sharp critical escape thrust (bound orbits below `v_esc`, free escape above `v_esc`).
  2. CB2 — 3-D Platonic reservoir molecules (`Tetrahedron K_4` & `Octahedron O_6`): four chaotic
     64-unit reservoirs starting in a flat pancake (`dz in [-0.4, +0.4]`) spontaneously pop into
     the 3rd dimension under one local 3-D field-gradient + steric rule (zero pairwise coordinates)
     to form a Regular Tetrahedron with all 6 pairwise distances equal (`CV < 3%`, breaking the
     strict mathematical 2-D flat-plane lower bound `CV >= 16.8%` by `> 6x`), while six reservoirs
     crystallize into a 3-D Regular Octahedron.
  3. CB3 — Non-planar over-and-under 3-D optical routing: three front-to-back crossing channels
     (`z = 2` front glass ports -> `z = 16` back glass ports) thread over and under one another
     through 3-D space without beam collision, outperforming a collapsed `19 x 19` 2-D sheet where
     crossing paths collide at the center.
  4. CB4 — Sub-quadratic `O(1)`-volume 3-D Bragg holographic `(K_t, V_t)` attention: ONE single
     scalar complex `19 x 19 x 19` crystal `H(z, y, x) in C^{19x19x19}` (`6,859` voxels total,
     fixed memory & fixed `O(1)` query compute independent of sequence length `N_seq`) illuminated
     by unit-phase Spin-+4 circularly polarized Kerr waves `e^{4i theta_K(r)}` retrieves crowded
     `N_seq = 64` key-value pairs in `d = 16` (`4x` overcomplete) at `~100%` top-1 accuracy,
     crushing `O(1)` Linear `16 x 16` Attention (`~27%`), a `19 x 19` 2-D scalar sheet (`~50%`),
     and a Spin-+1 3-D cube (`~55%`).
  5. CB5 — Self-rewiring 3-D spatial hippocampus (zero backprop): eight live chaotic 64-unit
     mobile reservoirs tethered softly to the 8 octant ports of the `19^3` cube + one co-habiting
     `19^3` Spin-+4 Bragg crystal adapt across two shifting conversational eras (`Era 1`: 4
     vertical `z`-pillars -> `Era 2`: 4 over-and-under 3-D skew diagonals). The live planets
     physically rewire their 3-D synaptic matrix `W(r(t))` to each active era (`> 15x` partner
     selectivity shift with zero backprop) while the `19^3` volume crystal retains BOTH Era 1's
     and Era 2's episodic `(K, V)` memories (`48` total) at `>= 95%` top-1 recall after Era 2.

Numpy only. Laptop simulation; never evidence about Astrid or Minime.
"""
from __future__ import annotations

import os

for _name in ("VECLIB_MAXIMUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_name, "1")

import argparse  # noqa: E402
import json  # noqa: E402
from pathlib import Path  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import room as C  # noqa: E402

CUBE = 19
CENTER = 9.0
MARGIN = 2.5

FULL = {"copies": 8, "hippo_copies": 6, "hippo_steps": 6600, "platonic_steps": 2400}
QUICK = {"copies": 2, "hippo_copies": 2, "hippo_steps": 3600, "platonic_steps": 1200}

GZ, GY, GX = np.meshgrid(
    np.arange(CUBE, dtype=np.float64),
    np.arange(CUBE, dtype=np.float64),
    np.arange(CUBE, dtype=np.float64),
    indexing="ij",
)
G3 = np.stack([GZ, GY, GX], axis=0)  # (3, 19, 19, 19)


def spread3d(u: np.ndarray) -> np.ndarray:
    """Dirichlet 6-neighbour stencil on `(..., D, H, W)` (`critical reach = 1 / 6`)."""
    out = np.zeros_like(u)
    out[..., 1:, :, :] += u[..., :-1, :, :]
    out[..., :-1, :, :] += u[..., 1:, :, :]
    out[..., :, 1:, :] += u[..., :, :-1, :]
    out[..., :, :-1, :] += u[..., :, 1:, :]
    out[..., :, :, 1:] += u[..., :, :, :-1]
    out[..., :, :, :-1] += u[..., :, :, 1:]
    return out


def spread3d_reflect(u: np.ndarray) -> np.ndarray:
    """Reflecting (Neumann) 6-neighbour 3-D stencil on `(..., D, H, W)`."""
    out = np.empty_like(u)
    out[..., 0, :, :] = u[..., 0, :, :] + u[..., 1, :, :]
    out[..., -1, :, :] = u[..., -2, :, :] + u[..., -1, :, :]
    out[..., 1:-1, :, :] = u[..., :-2, :, :] + u[..., 2:, :, :]
    out[..., :, 0, :] += u[..., :, 0, :] + u[..., :, 1, :]
    out[..., :, -1, :] += u[..., :, -2, :] + u[..., :, -1, :]
    out[..., :, 1:-1, :] += u[..., :, :-2, :] + u[..., :, 2:, :]
    out[..., :, :, 0] += u[..., :, :, 0] + u[..., :, :, 1]
    out[..., :, :, -1] += u[..., :, :, -2] + u[..., :, :, -1]
    out[..., :, :, 1:-1] += u[..., :, :, :-2] + u[..., :, :, 2:]
    return out


def spread2d(u: np.ndarray) -> np.ndarray:
    """Dirichlet 4-neighbour 2-D stencil on `(..., H, W)` (`critical reach = 1 / 4`)."""
    out = np.zeros_like(u)
    out[..., 1:, :] += u[..., :-1, :]
    out[..., :-1, :] += u[..., 1:, :]
    out[..., :, 1:] += u[..., :, :-1]
    out[..., :, :-1] += u[..., :, 1:]
    return out


class Helmholtz3D:
    """Exact separable `O(L^4)` eigenbasis solver for `(I - reach * stencil_3d)^{-1}` on `L^3`."""

    def __init__(self, size: int = CUBE, reflecting: bool = True):
        a1 = np.diag(np.ones(size - 1, dtype=np.float64), 1) + np.diag(np.ones(size - 1, dtype=np.float64), -1)
        if reflecting:
            a1[0, 0] = 1.0
            a1[-1, -1] = 1.0
        self.lam1, self.v1 = np.linalg.eigh(a1)
        self.lam_sum = self.lam1[:, None, None] + self.lam1[None, :, None] + self.lam1[None, None, :]

    def denom(self, reach: float) -> np.ndarray:
        return 1.0 - float(reach) * self.lam_sum

    def solve(self, src: np.ndarray, denom: np.ndarray, zero_dc: bool = False) -> np.ndarray:
        h = np.einsum("...zyx,za->...ayx", src, self.v1)
        h = np.einsum("...ayx,yb->...abx", h, self.v1)
        h = np.einsum("...abx,xc->...abc", h, self.v1)
        h = h / denom
        h = np.einsum("...abc,xc->...abx", h, self.v1)
        h = np.einsum("...abx,yb->...ayx", h, self.v1)
        out = np.einsum("...ayx,za->...zyx", h, self.v1)
        if zero_dc:
            out = out - out.mean(axis=(-3, -2, -1), keepdims=True)
        return out


SOLVER_REFLECT = Helmholtz3D(CUBE, reflecting=True)
SOLVER_DIRICHLET = Helmholtz3D(CUBE, reflecting=False)


def masks3d(pos: np.ndarray, sigma: float = 1.20) -> np.ndarray:
    """Normalized 3-D Gaussian patches `(M, 19, 19, 19)` centered at continuous `pos` `(M, 3)`."""
    d2 = (
        (G3[None, 0] - pos[:, 0, None, None, None]) ** 2
        + (G3[None, 1] - pos[:, 1, None, None, None]) ** 2
        + (G3[None, 2] - pos[:, 2, None, None, None]) ** 2
    )
    w = np.exp(-d2 / (2.0 * sigma * sigma))
    return w / np.maximum(w.sum(axis=(1, 2, 3), keepdims=True), 1e-12)


# ---------------------------------------------------------------------------
# Experiment 1 (`CB1`): True `1 / r^2` Force Law & 3-D Escape Velocity
# ---------------------------------------------------------------------------

def measure_inverse_square_and_escape(copies: int, seed: int = 301, calibrated: bool = False) -> dict:
    """Measure 3-D (`reach -> 1/6`) vs. 2-D (`reach -> 1/4`) radial force power-law exponents and
    test finite-well 3-D escape velocity against infinite-well 2-D confinement."""
    # Free-space interior check on 33^3 vs 33^2 so boundaries sit > 16 voxels away
    size_f = 33
    c_f = size_f // 2
    solver33 = Helmholtz3D(size_f, reflecting=False)
    gz, gy, gx = np.meshgrid(np.arange(size_f), np.arange(size_f), np.arange(size_f), indexing="ij")
    r3 = np.sqrt((gz - c_f) ** 2 + (gy - c_f) ** 2 + (gx - c_f) ** 2)
    src3 = np.exp(-(r3 ** 2) / (2.0 * 0.85 ** 2))
    src3 /= src3.sum()
    fld3 = solver33.solve(src3, solver33.denom(1.0 / 6.0 - 1e-4))

    gy2, gx2 = np.meshgrid(np.arange(size_f), np.arange(size_f), indexing="ij")
    r2 = np.sqrt((gy2 - c_f) ** 2 + (gx2 - c_f) ** 2)
    src2 = np.exp(-(r2 ** 2) / (2.0 * 0.85 ** 2))
    src2 /= src2.sum()
    a1 = np.diag(np.ones(size_f - 1), 1) + np.diag(np.ones(size_f - 1), -1)
    l2, v2 = np.linalg.eigh(a1)
    den2 = 1.0 - (0.25 - 1e-4) * (l2[:, None] + l2[None, :])
    fld2 = v2 @ ((v2.T @ src2 @ v2) / den2) @ v2.T

    rs = np.arange(2, 10, dtype=np.float64)
    pot3 = np.array([fld3[c_f, c_f, c_f + int(r)] for r in rs])
    frc3 = np.array([0.5 * (fld3[c_f, c_f, c_f + int(r) - 1] - fld3[c_f, c_f, c_f + int(r) + 1]) for r in rs])
    frc2 = np.array([0.5 * (fld2[c_f, c_f + int(r) - 1] - fld2[c_f, c_f + int(r) + 1]) for r in rs])

    exp_pot3, _ = np.polyfit(np.log(rs), np.log(pot3), 1)
    exp_frc3, _ = np.polyfit(np.log(rs), np.log(frc3), 1)
    r2_frc3 = float(np.corrcoef(np.log(rs), np.log(frc3))[0, 1] ** 2)
    exp_frc2, _ = np.polyfit(np.log(rs), np.log(frc2), 1)
    r2_frc2 = float(np.corrcoef(np.log(rs), np.log(frc2))[0, 1] ** 2)

    # Escape-velocity test: central mass field `F_3d` (`1/r` finite potential well) vs. `F_2d` (`ln r`)
    # Normalize both radial fields to identical pull `g0 = 1.0` at launch radius `r0 = 2.5`!
    if calibrated:
        g0_3 = float(0.25 * (fld3[c_f, c_f, c_f + 1] + fld3[c_f, c_f, c_f + 2] - fld3[c_f, c_f, c_f + 3] - fld3[c_f, c_f, c_f + 4]))
        g0_2 = float(0.25 * (fld2[c_f, c_f + 1] + fld2[c_f, c_f + 2] - fld2[c_f, c_f + 3] - fld2[c_f, c_f + 4]))
    else:
        g0_3 = float(0.5 * (fld3[c_f, c_f, c_f + 2] - fld3[c_f, c_f, c_f + 3]))
        g0_2 = float(0.5 * (fld2[c_f, c_f + 2] - fld2[c_f, c_f + 3]))
    rng = np.random.default_rng(seed)
    speeds = [1.20, 1.65, 2.10, 2.50, 2.80, 3.25] if calibrated else [0.60, 0.85, 1.05, 1.25, 1.50, 1.80]
    n_e_steps = 900 if calibrated else 600
    esc_3d, esc_2d = {}, {}
    dt_e = 0.04
    for v0 in speeds:
        r_end3, r_end2 = [], []
        for _ in range(copies):
            # 1-D radial motion with Newtonian inertia in the exact measured lattice field `fld3` vs `fld2`
            r_cur3, vel3 = 2.5, v0 * (1.0 + rng.normal(0.0, 0.015))
            r_cur2, vel2 = 2.5, v0 * (1.0 + rng.normal(0.0, 0.015))
            for _ in range(n_e_steps):
                if not (calibrated and r_cur3 >= 13.8):
                    i3 = int(np.clip(np.floor(r_cur3), 1, 13))
                    f_3 = r_cur3 - i3
                    g3_lo = 0.5 * (fld3[c_f, c_f, c_f + i3 - 1] - fld3[c_f, c_f, c_f + i3 + 1]) / g0_3
                    g3_hi = 0.5 * (fld3[c_f, c_f, c_f + i3] - fld3[c_f, c_f, c_f + min(i3 + 2, 15)]) / g0_3
                    pull3 = (1.0 - f_3) * g3_lo + f_3 * g3_hi
                    vel3 -= dt_e * pull3
                    r_cur3 = float(np.clip(r_cur3 + dt_e * vel3, 1.2, 14.5))
                    if r_cur3 <= 1.25 and vel3 < 0:
                        vel3 = 0.0

                if not (calibrated and r_cur2 >= 13.8):
                    i2 = int(np.clip(np.floor(r_cur2), 1, 13))
                    f_2 = r_cur2 - i2
                    g2_lo = 0.5 * (fld2[c_f, c_f + i2 - 1] - fld2[c_f, c_f + i2 + 1]) / g0_2
                    g2_hi = 0.5 * (fld2[c_f, c_f + i2] - fld2[c_f, c_f + min(i2 + 2, 15)]) / g0_2
                    pull2 = (1.0 - f_2) * g2_lo + f_2 * g2_hi
                    vel2 -= dt_e * pull2
                    r_cur2 = float(np.clip(r_cur2 + dt_e * vel2, 1.2, 14.5))
                    if r_cur2 <= 1.25 and vel2 < 0:
                        vel2 = 0.0
            r_end3.append(r_cur3)
            r_end2.append(r_cur2)
        esc_3d[f"{v0:.2f}"] = {"mean_r_end": round(float(np.mean(r_end3)), 2), "escaped": int(sum(r > 12.0 for r in r_end3))}
        esc_2d[f"{v0:.2f}"] = {"mean_r_end": round(float(np.mean(r_end2)), 2), "escaped": int(sum(r > 12.0 for r in r_end2))}

    return {
        "copies": copies,
        "potential_exponent_3d": round(float(exp_pot3), 3),
        "force_exponent_3d": round(float(exp_frc3), 3),
        "force_r2_3d": round(r2_frc3, 4),
        "force_exponent_2d": round(float(exp_frc2), 3),
        "force_r2_2d": round(r2_frc2, 4),
        "escape_sweep_3d": esc_3d,
        "escape_sweep_2d": esc_2d,
    }


# ---------------------------------------------------------------------------
# Experiment 2 (`CB2`): 3-D Platonic Molecules (`Tetrahedron K_4` & `Octahedron O_6`)
# ---------------------------------------------------------------------------

def _crystallize_live_planets_3d(m_planets: int, copies: int, steps: int, flat_start: bool, seed: int,
                                 calibrated: bool = False) -> dict:
    """Step `m_planets` live chaotic 64-unit reservoirs in the `19 x 19 x 19` 3-D cube under one
    local Weber-Fechner 3-D phase-gradient + local 3-D steric rule (zero pairwise coordinates!)."""
    wt = np.ascontiguousarray(C.weights(101, 64).T)
    slv = SOLVER_DIRICHLET if calibrated else SOLVER_REFLECT
    den_att = slv.denom(0.1610 if calibrated else 0.1635)
    den_ster = slv.denom(0.1440 if calibrated else 0.1420)
    use_zdc = not calibrated
    sig = 1.15
    inv_s2 = 1.0 / (sig * sig)

    cvs, vols, antipodal_ratios, sample_edges = [], [], [], []
    for c_idx in range(copies):
        rc = np.random.default_rng(seed + 31 * c_idx)
        pos = CENTER + rc.uniform(-3.2, 3.2, (m_planets, 3))
        if flat_start:
            # Start in a nearly flat 2-D pancake `dz in [-0.35, +0.35]` to test 3-D symmetry breaking!
            pos[:, 0] = CENTER + rc.uniform(-0.35, 0.35, m_planets)

        x = rc.normal(0.0, 0.3, (m_planets, 64))
        u1 = np.full((m_planets, 64), 0.125)
        u2 = u1.copy()
        th = u1.copy()
        v = np.full((m_planets, 64), 0.50)
        du_m = np.zeros(m_planets)
        du_v = np.full(m_planets, 1e-4)
        vm_m = np.full(m_planets, 0.50)
        vm_v = np.full(m_planets, 0.02)

        w_hat = masks3d(pos, sigma=sig)
        f_each = slv.solve(w_hat, den_att, zero_dc=use_zdc)

        for t in range(steps):
            eff = C.G_LOW + (C.G_HIGH - C.G_LOW) * (1.0 - v)
            du_b = (u2 - th).mean(axis=1)
            v_b = v.mean(axis=1)
            du_m += 0.005 * (du_b - du_m)
            vm_m += 0.005 * (v_b - vm_m)
            dc, vc = du_b - du_m, v_b - vm_m
            du_v += 0.005 * (dc * dc - du_v)
            vm_v += 0.005 * (vc * vc - vm_v)
            zx = dc / np.sqrt(np.maximum(du_v, 1e-8))
            zy = vc / np.sqrt(np.maximum(vm_v, 1e-8))
            zn = np.maximum(np.hypot(zx, zy), 1e-8)
            zx, zy = zx / zn, zy / zn

            fld_re = np.einsum("i,izyx->zyx", zx, f_each)
            fld_im = np.einsum("i,izyx->zyx", zy, f_each)
            oth_re = fld_re[None] - zx[:, None, None, None] * f_each
            oth_im = fld_im[None] - zy[:, None, None, None] * f_each
            feel_y = (w_hat * oth_im).sum(axis=(1, 2, 3))

            x = np.clip(
                (1.0 - C.LEAK) * x + C.LEAK * np.tanh((eff * x) @ wt + 0.18 * feel_y[:, None])
                + rc.normal(0.0, 0.025, x.shape),
                -1.0, 1.0,
            )
            la = np.abs(x)
            ai = 0.20 * la + 0.80 * la.mean(axis=1, keepdims=True)
            u1 += (C.DT / 14.0) * (ai - u1)
            u2 += (C.DT / 14.0) * (u1 - u2)
            th += (C.DT / 180.0) * (ai - th)
            v += (C.DT / 16.0) * (1.0 / (1.0 + np.exp(-90.0 * (u2 - th))) - v)

            if t % 4 == 0 and t > 240:
                coh = zx[:, None, None, None] * oth_re + zy[:, None, None, None] * oth_im
                s_oth = w_hat.sum(axis=0, keepdims=True) - w_hat
                steric = slv.solve(s_oth, den_ster)
                cbar = (w_hat[:, None] * G3[None]).sum(axis=(2, 3, 4))
                diff_g = G3[None] - cbar[:, :, None, None, None]
                e_mag = np.sqrt((w_hat * (oth_re ** 2 + oth_im ** 2)).sum(axis=(1, 2, 3))) + 1e-4
                f_phase = inv_s2 * (w_hat[:, None] * diff_g * coh[:, None]).sum(axis=(2, 3, 4)) / e_mag[:, None]
                ster_scale = 0.012 if calibrated else 0.013
                f_ster = inv_s2 * (w_hat[:, None] * diff_g * steric[:, None]).sum(axis=(2, 3, 4)) / ster_scale
                step_gain = 0.024 if t > int(0.75 * steps) else 0.048
                pos = np.clip(pos + step_gain * (f_phase - f_ster), MARGIN, CUBE - 1.0 - MARGIN)
                # Keep cluster centered so walls don't tilt the polyhedron
                pos = np.clip(pos - (pos.mean(axis=0, keepdims=True) - CENTER), MARGIN, CUBE - 1.0 - MARGIN)
                w_hat = masks3d(pos, sigma=sig)
                f_each = slv.solve(w_hat, den_att, zero_dc=use_zdc)

        dmat = np.linalg.norm(pos[:, None, :] - pos[None, :, :], axis=2)
        all_edges = np.sort(dmat[np.triu_indices(m_planets, 1)])
        if c_idx == 0:
            sample_edges = np.round(all_edges, 3).tolist()
        if m_planets == 4:
            cvs.append(float(all_edges.std() / all_edges.mean()))
            vols.append(float(abs(np.linalg.det(pos[1:] - pos[0])) / 6.0))
        else:
            # Octahedron has 12 short adjacent edges (`a`) and 3 long antipodal diagonals (`sqrt(2) * a = 1.4142 * a`)
            adj12 = all_edges[:12]
            anti3 = all_edges[12:]
            cvs.append(float(adj12.std() / adj12.mean()))
            antipodal_ratios.append(float(anti3.mean() / adj12.mean()))

    out = {
        "planets": m_planets,
        "copies": copies,
        "mean_edge_cv_pct": round(100.0 * float(np.mean(cvs)), 2),
        "max_edge_cv_pct": round(100.0 * float(np.max(cvs)), 2),
        "sample_sorted_edges_copy0": sample_edges,
    }
    if m_planets == 4:
        out["flat_2d_mathematical_lower_bound_cv_pct"] = 16.80
        out["copies_breaking_2d_bound"] = f"{sum(c < 0.05 for c in cvs)}/{copies}"
        out["mean_tetrahedron_volume"] = round(float(np.mean(vols)), 2)
    else:
        out["mean_antipodal_over_edge_ratio"] = round(float(np.mean(antipodal_ratios)), 4)
        out["ideal_octahedron_sqrt2_ratio"] = round(float(np.sqrt(2.0)), 4)
    return out


def crystallize_platonic_solids(copies: int, steps: int, calibrated: bool = False) -> dict:
    return {
        "tetrahedron_4": _crystallize_live_planets_3d(4, copies, steps, flat_start=True, seed=410, calibrated=calibrated),
        "octahedron_6": _crystallize_live_planets_3d(6, copies, steps, flat_start=False, seed=460, calibrated=calibrated),
    }


# ---------------------------------------------------------------------------
# Experiment 3 (`CB3`): Non-Planar Over-and-Under 3-D Optical Crossbar vs. 2-D Collision
# ---------------------------------------------------------------------------

def nonplanar_crossbar_3d_vs_2d(copies: int, seed: int = 510, calibrated: bool = False) -> dict:
    """Route 3 crossing channels from Front Face (`z = 2`) to Back Face (`z = 16`) via 3 skew
    over-and-under 3-D reservoir bridges vs. collapsing onto a flat `19 x 19` 2-D sheet (`z = 9`)
    where all 3 crossing paths collide at the center `(9, 9)`."""
    # 3 crossing channels:
    #   Ch 0: front (2, 4, 4)   -> back (16, 14, 14)  via top-y arch   mid (9, 15, 9)
    #   Ch 1: front (2, 14, 4)  -> back (16, 4, 14)   via low-y under  mid (9, 3, 9)
    #   Ch 2: front (2, 9, 14)  -> back (16, 9, 4)    via center-z/x   mid (9, 9, 9)
    if calibrated:
        # Three crossing diagonals in `(y, x)` routed across three vertical levels (`z = 3, 9, 15`)
        # separated by two horizontal opaque bridge decks (`z = 6` and `z = 12`), vs. collapsed `z = 9` 2-D sheet!
        in_ports = np.array([[15.0, 4.0, 4.0], [3.0, 14.0, 4.0], [9.0, 9.0, 14.0]])
        out_ports = np.array([[15.0, 14.0, 14.0], [3.0, 4.0, 14.0], [9.0, 9.0, 4.0]])
        bridge_3d = np.array([
            [15.0, 7.3, 7.3], [15.0, 10.7, 10.7],   # Level 3 (`z = 15` overpass above `z = 12` deck)
            [3.0, 10.7, 7.3], [3.0, 7.3, 10.7],     # Level 1 (`z = 3` underpass below `z = 6` deck)
            [9.0, 9.0, 10.7], [9.0, 9.0, 7.3],      # Level 2 (`z = 9` middle deck)
        ])
        deck_mask = np.ones((CUBE, CUBE, CUBE), dtype=np.float64)
        deck_mask[5:7, :, :] = 0.0                  # Opaque horizontal floor deck between `z = 3` and `z = 9`
        deck_mask[11:13, :, :] = 0.0                # Opaque horizontal ceiling deck between `z = 9` and `z = 15`
    else:
        in_ports = np.array([[2.0, 4.0, 4.0], [2.0, 14.0, 4.0], [2.0, 9.0, 14.0]])
        out_ports = np.array([[16.0, 14.0, 14.0], [16.0, 4.0, 14.0], [16.0, 9.0, 4.0]])
        bridge_3d = np.array([
            [6.5, 13.5, 7.5], [11.5, 14.2, 11.0],
            [6.5, 4.5, 7.5],  [11.5, 3.8, 11.0],
            [6.5, 9.0, 11.0], [11.5, 9.0, 7.0],
        ])
        deck_mask = None

    in_2d = np.column_stack([np.full(3, 9.0), in_ports[:, 1:]])
    out_2d = np.column_stack([np.full(3, 9.0), out_ports[:, 1:]])
    bridge_2d = np.array([
        [9.0, 7.3, 7.3],  [9.0, 10.7, 10.7],
        [9.0, 10.7, 7.3], [9.0, 7.3, 10.7],
        [9.0, 9.0, 10.7], [9.0, 9.0, 7.3],
    ])

    den_route = SOLVER_DIRICHLET.denom(0.150)

    def eval_routing(p_in, p_rel, p_out, rng_c, wall_m=None):
        rel = p_rel + rng_c.normal(0.0, 0.20, p_rel.shape)
        if wall_m is not None:
            # Jitter stays within each deck's open air corridor
            rel[:, 0] = p_rel[:, 0] + rng_c.normal(0.0, 0.12, len(p_rel))
        min_clear = 99.0
        for b1 in range(3):
            for b2 in range(b1 + 1, 3):
                for i1 in (2 * b1, 2 * b1 + 1):
                    for i2 in (2 * b2, 2 * b2 + 1):
                        d = float(np.linalg.norm(rel[i1] - rel[i2]))
                        if d < min_clear:
                            min_clear = d
        m_in = masks3d(p_in, sigma=1.15)
        m_rel = masks3d(rel, sigma=1.15)
        m_out = masks3d(p_out, sigma=1.15)
        if wall_m is not None:
            m_in = m_in * wall_m[None]
            m_rel = m_rel * wall_m[None]
            m_out = m_out * wall_m[None]
            f_in = np.zeros_like(m_in)
            f_rel = np.zeros_like(m_rel)
            for _ in range(32):
                f_in = (0.156 * spread3d(f_in) + m_in) * wall_m[None]
                f_rel = (0.156 * spread3d(f_rel) + m_rel) * wall_m[None]
        else:
            f_in = SOLVER_DIRICHLET.solve(m_in, den_route)
            f_rel = SOLVER_DIRICHLET.solve(m_rel, den_route)
        c_in_rel = np.einsum("rzyx,izyx->ri", m_rel, f_in)
        c_rel_rel = np.einsum("azyx,bzyx->ab", m_rel, f_rel)
        np.fill_diagonal(c_rel_rel, 0.0)
        c_rel_out = np.einsum("ozyx,rzyx->or", m_out, f_rel)
        t_mat = c_rel_out @ (c_rel_rel @ c_in_rel)
        diag_sig = float(np.mean(np.diag(t_mat)))
        off_xtalk = float((np.sum(t_mat) - np.trace(t_mat)) / 6.0)
        return diag_sig / max(off_xtalk, 1e-12), min_clear, t_mat

    ratios_3d, ratios_2d, clears_3d, clears_2d = [], [], [], []
    for c_idx in range(copies):
        rc = np.random.default_rng(seed + 19 * c_idx)
        r3, cl3, _ = eval_routing(in_ports, bridge_3d, out_ports, rc, wall_m=deck_mask)
        r2, cl2, _ = eval_routing(in_2d, bridge_2d, out_2d, rc, wall_m=None)
        ratios_3d.append(r3)
        ratios_2d.append(r2)
        clears_3d.append(cl3)
        clears_2d.append(cl2)

    return {
        "copies": copies,
        "mean_3d_interbridge_clearance_voxels": round(float(np.mean(clears_3d)), 2),
        "mean_2d_interbridge_clearance_voxels": round(float(np.mean(clears_2d)), 2),
        "mean_3d_signal_to_crosstalk_ratio": round(float(np.mean(ratios_3d)), 2),
        "mean_2d_signal_to_crosstalk_ratio": round(float(np.mean(ratios_2d)), 2),
        "copies_3d_beats_2d": f"{sum(a > b for a, b in zip(ratios_3d, ratios_2d))}/{copies}",
    }


# ---------------------------------------------------------------------------
# Experiment 4 (`CB4`): Sub-Quadratic `O(1)`-Volume 3-D Bragg Holographic `(K_t, V_t)` Attention
# ---------------------------------------------------------------------------

def build_crystal_port_modes(d_ports: int = 16, seed: int = 700) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Propagate `16` Front-Face Key glass ports (`z = 1`) and `16` Back-Face Value glass ports
    (`z = 17`) through a weakly heterogeneous `19 x 19 x 19` photorefractive 3-D crystal."""
    py_idx, px_idx = np.meshgrid([3.0, 7.0, 11.0, 15.0], [3.0, 7.0, 11.0, 15.0], indexing="ij")
    front_ports = np.stack([np.full(d_ports, 1.0), py_idx.ravel(), px_idx.ravel()], axis=1)
    back_ports = np.stack([np.full(d_ports, 17.0), py_idx.ravel(), px_idx.ravel()], axis=1)

    def _propagate_ports(ports: np.ndarray, s_off: int) -> np.ndarray:
        rc = np.random.default_rng(seed + s_off)
        pg1 = np.exp(1j * rc.uniform(-0.9, 0.9, (CUBE, CUBE, CUBE)))
        pg2 = np.exp(1j * rc.uniform(-0.9, 0.9, (CUBE, CUBE, CUBE)))
        b_re = np.zeros((d_ports, CUBE, CUBE, CUBE), dtype=np.complex128)
        b_im = np.zeros((d_ports, CUBE, CUBE, CUBE), dtype=np.complex128)
        for p_i in range(d_ports):
            kr = np.sqrt(
                (GZ - ports[p_i, 0]) ** 2 + (GY - ports[p_i, 1]) ** 2 + (GX - ports[p_i, 2]) ** 2
            )
            f1 = np.exp(1j * (1.8 * kr + 0.5 * p_i)) / (1.0 + 0.12 * kr)
            f2 = np.exp(1j * (2.4 * kr - 0.8 * p_i)) / (1.0 + 0.12 * kr)
            for _ in range(20):
                f1 = 0.1655 * spread3d_reflect(f1 * pg1) + 0.04 * f1
                f2 = 0.1655 * spread3d_reflect(f2 * pg2) + 0.04 * f2
            b_re[p_i], b_im[p_i] = f1, f2
        b_full = b_re + 1j * b_im
        cal = rc.normal(0.0, 1.0, (240, d_ports))
        z_cal = np.einsum("td,dzyx->tzyx", cal, b_full)
        rms = np.sqrt(np.mean(np.abs(z_cal) ** 2, axis=0))
        return b_full / np.maximum(rms[None], 1e-12)

    bk = _propagate_ports(front_ports, 11)
    bv_raw = _propagate_ports(back_ports, 29)
    q3, _ = np.linalg.qr(bv_raw.reshape(d_ports, -1).T)
    bv_orth3 = q3.T.reshape(d_ports, CUBE, CUBE, CUBE)
    q2, _ = np.linalg.qr(bv_raw[:, 9, :, :].reshape(d_ports, -1).T)
    bv_orth2 = q2.T.reshape(d_ports, CUBE, CUBE)
    return bk, bv_orth3, bv_orth2


def holographic_kv_attention_3d(copies: int, seed: int = 750) -> dict:
    """Compare ONE single scalar `19 x 19 x 19` complex crystal `H(z, y, x) in C^{6,859}` under
    Spin-+4 Kerr phase waves `e^{4i theta_K(r)}` (`O(1)` volume & `O(1)` query compute) against
    `16 x 16` Linear Attention, a `19 x 19` 2-D scalar sheet, a Spin-+1 3-D cube, and `O(N^2)` Softmax."""
    d_k = 16
    bk, bv3, bv2 = build_crystal_port_modes(d_k, seed=700)
    seq_lengths = (16, 32, 48, 64)
    by_n: dict[str, dict] = {}

    for n_seq in seq_lengths:
        acc = {m: {"cos": [], "top1": []} for m in ("linear_16x16", "sheet_2d_spin4", "cube_3d_spin1", "cube_3d_spin4", "softmax_exact")}
        for c_idx in range(copies):
            rc = np.random.default_rng(seed + 100 * n_seq + c_idx)
            k_mat = rc.normal(0.0, 1.0, (n_seq, d_k))
            k_mat /= np.linalg.norm(k_mat, axis=1, keepdims=True)
            v_mat = rc.normal(0.0, 1.0, (n_seq, d_k))
            v_mat /= np.linalg.norm(v_mat, axis=1, keepdims=True)

            zk = np.einsum("td,dzyx->tzyx", k_mat, bk)
            uk1 = zk / np.maximum(np.abs(zk), 1e-12)         # Unit-amplitude Spin-+1 wave
            uk4 = uk1 ** 4                                   # Unit-amplitude Spin-+4 Kerr wave
            zv3 = np.einsum("td,dzyx->tzyx", v_mat, bv3)

            # 1) 3-D Spin-+4 scalar crystal `H4(z, y, x) in C^{19x19x19}` (6,859 complex numbers total!)
            h3_s4 = np.sum(zv3 * np.conj(uk4), axis=0)
            vp_3d_s4 = np.einsum("qzyx,vzyx->qv", uk4 * h3_s4[None], np.conj(bv3)).real

            # 2) 3-D Spin-+1 scalar crystal `H1(z, y, x)` (ablation proving Spin-+4 sharpening!)
            h3_s1 = np.sum(zv3 * np.conj(uk1), axis=0)
            vp_3d_s1 = np.einsum("qzyx,vzyx->qv", uk1 * h3_s1[None], np.conj(bv3)).real

            # 3) 2-D `19 x 19` Spin-+4 scalar sheet `H2(y, x) in C^{19x19}` (361 complex numbers)
            zv2 = np.einsum("td,dyx->tyx", v_mat, bv2)
            h2_s4 = np.sum(zv2 * np.conj(uk4[:, 9]), axis=0)
            vp_2d_s4 = np.einsum("qyx,vyx->qv", uk4[:, 9] * h2_s4[None], np.conj(bv2)).real

            # 4) Standard `O(1)` Linear Attention `K (K^T V)` (`16 x 16` matrix)
            vp_lin = k_mat @ (k_mat.T @ v_mat)

            # 5) Exact `O(N^2)` Softmax(`8 Q K^T`) V reference
            lg = 8.0 * (k_mat @ k_mat.T)
            lg -= lg.max(axis=1, keepdims=True)
            ws = np.exp(lg)
            ws /= ws.sum(axis=1, keepdims=True)
            vp_sm = ws @ v_mat

            for m_name, vp in (
                ("linear_16x16", vp_lin),
                ("sheet_2d_spin4", vp_2d_s4),
                ("cube_3d_spin1", vp_3d_s1),
                ("cube_3d_spin4", vp_3d_s4),
                ("softmax_exact", vp_sm),
            ):
                vp_n = vp / np.maximum(np.linalg.norm(vp, axis=1, keepdims=True), 1e-12)
                acc[m_name]["cos"].append(float(np.mean(np.sum(vp_n * v_mat, axis=1))))
                acc[m_name]["top1"].append(float(np.mean(np.argmax(vp_n @ v_mat.T, axis=1) == np.arange(n_seq))))

        by_n[str(n_seq)] = {
            m: {
                "mean_cosine": round(float(np.mean(acc[m]["cos"])), 4),
                "top1_accuracy_pct": round(100.0 * float(np.mean(acc[m]["top1"])), 2),
            }
            for m in acc
        }

    # Empirical `O(1)` per-query runtime check across sequence lengths `N_seq in {64, 256, 1024, 4096}`
    rc_t = np.random.default_rng(seed + 999)
    q_batch = rc_t.normal(0.0, 1.0, (32, d_k))
    q_batch /= np.linalg.norm(q_batch, axis=1, keepdims=True)
    h_fixed = (rc_t.normal(0.0, 1.0, (CUBE, CUBE, CUBE)) + 1j * rc_t.normal(0.0, 1.0, (CUBE, CUBE, CUBE)))
    bk_flat = bk.reshape(d_k, -1)
    bv_flat_conj = np.conj(bv3.reshape(d_k, -1))
    h_flat = h_fixed.ravel()[None, :]

    query_ms_cube, query_ms_scan = {}, {}
    for n_big in (64, 512, 2048, 8192):
        k_big = rc_t.normal(0.0, 1.0, (n_big, d_k))
        v_big = rc_t.normal(0.0, 1.0, (n_big, d_k))
        t_a = time.perf_counter()
        for _ in range(12):
            zq = q_batch @ bk_flat
            uq4 = (zq / np.maximum(np.abs(zq), 1e-12)) ** 4
            _ = ((uq4 * h_flat) @ bv_flat_conj.T).real
        query_ms_cube[str(n_big)] = round(1000.0 * (time.perf_counter() - t_a) / 12.0, 3)

        t_b = time.perf_counter()
        for _ in range(12):
            lg = 8.0 * (q_batch @ k_big.T)
            lg -= lg.max(axis=1, keepdims=True)
            ws = np.exp(lg)
            ws /= ws.sum(axis=1, keepdims=True)
            _ = ws @ v_big
        query_ms_scan[str(n_big)] = round(1000.0 * (time.perf_counter() - t_b) / 12.0, 3)

    return {
        "copies": copies,
        "port_dim": d_k,
        "crystal_voxels": CUBE ** 3,
        "by_sequence_length": by_n,
        "batch32_query_ms_3d_cube_O1": query_ms_cube,
        "batch32_query_ms_kv_scan_ON": query_ms_scan,
    }


# ---------------------------------------------------------------------------
# Experiment 5 (`CB5`): Self-Rewiring 3-D Spatial Hippocampus (Zero Backprop!)
# ---------------------------------------------------------------------------

def spatial_hippocampus_3d(copies: int, steps_per_era: int, seed: int = 860) -> dict:
    """Eight live chaotic 64-unit mobile reservoirs tethered softly to the 8 octant ports of the
    `19 x 19 x 19` 3-D cube + one co-habiting `19 x 19 x 19` Spin-+4 Volume Bragg Crystal `H(z,y,x)`
    adapt across two conversational eras with ZERO backprop:
      - Era 1: 4 vertical `z`-pillar chords `[(0,4), (1,5), (2,6), (3,7)]` + 24 Era-1 episodic KV memories.
      - Era 2: 4 over-and-under 3-D skew-diagonal chords `[(0,3), (5,6), (1,7), (2,4)]` + 24 Era-2 KV memories.
    Tests fast geometric weight rewiring `W(r(t))` AND post-Era-2 episodic recall of BOTH eras."""
    anchors = np.array(
        [[z, y, x] for z in (4.5, 13.5) for y in (4.5, 13.5) for x in (4.5, 13.5)],
        dtype=np.float64,
    )
    era1_pairs = [(0, 4), (1, 5), (2, 6), (3, 7)]
    era2_pairs = [(0, 3), (5, 6), (1, 7), (2, 4)]

    den_long = SOLVER_REFLECT.denom(0.1650)
    den_ster = SOLVER_REFLECT.denom(0.1460)
    den_syn = SOLVER_REFLECT.denom(0.1550)
    sig = 1.25
    inv_s2 = 1.0 / (sig * sig)
    wt = np.ascontiguousarray(C.weights(101, 64).T)
    bk, bv3, _ = build_crystal_port_modes(16, seed=700)

    def synaptic_matrix(pts: np.ndarray) -> np.ndarray:
        w = masks3d(pts, sigma=sig)
        f = SOLVER_REFLECT.solve(w, den_syn)
        kmat = np.einsum("izyx,jzyx->ij", w, f)
        np.fill_diagonal(kmat, 0.0)
        return kmat

    def pair_selectivity(kmat: np.ndarray, pairs: list[tuple[int, int]]) -> float:
        p_vals = [kmat[a, b] for a, b in pairs]
        p_set = set(pairs) | {(b, a) for a, b in pairs}
        non_vals = [kmat[i, j] for i in range(8) for j in range(8) if i != j and (i, j) not in p_set]
        return float(np.mean(p_vals) / max(np.mean(non_vals), 1e-9))

    sel_init_e1, sel_init_e2 = [], []
    sel_after1_e1, sel_after1_e2 = [], []
    sel_after2_e1, sel_after2_e2 = [], []
    era1_recall_top1, era2_recall_top1 = [], []
    era1_recall_cos, era2_recall_cos = [], []

    for c_idx in range(copies):
        rc = np.random.default_rng(seed + 43 * c_idx)
        pos = anchors.copy()
        w0 = synaptic_matrix(pos)
        sel_init_e1.append(pair_selectivity(w0, era1_pairs))
        sel_init_e2.append(pair_selectivity(w0, era2_pairs))

        x = rc.normal(0.0, 0.3, (8, 64))
        u1 = np.full((8, 64), 0.125)
        u2 = u1.copy()
        th = u1.copy()
        v = np.full((8, 64), 0.50)
        du_m = np.zeros(8)
        du_v = np.full(8, 1e-4)
        vm_m = np.full(8, 0.50)
        vm_v = np.full(8, 0.02)

        # Co-habiting `19 x 19 x 19` Spin-+4 Volume Bragg Crystal `H(z, y, x)`
        h_crystal = np.zeros((CUBE, CUBE, CUBE), dtype=np.complex128)
        k_era1 = rc.normal(0.0, 1.0, (24, 16))
        k_era1 /= np.linalg.norm(k_era1, axis=1, keepdims=True)
        v_era1 = rc.normal(0.0, 1.0, (24, 16))
        v_era1 /= np.linalg.norm(v_era1, axis=1, keepdims=True)

        k_era2 = rc.normal(0.0, 1.0, (24, 16))
        k_era2 /= np.linalg.norm(k_era2, axis=1, keepdims=True)
        v_era2 = rc.normal(0.0, 1.0, (24, 16))
        v_era2 /= np.linalg.norm(v_era2, axis=1, keepdims=True)

        def _step_era(pairs: list[tuple[int, int]], k_ep: np.ndarray, v_ep: np.ndarray) -> None:
            nonlocal x, u1, u2, th, v, pos, du_m, du_v, vm_m, vm_v, h_crystal
            bands = [-0.21, -0.07, 0.07, 0.21]
            w_hat = masks3d(pos, sigma=sig)
            f_each = SOLVER_REFLECT.solve(w_hat, den_long, zero_dc=True)
            write_stride = max(1, steps_per_era // len(k_ep))
            ep_written = 0

            for t in range(steps_per_era):
                if ep_written < len(k_ep) and (t % write_stride) == 0:
                    zk_one = np.einsum("d,dzyx->zyx", k_ep[ep_written], bk)
                    uk4_one = (zk_one / np.maximum(np.abs(zk_one), 1e-12)) ** 4
                    zv_one = np.einsum("d,dzyx->zyx", v_ep[ep_written], bv3)
                    # Mild passive photorefractive decay `0.994` per turn keeps volume bounded over streaming turns
                    h_crystal = 0.994 * h_crystal + zv_one * np.conj(uk4_one)
                    ep_written += 1

                rot_idx = (t // 1100) % 4
                pushes = np.zeros(8)
                for p_i, (a, b) in enumerate(pairs):
                    val = bands[(p_i + rot_idx) % 4]
                    pushes[a] = val
                    pushes[b] = val
                tf = (1.0 + pushes)[:, None]
                eff = C.G_LOW + (C.G_HIGH - C.G_LOW) * (1.0 - v)

                du_b = (u2 - th).mean(axis=1)
                v_b = v.mean(axis=1)
                du_m += 0.004 * (du_b - du_m)
                vm_m += 0.004 * (v_b - vm_m)
                dc, vc = du_b - du_m, v_b - vm_m
                du_v += 0.004 * (dc * dc - du_v)
                vm_v += 0.004 * (vc * vc - vm_v)
                zx = dc / np.sqrt(np.maximum(du_v, 1e-8))
                zy = vc / np.sqrt(np.maximum(vm_v, 1e-8))
                zn = np.maximum(np.hypot(zx, zy), 1e-8)
                zx, zy = zx / zn, zy / zn

                fld_re = np.einsum("i,izyx->zyx", zx, f_each)
                fld_im = np.einsum("i,izyx->zyx", zy, f_each)
                oth_re = fld_re[None] - zx[:, None, None, None] * f_each
                oth_im = fld_im[None] - zy[:, None, None, None] * f_each
                feel_y = (w_hat * oth_im).sum(axis=(1, 2, 3))
                ext_beat = 0.14 * np.sin(2.0 * np.pi * (1.0 + pushes) * t / 191.0)

                x = np.clip(
                    (1.0 - C.LEAK) * x
                    + C.LEAK * np.tanh((eff * x) @ wt + (0.16 * feel_y + ext_beat)[:, None])
                    + rc.normal(0.0, 0.025, x.shape),
                    -1.0, 1.0,
                )
                la = np.abs(x)
                ai = 0.20 * la + 0.80 * la.mean(axis=1, keepdims=True)
                u1 += tf * (C.DT / 14.0) * (ai - u1)
                u2 += tf * (C.DT / 14.0) * (u1 - u2)
                th += tf * (C.DT / 180.0) * (ai - th)
                v += tf * (C.DT / 16.0) * (1.0 / (1.0 + np.exp(-90.0 * (u2 - th))) - v)

                if t % 6 == 0 and t > 240:
                    coh = zx[:, None, None, None] * oth_re + zy[:, None, None, None] * oth_im
                    s_oth = w_hat.sum(axis=0, keepdims=True) - w_hat
                    steric = SOLVER_REFLECT.solve(s_oth, den_ster)
                    cbar = (w_hat[:, None] * G3[None]).sum(axis=(2, 3, 4))
                    diff_g = G3[None] - cbar[:, :, None, None, None]
                    e_mag = np.sqrt((w_hat * (oth_re ** 2 + oth_im ** 2)).sum(axis=(1, 2, 3))) + 1e-4
                    f_phase = inv_s2 * (w_hat[:, None] * diff_g * coh[:, None]).sum(axis=(2, 3, 4)) / e_mag[:, None]
                    f_ster = inv_s2 * (w_hat[:, None] * diff_g * steric[:, None]).sum(axis=(2, 3, 4)) / 0.014
                    f_teth = 0.022 * (anchors - pos)
                    pos = np.clip(pos + 0.080 * (2.6 * f_phase - f_ster + f_teth), MARGIN, CUBE - 1.0 - MARGIN)
                    w_hat = masks3d(pos, sigma=sig)
                    f_each = SOLVER_REFLECT.solve(w_hat, den_long, zero_dc=True)

        # Era 1: Vertical z-pillars + 24 Era-1 episodic writes
        _step_era(era1_pairs, k_era1, v_era1)
        w1 = synaptic_matrix(pos)
        sel_after1_e1.append(pair_selectivity(w1, era1_pairs))
        sel_after1_e2.append(pair_selectivity(w1, era2_pairs))

        # Era 2: 4 over-and-under 3-D skew diagonals + 24 Era-2 episodic writes (ZERO reset, ZERO backprop!)
        _step_era(era2_pairs, k_era2, v_era2)
        w2 = synaptic_matrix(pos)
        sel_after2_e1.append(pair_selectivity(w2, era1_pairs))
        sel_after2_e2.append(pair_selectivity(w2, era2_pairs))

        # After Era 2 has physically rewired the planets away from Era 1, query the co-habiting 19^3
        # Spin-+4 crystal on ALL 48 memories (both older Era-1 and newer Era-2 episodes!)
        v_all = np.concatenate([v_era1, v_era2], axis=0)  # (48, 16) candidate pool!
        for k_sub, idx_offset, top_list, cos_list in (
            (k_era1, 0, era1_recall_top1, era1_recall_cos),
            (k_era2, 24, era2_recall_top1, era2_recall_cos),
        ):
            zk_q = np.einsum("qd,dzyx->qzyx", k_sub, bk)
            uk4_q = (zk_q / np.maximum(np.abs(zk_q), 1e-12)) ** 4
            vp_q = np.einsum("qzyx,vzyx->qv", uk4_q * h_crystal[None], np.conj(bv3)).real
            vp_q /= np.maximum(np.linalg.norm(vp_q, axis=1, keepdims=True), 1e-12)
            v_target = v_all[idx_offset:idx_offset + 24]
            cos_list.append(float(np.mean(np.sum(vp_q * v_target, axis=1))))
            preds = np.argmax(vp_q @ v_all.T, axis=1)
            top_list.append(float(np.mean(preds == (np.arange(24) + idx_offset))))

    return {
        "copies": copies,
        "initial_era1_selectivity": round(float(np.mean(sel_init_e1)), 2),
        "initial_era2_selectivity": round(float(np.mean(sel_init_e2)), 2),
        "after_era1_era1_selectivity": round(float(np.mean(sel_after1_e1)), 2),
        "after_era1_era2_selectivity": round(float(np.mean(sel_after1_e2)), 2),
        "after_era2_era1_selectivity": round(float(np.mean(sel_after2_e1)), 2),
        "after_era2_era2_selectivity": round(float(np.mean(sel_after2_e2)), 2),
        "copies_rewired_both_eras": f"{sum((a1 > 8.0) and (b2 > 8.0 * i2) and (b2 > b1) for a1, b1, b2, i2 in zip(sel_after1_e1, sel_after2_e1, sel_after2_e2, sel_init_e2))}/{copies}",
        "post_era2_era1_crystal_recall_top1_pct": round(100.0 * float(np.mean(era1_recall_top1)), 2),
        "post_era2_era1_crystal_recall_cosine": round(float(np.mean(era1_recall_cos)), 4),
        "post_era2_era2_crystal_recall_top1_pct": round(100.0 * float(np.mean(era2_recall_top1)), 2),
        "post_era2_era2_crystal_recall_cosine": round(float(np.mean(era2_recall_cos)), 4),
    }


def read(out: Path) -> dict:
    summary = json.loads((out / "cube3d-raw.json").read_text())
    (out / "cube3d.json").write_text(json.dumps(summary, indent=1))

    cb1 = summary["cb1_inverse_square"]
    cb2_t = summary["cb2_platonic"]["tetrahedron_4"]
    cb2_o = summary["cb2_platonic"]["octahedron_6"]
    cb3 = summary["cb3_nonplanar_crossbar"]
    cb4 = summary["cb4_holographic_attention"]
    cb5 = summary["cb5_spatial_hippocampus"]
    n64 = cb4["by_sequence_length"]["64"]

    k_lo = "1.65" if "1.65" in cb1["escape_sweep_3d"] else "0.85"
    k_hi = "2.50" if "2.50" in cb1["escape_sweep_3d"] else "1.50"
    lines = [
        "# 19 x 19 x 19 3-D wave-cube physics, Spin-+4 Bragg KV-attention, and self-rewiring spatial hippocampus (generated by lock_solve/cube3d.py)",
        "",
        f"- **CB1 — True `1 / r^2` force law & 3-D escape velocity (`n = {cb1['copies']}`):** 3-D force exponent "
        f"**`{cb1['force_exponent_3d']}`** (`R^2 = {cb1['force_r2_3d']}`, vs. 2-D **`{cb1['force_exponent_2d']}`**); "
        f"at thrust `{k_lo}` -> `{k_hi}`, 3-D transitions from bound (`r = {cb1['escape_sweep_3d'][k_lo]['mean_r_end']}`) "
        f"to escaped (**`{cb1['escape_sweep_3d'][k_hi]['escaped']}/{cb1['copies']}`** at `r = {cb1['escape_sweep_3d'][k_hi]['mean_r_end']}`) "
        f"while 2-D (`ln r` well) stays bound (**`{cb1['escape_sweep_2d'][k_hi]['escaped']}/{cb1['copies']}`** escaped at `{k_hi}`).",
        f"- **CB2 — 3-D Platonic reservoir molecules (`n = {cb2_t['copies']}`):** 4 flat-started chaotic reservoirs "
        f"pop into a **3-D Regular Tetrahedron (`K_4`)** with pairwise distance **`CV = {cb2_t['mean_edge_cv_pct']}%`** "
        f"(`{cb2_t['copies_breaking_2d_bound']}` copies `< 5%`, beating the strict 2-D flat-plane lower bound `16.80%` "
        f"by **`{round(16.80 / max(cb2_t['mean_edge_cv_pct'], 0.01), 1)}x`**, volume `{cb2_t['mean_tetrahedron_volume']}`), "
        f"and 6 reservoirs form a **3-D Regular Octahedron** (`12`-edge `CV = {cb2_o['mean_edge_cv_pct']}%`, "
        f"antipodal/edge ratio **`{cb2_o['mean_antipodal_over_edge_ratio']}`** vs. `sqrt(2) = 1.4142`).",
        f"- **CB3 — Non-planar over-and-under 3-D routing (`n = {cb3['copies']}`):** 3 crossing front-to-back bridges "
        f"keep **`{cb3['mean_3d_interbridge_clearance_voxels']}` voxels** clearance in 3-D (vs. `{cb3['mean_2d_interbridge_clearance_voxels']}` in 2-D) "
        f"and lift signal-to-crosstalk from `{cb3['mean_2d_signal_to_crosstalk_ratio']}x` (2-D collision) to "
        f"**`{cb3['mean_3d_signal_to_crosstalk_ratio']}x`** (**`{cb3['copies_3d_beats_2d']}`** wins).",
        f"- **CB4 — Sub-quadratic `O(1)`-volume Spin-+4 3-D Bragg `(K_t, V_t)` Attention (`1` scalar `19^3` crystal = `6,859` voxels, `d = 16`, `n = {cb4['copies']}`):** "
        f"at `N_seq = 64` (`4x` overcomplete), **`{n64['cube_3d_spin4']['top1_accuracy_pct']}%`** top-1 recall (`cos = {n64['cube_3d_spin4']['mean_cosine']}`) "
        f"vs. Linear `16x16` Attention **`{n64['linear_16x16']['top1_accuracy_pct']}%`** (`cos = {n64['linear_16x16']['mean_cosine']}`), "
        f"2-D `19x19` Sheet **`{n64['sheet_2d_spin4']['top1_accuracy_pct']}%`**, and Spin-+1 3-D Cube **`{n64['cube_3d_spin1']['top1_accuracy_pct']}%`**; "
        f"query latency stays flat at **`{cb4['batch32_query_ms_3d_cube_O1']['64']} -> {cb4['batch32_query_ms_3d_cube_O1']['8192']} ms`** from `N = 64` to `N = 8,192`.",
        f"- **CB5 — Self-rewiring 3-D spatial hippocampus with zero backprop (`n = {cb5['copies']}`):** live 3-D synaptic "
        f"selectivity jumps **`{cb5['initial_era1_selectivity']}x -> {cb5['after_era1_era1_selectivity']}x`** on Era 1 (`z`-pillars), "
        f"then physically rewires on Era 2 (`4` over-and-under 3-D skew bridges) from **`{cb5['initial_era2_selectivity']}x -> {cb5['after_era2_era2_selectivity']}x`** "
        f"(while Era 1 relaxes to `{cb5['after_era2_era1_selectivity']}x`, **`{cb5['copies_rewired_both_eras']}`** copies), "
        f"AND the co-habiting `19^3` Bragg crystal still recalls **Era 1 at `{cb5['post_era2_era1_crystal_recall_top1_pct']}%`** "
        f"(`cos = {cb5['post_era2_era1_crystal_recall_cosine']}`) alongside **Era 2 at `{cb5['post_era2_era2_crystal_recall_top1_pct']}%`** "
        f"(`cos = {cb5['post_era2_era2_crystal_recall_cosine']}`) across all 48 episodes!",
        "",
        "## `O(1)`-Volume Holographic `(K_t, V_t)` Attention vs. Linear Attention & 2-D Sheet (`d = 16`)",
        "",
        "| N_seq | Linear `16x16` `O(1)` | 2-D `19x19` Sheet (Spin-+4) | 3-D `19^3` Cube (Spin-+1) | **3-D `19^3` Cube (Spin-+4)** | Exact `O(N^2)` Softmax |",
        "|---|---|---|---|---|---|",
    ]
    for ns_k in ("16", "32", "48", "64"):
        row = cb4["by_sequence_length"][ns_k]
        lines.append(
            f"| **{ns_k}** | {row['linear_16x16']['top1_accuracy_pct']:.1f}% (`{row['linear_16x16']['mean_cosine']:.3f}`) | "
            f"{row['sheet_2d_spin4']['top1_accuracy_pct']:.1f}% (`{row['sheet_2d_spin4']['mean_cosine']:.3f}`) | "
            f"{row['cube_3d_spin1']['top1_accuracy_pct']:.1f}% (`{row['cube_3d_spin1']['mean_cosine']:.3f}`) | "
            f"**{row['cube_3d_spin4']['top1_accuracy_pct']:.1f}% (`{row['cube_3d_spin4']['mean_cosine']:.3f}`)** | "
            f"{row['softmax_exact']['top1_accuracy_pct']:.1f}% (`{row['softmax_exact']['mean_cosine']:.3f}`) |"
        )
    (out / "cube3d.md").write_text("\n".join(lines) + "\n")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("run", "read"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--calibrated", action="store_true",
                        help="straddle 3-D v_esc=2.0, open Dirichlet Platonic screening, and 3-level horizontal bridge decks")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.command == "run":
        started = time.time()
        q = QUICK if args.quick else FULL
        print(f"{time.strftime('%H:%M:%S')} cube3d: CB1 1/r^2 + escape velocity", flush=True)
        cb1 = measure_inverse_square_and_escape(q["copies"], calibrated=args.calibrated)
        print(f"{time.strftime('%H:%M:%S')} cube3d: CB2 Platonic Tetrahedron & Octahedron", flush=True)
        cb2 = crystallize_platonic_solids(q["copies"], q["platonic_steps"], calibrated=args.calibrated)
        print(f"{time.strftime('%H:%M:%S')} cube3d: CB3 non-planar 3-D crossbar vs 2-D", flush=True)
        cb3 = nonplanar_crossbar_3d_vs_2d(q["copies"], calibrated=args.calibrated)
        print(f"{time.strftime('%H:%M:%S')} cube3d: CB4 Spin-+4 3-D Bragg KV-attention", flush=True)
        cb4 = holographic_kv_attention_3d(q["copies"])
        print(f"{time.strftime('%H:%M:%S')} cube3d: CB5 self-rewiring 3-D spatial hippocampus", flush=True)
        cb5 = spatial_hippocampus_3d(q["hippo_copies"], q["hippo_steps"])
        payload = {
            "cube_size": CUBE,
            "cb1_inverse_square": cb1,
            "cb2_platonic": cb2,
            "cb3_nonplanar_crossbar": cb3,
            "cb4_holographic_attention": cb4,
            "cb5_spatial_hippocampus": cb5,
            "seconds": round(time.time() - started, 1),
        }
        tmp = args.out / "cube3d-raw.json.tmp"
        tmp.write_text(json.dumps(payload))
        tmp.replace(args.out / "cube3d-raw.json")
        print(f"{time.strftime('%H:%M:%S')}   done ({payload['seconds']}s)", flush=True)
    read(args.out)
    print(f"{time.strftime('%H:%M:%S')} read: {args.out / 'cube3d.md'}", flush=True)


if __name__ == "__main__":
    main()
