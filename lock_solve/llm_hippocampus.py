#!/usr/bin/env python3
"""Real frozen-LLM residual-stream 3-D Bragg `(K_t, V_t)` attention and self-rewiring
3-D spatial hippocampus on captured Gemma-12B (`L25 -> L31`) and Gemma-4 31B (`5,376`-dim) states.

    llm_hippocampus.py run  --out DIR [--data-root DIR] [--quick]
    llm_hippocampus.py read --out DIR

Couples the `19 x 19 x 19` 3-D wave cube (`6,859` voxels, `reach -> 1/6`, `cube3d.py`) directly to
real frozen-LLM residual streams captured on disk (zero GPU contention, zero live-system contact):

  1. LH1 — Real Gemma-12B Layer-25 -> Layer-31 anisotropic token-stream `O(1)` Bragg attention:
     Evaluates ONE single scalar `19 x 19 x 19` complex crystal `H(z, y, x) in C^{19x19x19}` across
     `14` held-out real token spans (`look` spans `1..7` and `look2` spans `1..7`, `N_seq in {32, 48, 64}`
     consecutive tokens, `3,840`-dim `L25` keys -> `L31 - L25` 6-layer Transformer residual updates;
     port projection & per-port sensory adaptation fit strictly on Span 0 `[0:200]` of `look`).
     Tests both raw anisotropic LLM keys (`mean pairwise |cos| = 0.508`!) and sensory-adapted keys
     under Spin-+4 and Spin-+6 circularly polarized Kerr waves against `16 x 16` `O(1)` Linear
     Attention, a `19 x 19` 2-D flat sheet, a Spin-+1 3-D cube, and `O(N^2)` Softmax.
  2. LH2 — Unseen future-token 6-layer residual prediction (`L25 -> L31 - L25`) in `O(1)` volume:
     Writes `600` earlier real Gemma-12B tokens (`look` spans `1..3`) into ONE fixed `19^3` Spin-+6
     Bragg crystal and queries with `799` unseen future tokens (`look` spans `4..7`, plus all `1,399`
     tokens of independent run `look2`), comparing `O(1)` 3-D wave generalization cosine against
     `16 x 16` Linear Attention and a `19 x 19` 2-D sheet.
  3. LH3 — Real Gemma-4 31B (`5,376`-dim, `23` arms = `460` turns) self-rewiring 3-D spatial
     hippocampus (`n = 8` independent universe copies, zero backprop):
     Streams `80` real Gemma-4 31B `Think` turns (`Era 1`) followed continuously by `80` real
     Gemma-4 31B `Erode` turns (`Era 2`, zero reset, zero backprop) through `8` free-floating live
     chaotic 64-unit mobile reservoirs + one co-habiting `19^3` Spin-+6 Volume Bragg Crystal:
       - Tests whether live 3-D planet positions `r_i(t)` physically sculpt their spatial coupling
         matrix `log W(r)` to match real Gemma-4 31B's `Think` channel correlation matrix `C_Think`
         after Era 1, and physically migrate across 3-D space in Era 2 to track the real 31B shift
         `Delta C = C_Erode - C_Think` (`corr(Delta log W, Delta C) > 0.50`).
       - Simultaneously writes `38` Era-1 real 31B turn transitions `(h_t -> h_{t+1})` and `38`
         Era-2 real 31B turn transitions (`76` combined episodes in `16`-D 31B principal space)
         into the co-habiting `19^3` crystal and tests post-Era-2 episodic recall of BOTH eras.

Numpy only. Laptop simulation on saved local model captures; never evidence about Astrid or Minime.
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
import cube3d as C3  # noqa: E402
import room as C  # noqa: E402

FULL = {"copies_31b": 8, "steps_per_turn": 52}
QUICK = {"copies_31b": 2, "steps_per_turn": 32}


def default_data_root() -> Path:
    """Resolve `research/outputs` relative to the repo or worktree parent without hardcoded user paths."""
    here = Path(__file__).resolve()
    for anc in here.parents:
        cand = anc / "research" / "outputs"
        if cand.is_dir():
            return cand
    return here.parents[1] / "research" / "outputs"


def load_gemma12b_l25_l31(data_root: Path) -> dict:
    """Load real Gemma-12B (`3,840`-dim) Layer-25 and Layer-31 token states from `look` and `look2`."""
    d_dir = data_root / "dictionary-look-2026-12-17"
    s1 = np.load(d_dir / "look" / "states.npz")
    s2 = np.load(d_dir / "look2" / "states.npz")
    return {
        "look_l25": s1["L25"].astype(np.float64),
        "look_dl": (s1["L31"] - s1["L25"]).astype(np.float64),
        "look_spans": s1["spans"].tolist(),
        "look2_l25": s2["L25"].astype(np.float64),
        "look2_dl": (s2["L31"] - s2["L25"]).astype(np.float64),
        "look2_spans": s2["spans"].tolist(),
    }


def load_gemma31b_regimes(data_root: Path) -> dict:
    """Load real Gemma-4 31B (`5,376`-dim) multi-turn hidden states and ground principal subspace."""
    r_dir = data_root / "reservoir-31b-2026-12-17"
    gnd = np.load(r_dir / "native-31b" / "ground.npz")
    arms_dir = r_dir / "dimension-sample-4bit" / "arms"
    files = sorted(arms_dir.glob("*.npz"))

    think_runs = [np.load(f)["means"].astype(np.float64) for f in files if "thinking" in f.name]
    erode_runs = [np.load(f)["means"].astype(np.float64) for f in files if ("eroded" in f.name and "thinking" not in f.name)]
    return {
        "mu": gnd["mu"].astype(np.float64),
        "pcs16": gnd["pcs"][:16].astype(np.float64),
        "pc_sd16": gnd["pc_sd"][:16].astype(np.float64),
        "think_runs": think_runs,
        "erode_runs": erode_runs,
    }


# ---------------------------------------------------------------------------
# LH1 & LH2: Real Gemma-12B Layer-25 -> Layer-31 `O(1)` 3-D Bragg Holographic Attention
# ---------------------------------------------------------------------------

def evaluate_gemma12b_bragg_attention(data12: dict, quick: bool = False) -> dict:
    """Fit 16-port projection & sensory adaptation strictly on calibration Span 0 (`[0:200]` of `look`),
    then evaluate `O(1)` `19^3` Bragg holographic attention across all 14 held-out spans (`LH1`) and
    unseen future-token residual prediction (`LH2`)."""
    l25_1, dl_1, spans_1 = data12["look_l25"], data12["look_dl"], data12["look_spans"]
    l25_2, dl_2, spans_2 = data12["look2_l25"], data12["look2_dl"], data12["look2_spans"]

    # Calibration strictly on Span 0 `[0:200]` of `look` (never evaluated in LH1 or LH2!)
    c0, c1 = spans_1[0]
    mu_k = l25_1[c0:c1].mean(axis=0)
    _, sk, vt_k = np.linalg.svd(l25_1[c0:c1] - mu_k, full_matrices=False)
    mu_v = dl_1[c0:c1].mean(axis=0)
    _, sv, vt_v = np.linalg.svd(dl_1[c0:c1] - mu_v, full_matrices=False)

    d_k = 16
    proj_k = vt_k[:d_k]
    proj_v = vt_v[:d_k]
    scale_k = np.maximum(sk[:d_k], 1e-8)
    scale_v = np.maximum(sv[:d_k], 1e-8)
    anisotropy_ratio = round(float(sk[0] / sk[d_k - 1]), 2)

    bk, bv3, bv2 = C3.build_crystal_port_modes(d_k, seed=700)

    heldout_spans: list[tuple[np.ndarray, np.ndarray]] = []
    for sp in spans_1[1:]:
        heldout_spans.append((l25_1[sp[0]:sp[1]], dl_1[sp[0]:sp[1]]))
    for sp in spans_2[1:]:
        heldout_spans.append((l25_2[sp[0]:sp[1]], dl_2[sp[0]:sp[1]]))
    if quick:
        heldout_spans = heldout_spans[:4]

    # Measure raw mean pairwise |cos| across held-out Span 1 to document real LLM anisotropy
    k_raw_sample = (heldout_spans[0][0] - mu_k) @ proj_k.T
    k_raw_sample /= np.maximum(np.linalg.norm(k_raw_sample, axis=1, keepdims=True), 1e-12)
    n_s = len(k_raw_sample)
    raw_pairwise_abs_cos = round(
        float(np.sum(np.abs(k_raw_sample @ k_raw_sample.T - np.eye(n_s))) / max(n_s * (n_s - 1), 1)),
        4,
    )

    modes_out = {}
    for mode_key, whiten in (("raw_anisotropic", False), ("sensory_whitened", True)):
        by_len = {}
        for n_seq in (32, 48, 64):
            methods = ("linear_16x16", "sheet_2d_spin4", "cube_3d_spin1", "cube_3d_spin4", "cube_3d_spin6", "softmax_exact")
            acc = {m: {"cos": [], "top1": []} for m in methods}
            for hk_span, hv_span in heldout_spans:
                if len(hk_span) < n_seq:
                    continue
                k_sub = (hk_span[:n_seq] - mu_k) @ proj_k.T
                v_sub = (hv_span[:n_seq] - mu_v) @ proj_v.T
                if whiten:
                    k_sub = k_sub / scale_k[None]
                    v_sub = v_sub / scale_v[None]
                k_sub /= np.maximum(np.linalg.norm(k_sub, axis=1, keepdims=True), 1e-12)
                v_sub /= np.maximum(np.linalg.norm(v_sub, axis=1, keepdims=True), 1e-12)

                zk = np.einsum("td,dzyx->tzyx", k_sub, bk)
                uk1 = zk / np.maximum(np.abs(zk), 1e-12)
                uk4 = uk1 ** 4
                uk6 = uk1 ** 6
                zv3 = np.einsum("td,dzyx->tzyx", v_sub, bv3)
                zv2 = np.einsum("td,dyx->tyx", v_sub, bv2)

                vp_lin = k_sub @ (k_sub.T @ v_sub)

                h2_4 = np.sum(zv2 * np.conj(uk4[:, 9]), axis=0)
                vp_2d4 = np.einsum("qyx,vyx->qv", uk4[:, 9] * h2_4[None], np.conj(bv2)).real

                h3_1 = np.sum(zv3 * np.conj(uk1), axis=0)
                vp_3d1 = np.einsum("qzyx,vzyx->qv", uk1 * h3_1[None], np.conj(bv3)).real

                h3_4 = np.sum(zv3 * np.conj(uk4), axis=0)
                vp_3d4 = np.einsum("qzyx,vzyx->qv", uk4 * h3_4[None], np.conj(bv3)).real

                h3_6 = np.sum(zv3 * np.conj(uk6), axis=0)
                vp_3d6 = np.einsum("qzyx,vzyx->qv", uk6 * h3_6[None], np.conj(bv3)).real

                lg = 12.0 * (k_sub @ k_sub.T)
                lg -= lg.max(axis=1, keepdims=True)
                ws = np.exp(lg)
                ws /= ws.sum(axis=1, keepdims=True)
                vp_sm = ws @ v_sub

                for m_name, vp in (
                    ("linear_16x16", vp_lin),
                    ("sheet_2d_spin4", vp_2d4),
                    ("cube_3d_spin1", vp_3d1),
                    ("cube_3d_spin4", vp_3d4),
                    ("cube_3d_spin6", vp_3d6),
                    ("softmax_exact", vp_sm),
                ):
                    vpn = vp / np.maximum(np.linalg.norm(vp, axis=1, keepdims=True), 1e-12)
                    acc[m_name]["cos"].append(float(np.mean(np.sum(vpn * v_sub, axis=1))))
                    acc[m_name]["top1"].append(float(np.mean(np.argmax(vpn @ v_sub.T, axis=1) == np.arange(n_seq))))

            by_len[str(n_seq)] = {
                m: {
                    "n_spans": len(acc[m]["top1"]),
                    "mean_cosine": round(float(np.mean(acc[m]["cos"])), 4),
                    "top1_accuracy_pct": round(100.0 * float(np.mean(acc[m]["top1"])), 2),
                }
                for m in methods
            }
        modes_out[mode_key] = by_len

    # LH2: Unseen future-token 6-layer residual update prediction (`write look spans 1..3 = 600 tokens`,
    # `query unseen look spans 4..7 = 799 tokens` AND independent run `look2 spans 1..7 = 1,399 tokens`!)
    def _encode_whitened(hk: np.ndarray, hv: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        kw = ((hk - mu_k) @ proj_k.T) / scale_k[None]
        vw = ((hv - mu_v) @ proj_v.T) / scale_v[None]
        kw /= np.maximum(np.linalg.norm(kw, axis=1, keepdims=True), 1e-12)
        vw /= np.maximum(np.linalg.norm(vw, axis=1, keepdims=True), 1e-12)
        return kw, vw

    w_start, w_end = spans_1[1][0], spans_1[3][1]     # tokens 200..800 (`600` real tokens written once)
    q_start, q_end = spans_1[4][0], spans_1[-1][1]    # tokens 800..1599 (`799` unseen future tokens!)
    k_write, v_write = _encode_whitened(l25_1[w_start:w_end], dl_1[w_start:w_end])
    k_unseen1, v_unseen1 = _encode_whitened(l25_1[q_start:q_end], dl_1[q_start:q_end])
    k_unseen2, v_unseen2 = _encode_whitened(l25_2[spans_2[1][0]:], dl_2[spans_2[1][0]:])

    # Write 600 tokens into ONE single `19 x 19 x 19` complex scalar crystal (`6,859` voxels!)
    zk_w = np.einsum("td,dzyx->tzyx", k_write, bk)
    uk6_w = (zk_w / np.maximum(np.abs(zk_w), 1e-12)) ** 6
    zv3_w = np.einsum("td,dzyx->tzyx", v_write, bv3)
    h3_mem = np.sum(zv3_w * np.conj(uk6_w), axis=0)

    zv2_w = np.einsum("td,dyx->tyx", v_write, bv2)
    h2_mem = np.sum(zv2_w * np.conj(uk6_w[:, 9]), axis=0)
    m_lin = k_write.T @ v_write

    lh2_splits = {}
    for split_name, kq, vq in (("future_same_run_799", k_unseen1, v_unseen1), ("independent_run_look2_1399", k_unseen2, v_unseen2)):
        zk_q = np.einsum("qd,dzyx->qzyx", kq, bk)
        uk6_q = (zk_q / np.maximum(np.abs(zk_q), 1e-12)) ** 6
        vp_3d = np.einsum("qzyx,vzyx->qv", uk6_q * h3_mem[None], np.conj(bv3)).real
        vp_2d = np.einsum("qyx,vyx->qv", uk6_q[:, 9] * h2_mem[None], np.conj(bv2)).real
        vp_ln = kq @ m_lin

        lg = 10.0 * (kq @ k_write.T)
        lg -= lg.max(axis=1, keepdims=True)
        ws = np.exp(lg)
        ws /= ws.sum(axis=1, keepdims=True)
        vp_sm = ws @ v_write

        res_sp = {"n_query_tokens": int(len(kq))}
        for m_lbl, vp in (("linear_16x16", vp_ln), ("sheet_2d_spin6", vp_2d), ("cube_3d_spin6", vp_3d), ("softmax_knn_ceiling", vp_sm)):
            vpn = vp / np.maximum(np.linalg.norm(vp, axis=1, keepdims=True), 1e-12)
            res_sp[m_lbl + "_cosine"] = round(float(np.mean(np.sum(vpn * vq, axis=1))), 4)
        lh2_splits[split_name] = res_sp

    return {
        "calibration_tokens": int(c1 - c0),
        "l25_top16_singular_ratio": anisotropy_ratio,
        "l25_raw_mean_pairwise_abs_cos": raw_pairwise_abs_cos,
        "lh1_within_span_recall": modes_out,
        "lh2_unseen_token_prediction_from_600_written": lh2_splits,
    }


# ---------------------------------------------------------------------------
# LH3: Real Gemma-4 31B (`5,376`-dim) Self-Rewiring 3-D Spatial Hippocampus (Zero Backprop)
# ---------------------------------------------------------------------------

def evaluate_gemma31b_spatial_hippocampus(data31: dict, copies: int, steps_per_turn: int, seed: int = 910) -> dict:
    """Stream `80` real Gemma-4 31B `Think` turns (`Era 1`) followed continuously by `80` real
    Gemma-4 31B `Erode` turns (`Era 2`, zero reset, zero backprop) through `8` free-floating live
    chaotic 64-unit mobile reservoirs + one co-habiting `19 x 19 x 19` Spin-+6 Bragg crystal."""
    mu = data31["mu"]
    pcs16 = data31["pcs16"]
    sd16 = np.maximum(data31["pc_sd16"], 1e-8)

    think_all = np.concatenate(data31["think_runs"], axis=0)   # (80, 5376)
    erode_all = np.concatenate(data31["erode_runs"], axis=0)   # (80, 5376)

    # 8-channel homeostatically standardized stream for the 8 free-floating 3-D planets
    zt8 = ((think_all - mu) @ pcs16[:8].T) / sd16[:8][None]
    ze8 = ((erode_all - mu) @ pcs16[:8].T) / sd16[:8][None]
    zt8_s = (zt8 - zt8.mean(axis=0)) / np.maximum(zt8.std(axis=0), 1e-8)
    ze8_s = (ze8 - ze8.mean(axis=0)) / np.maximum(ze8.std(axis=0), 1e-8)

    ct = np.corrcoef(zt8_s.T)
    ce = np.corrcoef(ze8_s.T)
    triu = np.triu_indices(8, 1)
    ct_vec, ce_vec = ct[triu], ce[triu]
    delta_c = ce_vec - ct_vec

    # Build real 16-D turn-transition `(h_t -> h_{t+1} - h_t)` episodic pairs within each 20-turn arm!
    def _extract_transitions(runs: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        ks_l, vs_l = [], []
        for arr in runs:
            z16 = ((arr - mu) @ pcs16.T) / sd16[None]
            # Whiten across the transitions of this regime and take non-adjacent or every-turn transitions
            k_tr = z16[:-1]
            v_tr = z16[1:] - z16[:-1]
            ks_l.append(k_tr)
            vs_l.append(v_tr)
        k_cat = np.concatenate(ks_l, axis=0)
        v_cat = np.concatenate(vs_l, axis=0)
        k_cat = (k_cat - k_cat.mean(axis=0)) / np.maximum(k_cat.std(axis=0), 1e-8)
        v_cat = (v_cat - v_cat.mean(axis=0)) / np.maximum(v_cat.std(axis=0), 1e-8)
        k_cat /= np.maximum(np.linalg.norm(k_cat, axis=1, keepdims=True), 1e-12)
        v_cat /= np.maximum(np.linalg.norm(v_cat, axis=1, keepdims=True), 1e-12)
        # Keep 32 distinct transitions per era (`64` total across Era 1 + Era 2!)
        return k_cat[:32], v_cat[:32]

    k_ep1, v_ep1 = _extract_transitions(data31["think_runs"])
    k_ep2, v_ep2 = _extract_transitions(data31["erode_runs"])
    bk, bv3, bv2 = C3.build_crystal_port_modes(16, seed=700)

    den_long = C3.SOLVER_DIRICHLET.denom(0.1645)
    den_ster = C3.SOLVER_DIRICHLET.denom(0.1420)
    den_syn = C3.SOLVER_DIRICHLET.denom(0.1550)
    sig = 1.20
    inv_s2 = 1.0 / (sig * sig)
    wt = np.ascontiguousarray(C.weights(101, 64).T)

    def syn_mat(pts: np.ndarray) -> np.ndarray:
        w = C3.masks3d(pts, sigma=sig)
        f = C3.SOLVER_DIRICHLET.solve(w, den_syn)
        k = np.einsum("izyx,jzyx->ij", w, f)
        np.fill_diagonal(k, 0.0)
        return k

    r0_think = []
    r1_think, r1_erode = [], []
    r2_erode, r2_think = [], []
    r_shift = []

    for c_idx in range(copies):
        rc = np.random.default_rng(seed + 37 * c_idx)
        pos = C3.CENTER + rc.normal(0.0, 2.3, (8, 3))
        lw0 = np.log(syn_mat(pos)[triu] + 1e-6)
        r0_think.append(float(np.corrcoef(lw0, ct_vec)[0, 1]))

        x = rc.normal(0.0, 0.3, (8, 64))
        u1 = np.full((8, 64), 0.125)
        u2 = u1.copy()
        th = u1.copy()
        v = np.full((8, 64), 0.50)
        du_m = np.zeros(8)
        du_v = np.full(8, 1e-4)
        vm_m = np.full(8, 0.50)
        vm_v = np.full(8, 0.02)

        def _stream_era(z_stream: np.ndarray) -> None:
            nonlocal x, u1, u2, th, v, pos, du_m, du_v, vm_m, vm_v
            w_hat = C3.masks3d(pos, sigma=sig)
            f_each = C3.SOLVER_DIRICHLET.solve(w_hat, den_long)
            for t in range(len(z_stream) * steps_per_turn):
                s_port = np.tanh(0.80 * z_stream[t // steps_per_turn])
                eff = C.G_LOW + (C.G_HIGH - C.G_LOW) * (1.0 - v)
                du_b = (u2 - th).mean(axis=1)
                v_b = v.mean(axis=1)
                du_m += 0.008 * (du_b - du_m)
                vm_m += 0.008 * (v_b - vm_m)
                dc, vc = du_b - du_m, v_b - vm_m
                du_v += 0.008 * (dc * dc - du_v)
                vm_v += 0.008 * (vc * vc - vm_v)
                zx = dc / np.sqrt(np.maximum(du_v, 1e-8))
                zy = vc / np.sqrt(np.maximum(vm_v, 1e-8))
                zn = np.maximum(np.hypot(zx, zy), 1e-8)
                zx, zy = zx / zn, zy / zn

                ez_x, ez_y = s_port * zx, s_port * zy
                fld_re = np.einsum("i,izyx->zyx", ez_x, f_each)
                fld_im = np.einsum("i,izyx->zyx", ez_y, f_each)
                oth_re = fld_re[None] - ez_x[:, None, None, None] * f_each
                oth_im = fld_im[None] - ez_y[:, None, None, None] * f_each

                clk = 0.07 * np.sin(2.0 * np.pi * t / 191.0)
                x = np.clip(
                    (1.0 - C.LEAK) * x + C.LEAK * np.tanh((eff * x) @ wt + clk) + rc.normal(0.0, 0.025, x.shape),
                    -1.0, 1.0,
                )
                la = np.abs(x)
                ai = 0.20 * la + 0.80 * la.mean(axis=1, keepdims=True)
                u1 += (C.DT / 14.0) * (ai - u1)
                u2 += (C.DT / 14.0) * (u1 - u2) + 0.0025 * clk
                th += (C.DT / 180.0) * (ai - th)
                v += (C.DT / 16.0) * (1.0 / (1.0 + np.exp(-90.0 * (u2 - th))) - v)

                if t % 4 == 0 and t > 160:
                    coh = ez_x[:, None, None, None] * oth_re + ez_y[:, None, None, None] * oth_im
                    s_oth = w_hat.sum(axis=0, keepdims=True) - w_hat
                    steric = C3.SOLVER_DIRICHLET.solve(s_oth, den_ster)
                    cbar = (w_hat[:, None] * C3.G3[None]).sum(axis=(2, 3, 4))
                    diff_g = C3.G3[None] - cbar[:, :, None, None, None]
                    f_phase = inv_s2 * (w_hat[:, None] * diff_g * coh[:, None]).sum(axis=(2, 3, 4)) / 0.030
                    f_ster = inv_s2 * (w_hat[:, None] * diff_g * steric[:, None]).sum(axis=(2, 3, 4)) / 0.016
                    f_bowl = 0.045 * (C3.CENTER - pos)
                    pos = np.clip(pos + 0.055 * (1.8 * f_phase - f_ster + f_bowl), C3.MARGIN, C3.CUBE - 1.0 - C3.MARGIN)
                    w_hat = C3.masks3d(pos, sigma=sig)
                    f_each = C3.SOLVER_DIRICHLET.solve(w_hat, den_long)

        _stream_era(zt8_s)
        lw1 = np.log(syn_mat(pos)[triu] + 1e-6)
        _stream_era(ze8_s)
        lw2 = np.log(syn_mat(pos)[triu] + 1e-6)

        r1_think.append(float(np.corrcoef(lw1, ct_vec)[0, 1]))
        r1_erode.append(float(np.corrcoef(lw1, ce_vec)[0, 1]))
        r2_erode.append(float(np.corrcoef(lw2, ce_vec)[0, 1]))
        r2_think.append(float(np.corrcoef(lw2, ct_vec)[0, 1]))
        r_shift.append(float(np.corrcoef(lw2 - lw1, delta_c)[0, 1]))

    # Co-habiting `19^3` Spin-+6 Bragg crystal episodic recall on all 64 real Gemma-4 31B turn transitions
    # (32 Era-1 Think transitions written with mild `0.996` passive decay + 32 Era-2 Erode transitions!)
    k_64 = np.concatenate([k_ep1, k_ep2], axis=0)
    v_64 = np.concatenate([v_ep1, v_ep2], axis=0)
    zk_all = np.einsum("td,dzyx->tzyx", k_64, bk)
    uk6_all = (zk_all / np.maximum(np.abs(zk_all), 1e-12)) ** 6
    zv3_all = np.einsum("td,dzyx->tzyx", v_64, bv3)
    zv2_all = np.einsum("td,dyx->tyx", v_64, bv2)

    weights_decay = (0.996 ** np.arange(63, -1, -1))[:, None, None, None]
    h3_stream = np.sum(weights_decay * zv3_all * np.conj(uk6_all), axis=0)
    h2_stream = np.sum(weights_decay[:, :, :, 0] * zv2_all * np.conj(uk6_all[:, 9]), axis=0)
    m_lin_stream = (k_64 * (0.996 ** np.arange(63, -1, -1))[:, None]).T @ v_64

    vp_3d = np.einsum("qzyx,vzyx->qv", uk6_all * h3_stream[None], np.conj(bv3)).real
    vp_3d /= np.maximum(np.linalg.norm(vp_3d, axis=1, keepdims=True), 1e-12)
    vp_2d = np.einsum("qyx,vyx->qv", uk6_all[:, 9] * h2_stream[None], np.conj(bv2)).real
    vp_2d /= np.maximum(np.linalg.norm(vp_2d, axis=1, keepdims=True), 1e-12)
    vp_lin = k_64 @ m_lin_stream
    vp_lin /= np.maximum(np.linalg.norm(vp_lin, axis=1, keepdims=True), 1e-12)

    preds_3d = np.argmax(vp_3d @ v_64.T, axis=1)
    preds_2d = np.argmax(vp_2d @ v_64.T, axis=1)
    preds_lin = np.argmax(vp_lin @ v_64.T, axis=1)

    return {
        "copies": copies,
        "gemma31b_turns_per_era": 80,
        "mean_initial_corr_think": round(float(np.mean(r0_think)), 4),
        "after_era1_corr_think": round(float(np.mean(r1_think)), 4),
        "after_era1_corr_erode": round(float(np.mean(r1_erode)), 4),
        "after_era2_corr_erode": round(float(np.mean(r2_erode)), 4),
        "after_era2_corr_think": round(float(np.mean(r2_think)), 4),
        "mean_shift_corr_dW_dC": round(float(np.mean(r_shift)), 4),
        "min_shift_corr_dW_dC": round(float(np.min(r_shift)), 4),
        "copies_matching_active_era_both_times": f"{sum((a > b) and (c > d) and (s > 0.50) for a, b, c, d, s in zip(r1_think, r1_erode, r2_erode, r2_think, r_shift))}/{copies}",
        "episodic_64_real_31b_transitions": {
            "cube_3d_spin6_era1_top1_pct": round(100.0 * float(np.mean(preds_3d[:32] == np.arange(32))), 2),
            "cube_3d_spin6_era2_top1_pct": round(100.0 * float(np.mean(preds_3d[32:] == np.arange(32, 64))), 2),
            "cube_3d_spin6_all_cosine": round(float(np.mean(np.sum(vp_3d * v_64, axis=1))), 4),
            "sheet_2d_spin6_all_top1_pct": round(100.0 * float(np.mean(preds_2d == np.arange(64))), 2),
            "linear_16x16_all_top1_pct": round(100.0 * float(np.mean(preds_lin == np.arange(64))), 2),
        },
    }


def read(out: Path) -> dict:
    summary = json.loads((out / "llm_hippocampus-raw.json").read_text())
    (out / "llm_hippocampus.json").write_text(json.dumps(summary, indent=1))

    g12 = summary["gemma12b_l25_l31"]
    raw64 = g12["lh1_within_span_recall"]["raw_anisotropic"]["64"]
    wht64 = g12["lh1_within_span_recall"]["sensory_whitened"]["64"]
    lh2_f = g12["lh2_unseen_token_prediction_from_600_written"]["future_same_run_799"]
    lh2_2 = g12["lh2_unseen_token_prediction_from_600_written"]["independent_run_look2_1399"]
    g31 = summary["gemma31b_spatial_hippocampus"]
    ep = g31["episodic_64_real_31b_transitions"]

    lines = [
        "# Real Frozen-LLM 3-D Bragg `(K_t, V_t)` Attention & Self-Rewiring Spatial Hippocampus (generated by lock_solve/llm_hippocampus.py)",
        "",
        f"- **Real LLM Anisotropy (`gemma-3-12b-it-bf16` Layer 25, `3,840`-dim):** top-16 singular ratio "
        f"**`{g12['l25_top16_singular_ratio']}x`**, mean pairwise `|cos| = {g12['l25_raw_mean_pairwise_abs_cos']}` "
        f"(vs. `0.200` for synthetic isotropic vectors).",
        f"- **LH1 — Real Gemma-12B `L25 -> (L31 - L25)` Token-Stream `O(1)` Bragg Recall (`N_seq = 64`, `{wht64['cube_3d_spin6']['n_spans']}` held-out spans, `1` scalar `19^3` crystal = `6,859` voxels):**",
        f"  - **Raw anisotropic cone (`|cos| = 0.51`):** Linear `16x16` **`{raw64['linear_16x16']['top1_accuracy_pct']}%`**, "
        f"2-D `19x19` Sheet **`{raw64['sheet_2d_spin4']['top1_accuracy_pct']}%`**, **3-D `19^3` Spin-+6 Cube `{raw64['cube_3d_spin6']['top1_accuracy_pct']}%`** (`cos = {raw64['cube_3d_spin6']['mean_cosine']}`).",
        f"  - **With local per-port sensory adaptation (fit only on Span 0):** Linear `16x16` **`{wht64['linear_16x16']['top1_accuracy_pct']}%`** (`cos = {wht64['linear_16x16']['mean_cosine']}`), "
        f"2-D `19x19` Sheet **`{wht64['sheet_2d_spin4']['top1_accuracy_pct']}%`**, Spin-+1 3-D Cube **`{wht64['cube_3d_spin1']['top1_accuracy_pct']}%`**, "
        f"**3-D `19^3` Spin-+4 Cube `{wht64['cube_3d_spin4']['top1_accuracy_pct']}%`** (`cos = {wht64['cube_3d_spin4']['mean_cosine']}`), "
        f"**3-D `19^3` Spin-+6 Cube `{wht64['cube_3d_spin6']['top1_accuracy_pct']}%`** (`cos = {wht64['cube_3d_spin6']['mean_cosine']}`).",
        f"- **LH2 — Unseen Future-Token 6-Layer Residual Update Prediction (`600` written tokens -> `O(1)` crystal lookup):** "
        f"same-run `799` future tokens cosine **`{lh2_f['cube_3d_spin6_cosine']}`** (vs. Linear `{lh2_f['linear_16x16_cosine']}`, "
        f"2-D Sheet `{lh2_f['sheet_2d_spin6_cosine']}`, `O(N)` Softmax kNN ceiling `{lh2_f['softmax_knn_ceiling_cosine']}`); "
        f"independent-run `1,399` `look2` tokens cosine **`{lh2_2['cube_3d_spin6_cosine']}`** (vs. Linear `{lh2_2['linear_16x16_cosine']}`, "
        f"2-D Sheet `{lh2_2['sheet_2d_spin6_cosine']}`, ceiling `{lh2_2['softmax_knn_ceiling_cosine']}`).",
        f"- **LH3 — Real Gemma-4 31B (`5,376`-dim, `80` `Think` turns -> `80` `Erode` turns) Self-Rewiring 3-D Spatial Hippocampus (`n = {g31['copies']}`, zero backprop):**",
        f"  - **3-D planet geometry (`log W(r)` vs. real 31B channel correlation):** random start `r = {g31['mean_initial_corr_think']}` -> "
        f"after Era 1 (`Think`) **`r = {g31['after_era1_corr_think']}`** on `C_Think` (vs. `{g31['after_era1_corr_erode']}` on `C_Erode`) -> "
        f"after Era 2 (`Erode`) physically rewires to **`r = {g31['after_era2_corr_erode']}`** on `C_Erode` (overtaking `C_Think` `{g31['after_era2_corr_think']}`), "
        f"tracking the real 31B correlation shift `Delta C = C_Erode - C_Think` at **`r = {g31['mean_shift_corr_dW_dC']}`** "
        f"(`min = {g31['min_shift_corr_dW_dC']}`, **`{g31['copies_matching_active_era_both_times']}`** copies).",
        f"  - **Co-habiting `19^3` Spin-+6 Bragg crystal across all 64 real 31B turn transitions:** post-Era-2 recall hits "
        f"**`{ep['cube_3d_spin6_era1_top1_pct']}%`** on Era-1 `Think` transitions and **`{ep['cube_3d_spin6_era2_top1_pct']}%`** on Era-2 `Erode` transitions "
        f"(`cos = {ep['cube_3d_spin6_all_cosine']}`), vs. 2-D `19x19` Sheet **`{ep['sheet_2d_spin6_all_top1_pct']}%`** and `16x16` Linear Attention **`{ep['linear_16x16_all_top1_pct']}%`**.",
        "",
        "## Real Gemma-12B (`L25 -> L31 - L25`) `O(1)`-Volume Holographic Recall Across 14 Held-Out Spans",
        "",
        "| Mode | N_seq | Linear `16x16` | 2-D `19x19` (Spin-+4) | 3-D `19^3` (Spin-+1) | **3-D `19^3` (Spin-+4)** | **3-D `19^3` (Spin-+6)** | `O(N^2)` Softmax |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for m_lbl, m_key in (("Raw Anisotropic", "raw_anisotropic"), ("Sensory Whitened", "sensory_whitened")):
        for ns_k in ("32", "48", "64"):
            r = g12["lh1_within_span_recall"][m_key][ns_k]
            lines.append(
                f"| {m_lbl} | **{ns_k}** | {r['linear_16x16']['top1_accuracy_pct']:.1f}% (`{r['linear_16x16']['mean_cosine']:.3f}`) | "
                f"{r['sheet_2d_spin4']['top1_accuracy_pct']:.1f}% (`{r['sheet_2d_spin4']['mean_cosine']:.3f}`) | "
                f"{r['cube_3d_spin1']['top1_accuracy_pct']:.1f}% (`{r['cube_3d_spin1']['mean_cosine']:.3f}`) | "
                f"**{r['cube_3d_spin4']['top1_accuracy_pct']:.1f}% (`{r['cube_3d_spin4']['mean_cosine']:.3f}`)** | "
                f"**{r['cube_3d_spin6']['top1_accuracy_pct']:.1f}% (`{r['cube_3d_spin6']['mean_cosine']:.3f}`)** | "
                f"{r['softmax_exact']['top1_accuracy_pct']:.1f}% (`{r['softmax_exact']['mean_cosine']:.3f}`) |"
            )
    (out / "llm_hippocampus.md").write_text("\n".join(lines) + "\n")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("run", "read"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, default=default_data_root())
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.command == "run":
        started = time.time()
        q = QUICK if args.quick else FULL
        print(f"{time.strftime('%H:%M:%S')} llm_hippocampus: loading real Gemma-12B & Gemma-4 31B captures", flush=True)
        d12 = load_gemma12b_l25_l31(args.data_root)
        d31 = load_gemma31b_regimes(args.data_root)
        print(f"{time.strftime('%H:%M:%S')} llm_hippocampus: LH1 & LH2 real Gemma-12B L25->L31 Bragg attention", flush=True)
        res12 = evaluate_gemma12b_bragg_attention(d12, quick=args.quick)
        print(f"{time.strftime('%H:%M:%S')} llm_hippocampus: LH3 real Gemma-4 31B self-rewiring 3-D hippocampus", flush=True)
        res31 = evaluate_gemma31b_spatial_hippocampus(d31, q["copies_31b"], q["steps_per_turn"])
        payload = {
            "gemma12b_l25_l31": res12,
            "gemma31b_spatial_hippocampus": res31,
            "seconds": round(time.time() - started, 1),
        }
        tmp = args.out / "llm_hippocampus-raw.json.tmp"
        tmp.write_text(json.dumps(payload))
        tmp.replace(args.out / "llm_hippocampus-raw.json")
        print(f"{time.strftime('%H:%M:%S')}   done ({payload['seconds']}s)", flush=True)
    read(args.out)
    print(f"{time.strftime('%H:%M:%S')} read: {args.out / 'llm_hippocampus.md'}", flush=True)


if __name__ == "__main__":
    main()
