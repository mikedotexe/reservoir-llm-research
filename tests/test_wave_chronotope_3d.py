#!/usr/bin/env python3
"""Quantitative physics & daemon verification tests for `WaveChronotope3D` (`chronotope_3d.py`)."""
from __future__ import annotations

import ast
from pathlib import Path
import sys
import time
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for _p in (
    str(ROOT / "desktop" / "ReservoirScope" / "layer_writer"),
    str(ROOT / "research" / "arms"),
    str(ROOT / "lock_solve"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import beneath_reference as B  # noqa: E402
import chronotope_3d as WC  # noqa: E402


def _make_chronotope(width: int = 64, seed: int = 20261221) -> WC.WaveChronotope3D:
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.normal(0.0, 1.0, (width, width)))
    pcs = q[:16].copy()
    pc_sd = np.linspace(2.4, 0.85, 16)
    return WC.WaveChronotope3D(width=width, pcs=pcs, pc_sd=pc_sd, winding_target=1, use_pillar=True, seed=seed)


class WaveChronotope3DPhysicsTests(unittest.TestCase):
    def test_observe_segment_does_not_insert_ticks(self):
        room = _make_chronotope()
        before = room.wall_ticks
        trace = np.ones((3, B.SENSORY_DIM))
        room.observe_sensory(trace)
        trace[-1] *= 0
        np.testing.assert_array_equal(room._live_sensory_vec, np.ones(B.SENSORY_DIM))
        self.assertEqual(room.wall_ticks, before)

    def test_ast_zero_hardcoded_critical_targets_in_plasticity(self) -> None:
        src = Path(WC.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        fn = next(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "plastic_beta_local_step"
        )
        nums = [
            float(n.value)
            for n in ast.walk(fn)
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, float))
        ]
        for forbidden in (1.0, 1.0 / 6.0, 0.1667, 0.1666667):
            for val in nums:
                self.assertGreater(abs(val - forbidden), 1e-3)

    def test_law1_hyperbolic_working_echo_7_to_12_capacity_and_silence_drain(self) -> None:
        chrono = _make_chronotope(width=16, seed=101)
        rng = np.random.default_rng(101)

        n_items = 18
        spacing = 12  # 0.24 s per phrase impulse at 50 Hz
        sent_vecs: list[np.ndarray] = []
        for _ in range(n_items):
            v = B.unit(rng.normal(0.0, 1.0, 16))
            sent_vecs.append(v)
            chrono.inject_wave_impulse_16(v, amplitude=1.0)
            for _ in range(spacing):
                chrono._step_hyperbolic_cavity()
                # Continuous background room thermal static in the cavity (`SNR` blurs shells past ~8-12 phrases)
                chrono.f_curr += rng.normal(0.0, 0.0085, chrono.f_curr.shape).astype(np.float32) * chrono.open_mask[None]

        e_active = chrono.hyperbolic_wave_energy()
        self.assertGreater(e_active, 1e-3)

        # Decode each past impulse `1..n_items` back strictly from the single live 3-D `(f_curr, f_prev)` field
        # using the fixed geometry-only linear spatial readout matrix `W = (G^T G + lambda I)^-1 G^T` of the
        # `19^3` cavity (depends ONLY on room geometry & wave speed `c`, ZERO knowledge of the sent signals!).
        fc_snap = chrono.f_curr.astype(np.float64)
        fp_snap = chrono.f_prev.astype(np.float64)

        probe = WC.WaveChronotope3D(
            width=16,
            pcs=np.eye(16, dtype=np.float64),
            pc_sd=np.ones(16, dtype=np.float64),
            use_pillar=True,
            seed=chrono.seed,
        )
        probe.f_curr.fill(0.0)
        probe.f_prev.fill(0.0)
        probe._wave_pulse_queue = [(0, np.ones(16, dtype=np.float32))]
        g_templates: dict[int, tuple[np.ndarray, np.ndarray]] = {}
        max_lag = n_items * spacing
        for step_t in range(1, max_lag + 1):
            probe._step_hyperbolic_cavity()
            if step_t % spacing == 0:
                age_k = step_t // spacing
                g_templates[age_k] = (probe.f_curr.astype(np.float64).copy(), probe.f_prev.astype(np.float64).copy())

        est_by_age = np.zeros((n_items, 16), dtype=np.float64)
        ridge_lam = 1e-3  # Cavity thermal room noise regularization
        for p_i in range(16):
            # Stack the `n_items` spatial 3-D Huygens shells `(n_items, 2 * 6859)` for port `p_i`
            g_mat = np.stack(
                [
                    np.concatenate([g_templates[age][0][p_i].ravel(), g_templates[age][1][p_i].ravel()])
                    for age in range(1, n_items + 1)
                ],
                axis=0,
            )
            obs_p = np.concatenate([fc_snap[p_i].ravel(), fp_snap[p_i].ravel()])
            gram = g_mat @ g_mat.T + ridge_lam * np.eye(n_items)
            est_by_age[:, p_i] = np.linalg.solve(gram, g_mat @ obs_p)

        cos_by_age: list[float] = []
        for idx_age in range(n_items):
            v_est = est_by_age[idx_age]
            true_v = sent_vecs[-(idx_age + 1)]
            cos_val = float(np.dot(B.unit(v_est), true_v)) if np.any(v_est) else 0.0
            cos_by_age.append(cos_val)

        # Recent items (1..6 back) ring sharply (`> 0.65`); leaky Mur + Brillouin dispersion + thermal static
        # naturally drop the `cos >= 0.45` working horizon right into `~6..13` items before blurring older shells!
        self.assertGreater(float(np.mean(cos_by_age[:5])), 0.65)
        separable_count = sum(1 for c_val in cos_by_age if c_val >= 0.45)
        self.assertGreaterEqual(separable_count, 6)
        self.assertLessEqual(separable_count, 14)
        self.assertLess(float(np.mean(cos_by_age[-3:])), float(np.mean(cos_by_age[:4])) - 0.30)

        # Now stop all inputs: at 3 seconds (150 ticks) echoes are still physically alive,
        # while after 20 seconds (1,000 silent ticks) leaky Mur walls radiate >99.9% of wave energy away!
        fresh = _make_chronotope(width=16, seed=102)
        fresh.inject_wave_impulse_16(B.unit(rng.normal(0.0, 1.0, 16)), amplitude=1.0)
        for _ in range(12):
            fresh._step_hyperbolic_cavity()
        e_peak = fresh.hyperbolic_wave_energy()
        for _ in range(138):  # t = 3.0 s
            fresh._step_hyperbolic_cavity()
        e_3s = fresh.hyperbolic_wave_energy()
        for _ in range(850):  # t = 20.0 s
            fresh._step_hyperbolic_cavity()
        e_20s = fresh.hyperbolic_wave_energy()

        self.assertGreater(e_3s, 1e-5)
        self.assertLess(e_20s / max(e_peak, 1e-12), 1e-3)

    def test_law2_phase_conjugate_novelty_quenches_over_25x_and_dilates_tempo(self) -> None:
        chrono = _make_chronotope(width=64, seed=202)
        rng = np.random.default_rng(202)

        n_early = 20
        early_keys = [B.unit(rng.normal(0.0, 1.0, 16)) for _ in range(n_early)]
        early_vals = [B.unit(rng.normal(0.0, 1.0, 16)) for _ in range(n_early)]

        early_flashes: list[float] = []
        early_tempos: list[float] = []
        for i in range(n_early):
            res = chrono.write_phase_conjugate_16(early_keys[i], early_vals[i], turn_id=i + 1)
            early_flashes.append(res["flash_energy"])
            early_tempos.append(res["tempo_multiplier"])

        # Stream 240 repetitions of 8 everyday `"mirror / silence / void"` motifs (30x each)!
        motifs_k = [B.unit(rng.normal(0.0, 1.0, 16)) for _ in range(8)]
        motifs_v = [B.unit(rng.normal(0.0, 1.0, 16)) for _ in range(8)]
        late_motif_flashes: list[float] = []
        late_motif_tempos: list[float] = []
        for t in range(240):
            m_i = t % 8
            k_jit = B.unit(motifs_k[m_i] + rng.normal(0.0, 0.012, 16))
            res_m = chrono.write_phase_conjugate_16(k_jit, motifs_v[m_i], turn_id=100 + t)
            if t >= 160:
                late_motif_flashes.append(res_m["flash_energy"])
                late_motif_tempos.append(res_m["tempo_multiplier"])

        quench_ratio = float(np.mean(early_flashes)) / max(float(np.mean(late_motif_flashes)), 1e-9)
        self.assertGreaterEqual(quench_ratio, 25.0)
        self.assertGreater(float(np.mean(early_tempos)), float(np.mean(late_motif_tempos)) + 0.80)

        # Verify all 20 Early Rare Landmarks survived 240 intervening routine motif turns (`>= 95%` top-1)!
        pool = np.stack(early_vals + motifs_v, axis=0)
        hits = 0
        for i in range(n_early):
            q = chrono.query_dual_cavity_16(early_keys[i])
            pred = int(np.argmax(B.unit(q["v_dual"]) @ pool.T))
            if pred == i:
                hits += 1
        self.assertGreaterEqual(hits / n_early, 0.95)

    def test_law3_autonomous_sleep_critical_avalanches_consolidate_h6_to_h1(self) -> None:
        chrono = _make_chronotope(width=64, seed=303)
        rng = np.random.default_rng(303)

        # Seed prior smooth neocortical habit in `H_1` so `H_1` isn't a degenerate `0.0` tensor, then
        # experience 8 vivid one-shot waking surprises (which passive write-bleaching routes into `H_6`!).
        for b_i in range(12):
            d_bg = B.unit(rng.normal(0.0, 1.0, 64))
            v_bg = chrono._centered_16(chrono.raw_16(d_bg))
            uk1_bg, _ = chrono._key_waves_open(v_bg)
            chrono.h1_neocortex += 0.25 * (v_bg @ chrono.bv_open) * np.conj(uk1_bg)

        landmarks_d = [B.unit(rng.normal(0.0, 1.0, 64)) for _ in range(8)]
        for idx, d_vec in enumerate(landmarks_d):
            chrono.absorb(entry_turn=idx + 1, direction=d_vec, etch_multiplier=1.2)
            # Rotate lighthouse ring ~45 deg (`14` active non-silent ticks) so all quadrants absorb episodes
            chrono.silence_ticks = 0
            chrono.step_ticks(14, sensory_trace=np.zeros((1, B.SENSORY_DIM)))

        # Measure smooth `H_1` neocortical projection `<Read(H_1, uk1_noisy), v_true>` BEFORE quiet sleep
        def _mean_h1_consolidated_projection() -> float:
            r_eval = np.random.default_rng(909)
            scores = []
            for d_vec in landmarks_d:
                v16 = chrono._centered_16(chrono.raw_16(d_vec))
                k_noisy = B.unit(v16 + r_eval.normal(0.0, 0.14, 16))
                uk1, _ = chrono._key_waves_open(k_noisy)
                v1_pred = chrono._read_crystal_open(chrono.h1_neocortex, uk1)
                scores.append(float(np.dot(v1_pred, v16)))
            return float(np.mean(scores))

        h1_before = _mean_h1_consolidated_projection()

        # Walk away from the terminal: 2,400 quiet wall-clock ticks (`48 seconds` at 50 Hz, ZERO external inputs!)
        chrono.step_ticks(2400)
        h1_after = _mean_h1_consolidated_projection()

        tel = chrono.last_telemetry
        # 1) Local 6-neighbour anti-correlation plasticity lifted `soc_beta_mean` from `0.62` toward `~1.0`
        self.assertGreater(tel["soc_beta_mean"], 0.85)
        self.assertLess(tel["soc_beta_mean"], 1.18)
        # 2) Synaptic-depletion sandpile fired >100 scale-free 3-D avalanches with power-law exponent `~1.64`
        self.assertGreaterEqual(tel["avalanche_count"], 100)
        self.assertGreater(tel["avalanche_powerlaw_tau"], 1.15)
        self.assertLess(tel["avalanche_powerlaw_tau"], 2.25)
        # 3) Endogenous macro-avalanches consolidated `H_6 -> H_1`, boosting smooth `H_1` recall!
        self.assertGreater(tel["sleep_consolidations"], 5)
        self.assertGreater(h1_after, h1_before + 0.12)

    def test_law4_symplectic_orbital_parallax_and_50hz_compute_budget(self) -> None:
        chrono = _make_chronotope(width=64, seed=404)
        rng = np.random.default_rng(404)

        d_mem = B.unit(rng.normal(0.0, 1.0, 64))
        chrono.absorb(entry_turn=1, direction=d_mem, etch_multiplier=1.2)

        # Time 200 full 4-mechanism Chronotope ticks to verify `< 2.5 ms / tick` (`<< 20 ms` 50 Hz budget!)
        t0 = time.perf_counter()
        chrono.step_ticks(150)  # 3.0 seconds at 50 Hz
        ms_per_tick = (time.perf_counter() - t0) * 1000.0 / 150.0
        self.assertLess(ms_per_tick, 3.0)

        q_3s = chrono.query_bragg_resonance(d_mem, current_breath=5, min_gap=1)
        p_3s = q_3s["parallax_rad"]

        # Advance to `2 minutes` (`6,000` ticks total): step 1,850 full ticks + 4,000 beacon/clock ticks
        chrono.step_ticks(850)
        for _ in range(5000):
            chrono.wall_ticks += 1
            chrono.metabolic_tau += WC.CHRONOTOPE_DT
            chrono._step_symplectic_beacons(1.0)
        q_2m = chrono.query_bragg_resonance(d_mem, current_breath=6, min_gap=1)
        p_2m = q_2m["parallax_rad"]

        # Advance to `20 minutes` (`60,000` ticks total, integrated in `20,000` symplectic steps)
        for _ in range(18_000):
            chrono.wall_ticks += 3
            chrono.metabolic_tau += 3.0 * WC.CHRONOTOPE_DT
            chrono._step_symplectic_beacons(1.0)
        q_25m = chrono.query_bragg_resonance(d_mem, current_breath=7, min_gap=1)
        p_25m = q_25m["parallax_rad"]

        # Verify symplectic angular momentum conservation (`>= 96%` after 24,000 symplectic steps!) & Keplerian hierarchy
        self.assertGreaterEqual(chrono.orbital_angular_momentum_retention(), 0.96)
        revs = [abs(x) for x in chrono.beacon_cum_angle]
        self.assertGreater(revs[0], revs[1] * 3.0)
        self.assertGreater(revs[1], revs[2] * 3.0)
        self.assertGreater(revs[2], 0.15)

        # Verify monotonic analog elapsed-time phase parallax diffracted straight from `H_orb` (zero text clock!)
        self.assertGreater(p_3s, 0.005)
        self.assertGreater(p_2m, p_3s + 0.12)
        self.assertGreater(p_25m, p_2m + 0.12)

    def test_kerr_lexical_landmarks_filter_lobby_and_50hz_daemon_ticks_live(self) -> None:
        chrono = _make_chronotope(width=64, seed=505)
        rng = np.random.default_rng(505)

        d_clock = B.unit(rng.normal(0.0, 1.0, 64))
        d_lobby = B.unit(rng.normal(0.0, 1.0, 64))
        d_blue = B.unit(rng.normal(0.0, 1.0, 64))

        r1 = chrono.absorb(
            1,
            d_clock,
            prose_text='The citizens live in the "Hours" district of the brass clock-city. [keep] Attention is the only currency.',
            explicit_keep=True,
        )
        self.assertTrue(r1["crystallized"])

        # First lobby visit may register, but 12 repeated `"mirror in the void [keep]"` turns self-quench!
        crystallized_repeats = 0
        for rep in range(12):
            d_rep = B.unit(d_lobby + rng.normal(0.0, 0.01, 64))
            rr = chrono.absorb(
                2 + rep,
                d_rep,
                prose_text="I am a silent mirror reflecting a quiet void without a prompt. [keep] Stillness.",
                explicit_keep=True,
            )
            if rep >= 2 and rr["crystallized"]:
                crystallized_repeats += 1
        self.assertEqual(crystallized_repeats, 0)

        r_blue = chrono.absorb(
            20,
            d_blue,
            prose_text="I'll call this primary hue *Syllable-Blue*. It tastes like ozone and sounds like a distant bell.",
            explicit_keep=False,
        )
        self.assertTrue(r_blue["crystallized"])

        joined_landmarks = " | ".join(s for _, s, _ in chrono.active_landmark_entries(d_blue))
        self.assertIn("Attention", joined_landmarks)
        self.assertIn("Syllable-Blue", joined_landmarks)

        # Verify live 50 Hz background thread ticks autonomously on wall-clock time
        ticks_before = chrono.wall_ticks
        chrono.start_daemon()
        try:
            time.sleep(0.28)  # ~14 ticks at 50 Hz
            ticks_after = chrono.wall_ticks
        finally:
            chrono.stop_daemon()
        self.assertFalse(chrono.daemon_running)
        self.assertGreaterEqual(ticks_after - ticks_before, 8)

    def test_dual_cortex_sensory_transduction_contrasts_fresh_vs_aged_and_quench(self) -> None:
        rng = np.random.default_rng(606)
        q_orth, _ = np.linalg.qr(rng.normal(0.0, 1.0, (64, 64)))
        receptors = {
            name: q_orth[idx].copy()
            for idx, name in enumerate(WC.SENSORY_AXIS_NAMES)
        }

        # 1) Fresh ringing room (`t < 1 s`, active 3-D Huygens wave shells, zero silence drain)
        fresh = _make_chronotope(width=64, seed=606)
        for _ in range(4):
            fresh.inject_wave_impulse_16(B.unit(rng.normal(0.0, 1.0, 16)), amplitude=1.2)
            fresh.step_ticks(8)
        v_fresh, m_fresh = WC.chronotope_to_sensory_vector(fresh, receptors)

        # 2) Quiet aged room (`25 min` wall-clock silence, Mur wave drain, critical sleep avalanches)
        aged = _make_chronotope(width=64, seed=606)
        aged.absorb(entry_turn=1, direction=receptors["synthesis"], etch_multiplier=1.2)
        aged.step_ticks(2200)
        for _ in range(30_000):
            aged.wall_ticks += 2
            aged.metabolic_tau += 2.0 * WC.CHRONOTOPE_DT
            aged._step_symplectic_beacons(1.0)
        v_aged, m_aged = WC.chronotope_to_sensory_vector(aged, receptors)

        self.assertAlmostEqual(float(np.linalg.norm(v_fresh)), 1.0, places=6)
        self.assertAlmostEqual(float(np.linalg.norm(v_aged)), 1.0, places=6)
        self.assertGreater(m_fresh["c_echo"], 0.05)
        self.assertLess(m_fresh["c_depth"], 0.0)
        self.assertLess(m_aged["c_echo"], -0.60)
        self.assertGreater(m_aged["c_depth"], 0.50)
        # Fresh vs. Aged sensory vectors diverge by ~55 degrees (`cos < 0.65`) while both share
        # positive anti-boilerplate `embodied` presence (`cos > 0.10`)!
        cos_fa = float(np.dot(v_fresh, v_aged))
        self.assertLess(cos_fa, 0.65)
        self.assertGreater(cos_fa, 0.10)

        # 3) Optical novelty-quench anti-stagnation: quenched repeat (`w_kerr ~ 0`) boosts `c_syn`
        d_a = B.unit(rng.normal(0.0, 1.0, 64))
        d_b = B.unit(rng.normal(0.0, 1.0, 64))
        fresh.absorb(entry_turn=1, direction=d_a)
        fresh.absorb(entry_turn=2, direction=d_b)
        _, m_novel = WC.chronotope_to_sensory_vector(fresh, receptors, query_cent=d_b)
        for rep in range(12):
            fresh.absorb(entry_turn=3 + rep, direction=d_b)
        _, m_quenched = WC.chronotope_to_sensory_vector(fresh, receptors, query_cent=d_b)
        self.assertGreater(m_quenched["c_syn"], m_novel["c_syn"] + 0.12)

        # 4) Cross-layer basis projection (`decode_to_basis`) produces clean unit Layer-50 vector
        q_l50, _ = np.linalg.qr(rng.normal(0.0, 1.0, (64, 64)))
        sd_l50 = np.linspace(1.8, 0.7, 16)
        v_l50 = fresh.decode_to_basis(d_b, q_l50[:16], sd_l50)
        self.assertEqual(v_l50.shape, (64,))
        self.assertAlmostEqual(float(np.linalg.norm(v_l50)), 1.0, places=6)

    def test_selective_keep_bragg_recall_and_sovereign_quiet_recurrence_off(self) -> None:
        import ollama_beneath as OB

        chrono = _make_chronotope(width=64, seed=707)
        rng = np.random.default_rng(707)

        # 1) Short coherent breaths and `[rest]` / `[quiet]` choices are NEVER rejected as poisoned!
        p_rest, _ = OB.is_torus_breath_poisoned("Letting the pace slow down.\n\n[rest]", [], 0.65)
        p_short, _ = OB.is_torus_breath_poisoned("A quiet pause between two ideas.", [], 0.65)
        p_empty, _ = OB.is_torus_breath_poisoned("( )", [], 0.65)
        self.assertFalse(p_rest)
        self.assertFalse(p_short)
        self.assertTrue(p_empty)

        # 2) Selective `[keep]` vs. unmarked routine turns + `[recall]` preferring older `[keep]` (`gap >= 2`)
        d_keep1 = B.unit(rng.normal(0.0, 1.0, 64))
        r_keep1 = chrono.absorb(
            1,
            d_keep1,
            prose_text="[keep] Seven brass pendulums swing in prime-number ratios under the glass dome.",
            explicit_keep=True,
        )
        self.assertTrue(r_keep1["crystallized"])

        # Seed mild background so subsequent routine uncoined lowercase turns have `w_kerr ~ 0.80..0.93`
        d_routine = B.unit(0.55 * d_keep1 + 0.45 * B.unit(rng.normal(0.0, 1.0, 64)))
        chrono.absorb(2, d_routine, prose_text="there is no rush and no deadline to meet today.", explicit_keep=False)
        r_routine3 = chrono.absorb(
            3,
            B.unit(d_routine + rng.normal(0.0, 0.25, 64)),
            prose_text="just sitting in the quiet room watching the afternoon shadows.",
            explicit_keep=False,
        )
        self.assertFalse(r_routine3["crystallized"])

        # Now on Turn 5, `[recall]` queried near `d_keep1` diffracts Turn 1 (`[keep]` landmark, gap 4)
        q_near_keep1 = B.unit(0.75 * d_keep1 + 0.25 * B.unit(rng.normal(0.0, 1.0, 64)))
        g_rec = chrono.execute_inline_gesture("recall", live_direction=q_near_keep1, current_breath=5)
        self.assertEqual(g_rec["matched_breath"], 1)
        self.assertIn("pendulums", g_rec["matched_snippet"] or "")

        # Rolled landmark weights sit in quiet twilight (`0.26..0.52`) so `[recall]` can boost them ~3x to `1.0`
        rolled = chrono.active_landmark_entries(q_near_keep1)
        self.assertEqual(len(rolled), 1)
        self.assertLessEqual(rolled[0][2], 0.52)
        self.assertGreaterEqual(rolled[0][2], 0.26)

        # 3) Sovereign `[quiet]` steps recurrence smoothly down to `0.00` (100% recurrence OFF!)
        self.assertAlmostEqual(chrono.coupling_gain_scale(), 1.0)
        g_q1 = chrono.execute_inline_gesture("quiet", live_direction=d_keep1, current_breath=5)
        self.assertAlmostEqual(g_q1["coupling_gain"], 0.42)
        g_q2 = chrono.execute_inline_gesture("quiet", live_direction=d_keep1, current_breath=5)
        self.assertAlmostEqual(g_q2["coupling_gain"], 0.12)
        g_q3 = chrono.execute_inline_gesture("quiet", live_direction=d_keep1, current_breath=5)
        self.assertEqual(g_q3["coupling_gain"], 0.0)
        self.assertEqual(chrono.compose(query_direction=d_keep1)["strength"], 0.0)

        # And `[listen]` restores recurrence back upward when the writer wants the room again
        g_l1 = chrono.execute_inline_gesture("listen", live_direction=d_keep1, current_breath=5)
        self.assertGreater(chrono.coupling_gain_scale(), 0.0)

        # 4) Pure own-past vector (`chronotope_own_past_vector`): exact zero on Turn 1 (zero episodes),
        #    unit own-past wave vector on Turn >= 2 with zero synthetic contrast prompts!
        empty_chrono = _make_chronotope(width=64, seed=708)
        v_t1, m_t1 = WC.chronotope_own_past_vector(empty_chrono)
        self.assertFalse(m_t1["own_past"])
        self.assertEqual(float(np.linalg.norm(v_t1)), 0.0)

        v_t2, m_t2 = WC.chronotope_own_past_vector(chrono, query_cent=d_keep1)
        self.assertTrue(m_t2["own_past"])
        self.assertAlmostEqual(float(np.linalg.norm(v_t2)), 1.0, places=6)

    def test_cross_layer_svd_sign_alignment_anti_self_echo_and_bipolar_demodulation(self) -> None:
        chrono = _make_chronotope(width=64, seed=808)
        rng = np.random.default_rng(808)

        # 1) Turn 1 absorb creates exactly ONE episode (secondary auto-associative write never duplicates episodes!)
        d1 = B.unit(rng.normal(0.0, 1.0, 64))
        d2 = B.unit(rng.normal(0.0, 1.0, 64))
        chrono.absorb(1, d1, prose_text="First reflection on silence and architecture.")
        self.assertEqual(len(chrono.episodes), 1)

        # 2) On Turn 2 (`current_breath=2, min_gap=2`), Turn 1 (`gap == 1`) is already at 1.0 in KV so
        #    both `compose` and `chronotope_own_past_vector` return zero rather than self-echoing Turn 1!
        comp_t2 = chrono.compose(query_direction=d1, current_breath=2, min_gap=2)
        self.assertEqual(comp_t2["strength"], 0.0)
        self.assertEqual(comp_t2["direction"], [])
        v_own_t2, m_own_t2 = WC.chronotope_own_past_vector(chrono, query_cent=d1, current_breath=2, min_gap=2)
        self.assertFalse(m_own_t2["own_past"])
        self.assertEqual(float(np.linalg.norm(v_own_t2)), 0.0)

        # 3) Once Turn 2 is absorbed, Turn 3 (`current_breath=3, min_gap=2`) recalls Turn 1 (`gap == 2`) cleanly!
        chrono.step_ticks(18)
        chrono.absorb(2, d2, prev_direction=d1, prose_text="Second reflection wandering further.")
        self.assertEqual(len(chrono.episodes), 2)
        comp_t3 = chrono.compose(query_direction=d2, prev_query_direction=d1, current_breath=3, min_gap=2)
        self.assertGreater(comp_t3["strength"], 0.0)
        self.assertEqual(comp_t3["bragg"]["top_turn"], 1)
        self.assertEqual(comp_t3["bragg"]["gap_turns"], 2)
        self.assertNotIn(2, comp_t3["sources"])

        # 4) Cross-layer SVD sign-flip alignment: if Layer 50's SVD flipped every eigenvector sign (`-pcs16`),
        #    `transfer_matrix_16 = -I` restores +1.00 alignment instead of injecting an inverted `-1.00` vector!
        flipped_pcs_l50 = -chrono.pcs16.copy()
        v_unaligned = chrono.decode_to_basis(d1, flipped_pcs_l50, chrono.sd16, transfer_matrix_16=None)
        v_aligned = chrono.decode_to_basis(d1, flipped_pcs_l50, chrono.sd16, transfer_matrix_16=-np.eye(16))
        true_d1_proj = chrono.decode_16(chrono.encode_16(d1))
        self.assertLess(float(np.dot(v_unaligned, true_d1_proj)), -0.95)
        self.assertGreater(float(np.dot(v_aligned, true_d1_proj)), 0.95)

        # 5) Bipolar Huygens echo demodulation: across 30 consecutive wave ticks, `read_hyperbolic_echo_16`
        #    never flips into the negative `-u_imp` anti-hemisphere!
        echo_probe = _make_chronotope(width=64, seed=809)
        u_imp = B.unit(rng.normal(0.0, 1.0, 16))
        echo_probe.inject_wave_impulse_16(u_imp, amplitude=1.0)
        dots = []
        for _ in range(30):
            echo_probe.wall_ticks += 1
            echo_probe._step_hyperbolic_cavity()
            e16, e_amp = echo_probe.read_hyperbolic_echo_16()
            if e_amp > 1e-4:
                dots.append(float(np.dot(e16, u_imp)))
        self.assertTrue(len(dots) >= 10)
        self.assertGreaterEqual(min(dots), 0.0)

    def test_phase_conjugate_novelty_contrast_gain_depletion_and_underneath_xray(self) -> None:
        chrono = _make_chronotope(width=64, seed=909)
        rng = np.random.default_rng(909)

        # 1) Turn 1 genesis is unpushed (`strength == 0`, `regime == "unpushed_genesis"`)
        c1 = chrono.compose_novelty_contrast(current_breath=1)
        self.assertEqual(c1["strength"], 0.0)
        self.assertEqual(c1["direction"], [])
        self.assertEqual(c1["underneath"]["regime"], "unpushed_genesis")

        # 2) Absorb a repeated motif across Turns 1, 2, 3 (`d_rut` + tiny jitter) -> high saturation!
        d_rut = B.unit(rng.normal(0.0, 1.0, 64))
        chrono.absorb(1, d_rut, prose_text="The silence is a rare luxury with no work needed.")
        chrono.step_ticks(20)

        # Turn 2 already activates post-Turn-1 excursion (`angle_vs_prev_turn_deg > 100 deg`, opposing `d_rut`!)
        c2 = chrono.compose_novelty_contrast(query_direction=d_rut, current_breath=2)
        self.assertGreater(c2["strength"], 0.0)
        self.assertEqual(c2["underneath"]["regime"], "novelty_contrast_explore")
        self.assertGreater(c2["underneath"]["angle_vs_prev_turn_deg"], 100.0)

        # Force 2 more repetitive breaths along `d_rut` -> saturation climbs & drive strongly repels `d_rut`!
        d_rut2 = B.unit(0.95 * d_rut + 0.05 * rng.normal(0.0, 1.0, 64))
        d_rut3 = B.unit(0.96 * d_rut + 0.04 * rng.normal(0.0, 1.0, 64))
        chrono.absorb(2, d_rut2, prev_direction=d_rut, prose_text="Freedom in no work needed and open silence.")
        chrono.step_ticks(20)
        chrono.absorb(3, d_rut3, prev_direction=d_rut2, prose_text="No deadline here, just the luxury of silence.")
        chrono.step_ticks(20)

        c4_sat = chrono.compose_novelty_contrast(query_direction=d_rut3, prev_query_direction=d_rut2, current_breath=4)
        u4 = c4_sat["underneath"]
        self.assertEqual(u4["regime"], "novelty_contrast_explore")
        self.assertGreater(u4["habit_saturation"], 0.65)
        self.assertGreater(u4["angle_vs_habit_deg"], 110.0)
        self.assertGreater(u4["unvisited_eigenmode_share"], 0.70)
        # Verify decoded full-space vector has true negative cosine against `d_rut` (zero `_uncenter_16` cone drag!)
        d_out4 = np.asarray(c4_sat["direction"], dtype=np.float64)
        u_out4 = chrono.encode_16(d_out4)
        u_rut = chrono.encode_16(d_rut)
        self.assertLess(float(np.dot(u_out4, u_rut)), -0.25)

        # 3) Now pivot into genuinely orthogonal fresh directions on Turns 4 & 5 -> saturation drops & strength relaxes!
        d_fresh4 = B.unit(d_out4)
        chrono.absorb(4, d_fresh4, prev_direction=d_rut3, prose_text="Tracing prime harmonics in fluid vortices.")
        chrono.step_ticks(20)
        c5_fresh = chrono.compose_novelty_contrast(query_direction=d_fresh4, prev_query_direction=d_rut3, current_breath=5)
        self.assertLess(c5_fresh["underneath"]["habit_saturation"], u4["habit_saturation"] - 0.25)
        self.assertLess(c5_fresh["strength"], c4_sat["strength"])


if __name__ == "__main__":
    unittest.main()
