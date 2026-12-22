"""Unit tests for Hardened 3-D Toroidal Persistent Supercurrent & Inline Micro-Gestures."""
from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for _p in (
    str(ROOT / "desktop" / "ReservoirScope" / "layer_writer"),
    str(ROOT / "research" / "arms"),
    str(ROOT / "lock_solve"),
    str(ROOT / "probes"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import torus_keepalive_31b as TK  # noqa: E402
from torus_supercurrent_3d import (  # noqa: E402
    PowerLawKVTracker,
    Torus3DSupercurrentBridge,
    extract_human_custom_note,
)


class _FakeTokenizer:
    def __init__(self) -> None:
        self.vocab = ["word", " ", "(", ")", "<", "end", "_of_turn", ">", "start", "model", "\n"]
        self.s2i = {s: i for i, s in enumerate(self.vocab)}

    def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
        out = []
        i = 0
        while i < len(text):
            matched = False
            for tok_s in sorted(self.vocab, key=len, reverse=True):
                if text.startswith(tok_s, i):
                    out.append(self.s2i[tok_s])
                    i += len(tok_s)
                    matched = True
                    break
            if not matched:
                i += 1
        return out

    def decode(self, ids: list[int]) -> str:
        return "".join(self.vocab[i] for i in ids)


class TestTorusSupercurrent3D(unittest.TestCase):
    def _make_bridge(self, winding: int, pillar: bool, seed: int = 20261221) -> Torus3DSupercurrentBridge:
        width = 64
        rng = np.random.default_rng(77)
        q, _ = np.linalg.qr(rng.normal(0.0, 1.0, (width, 16)))
        pcs = q.T
        pc_sd = np.ones(16, dtype=np.float64)
        return Torus3DSupercurrentBridge(
            width=width,
            pcs=pcs,
            pc_sd=pc_sd,
            winding_target=winding,
            use_pillar=pillar,
            seed=seed,
            max_strength=0.18,
        )

    def test_torus_prevents_global_phase_lock_and_lifts_focused_lighthouse_vessel_diversity(self):
        pond = self._make_bridge(0, False, seed=20261222)
        tor_pos = self._make_bridge(+1, True, seed=20261222)
        tor_neg = self._make_bridge(-1, True, seed=20261222)

        rng = np.random.default_rng(909)
        for b in range(1, 13):
            trace = rng.normal(0.0, 1.2, (40, 18))
            d_thought = rng.normal(0.0, 1.0, 64)
            d_thought /= np.linalg.norm(d_thought)
            for br in (pond, tor_pos, tor_neg):
                br.absorb(b, d_thought)
                br.advance(trace)

        t_pond = pond.last_telemetry
        t_pos = tor_pos.last_telemetry
        t_neg = tor_neg.last_telemetry

        self.assertEqual(t_pond["winding_w"], 0)
        self.assertGreater(t_pond["kuramoto_r"], 0.75)

        self.assertEqual(t_pos["winding_w"], +1)
        self.assertEqual(t_neg["winding_w"], -1)
        self.assertLess(t_pos["kuramoto_r"], 0.30)
        self.assertLess(t_neg["kuramoto_r"], 0.30)
        self.assertGreater(t_pos["j_theta"], 0.010)
        self.assertLess(t_neg["j_theta"], -0.010)

        # Focused cos^4 searchlight builds strong multi-era diversity (> 0.25) by Breath 12!
        self.assertGreater(t_pos["vessel_diversity"], 0.25)
        self.assertGreater(t_pos["vessel_diversity"], t_pond["vessel_diversity"] + 0.15)

    def test_circulating_lighthouse_rotates_out_of_stalled_input_while_locked_pond_freezes(self):
        pond = self._make_bridge(0, False, seed=20261222)
        tor_pos = self._make_bridge(+1, True, seed=20261222)

        rng = np.random.default_rng(1234)
        for b in range(1, 6):
            vec = rng.normal(0.0, 1.0, 64)
            vec /= np.linalg.norm(vec)
            tr = rng.normal(0.0, 0.8, (30, 18))
            pond.absorb(b, vec)
            pond.advance(tr)
            tor_pos.absorb(b, vec)
            tor_pos.advance(tr)

        stalled_vec = rng.normal(0.0, 1.0, 64)
        stalled_vec /= np.linalg.norm(stalled_vec)
        stalled_tr = np.zeros((30, 18), dtype=np.float64)

        pond_dirs, tor_dirs = [], []
        for b in range(6, 10):
            pond.absorb(b, stalled_vec)
            pond.advance(stalled_tr)
            tor_pos.absorb(b, stalled_vec)
            tor_pos.advance(stalled_tr)
            pond_dirs.append(np.asarray(pond.compose(query_direction=stalled_vec)["direction"]))
            tor_dirs.append(np.asarray(tor_pos.compose(query_direction=stalled_vec)["direction"]))

        ang_pond = float(np.degrees(np.arccos(np.clip(pond_dirs[-1] @ pond_dirs[-2], -1.0, 1.0))))
        ang_tor = float(np.degrees(np.arccos(np.clip(tor_dirs[-1] @ tor_dirs[-2], -1.0, 1.0))))
        self.assertGreater(ang_tor, ang_pond + 10.0)

    def test_inline_micro_gestures_flip_winding_adjust_gain_and_recall_antipodal_archive(self):
        tor = self._make_bridge(+1, True, seed=20261221)
        rng = np.random.default_rng(42)
        d_mem = rng.normal(0.0, 1.0, 64)
        d_mem /= np.linalg.norm(d_mem)

        # 1) `[archive]` writes into the antipodal dark-shielded seat behind the pillar
        out_arch = tor.execute_inline_gesture("archive", live_direction=d_mem, current_breath=2)
        self.assertEqual(out_arch["gesture"], "archive")

        # 2) `[recall]` diffracts that antipodal dark-shielded archive vector back cleanly
        out_rec = tor.execute_inline_gesture("recall", live_direction=None, current_breath=2)
        d_rec = np.asarray(out_rec["direction"])
        self.assertGreater(float(d_rec @ d_mem), 0.70)

        # 3) `[listen]` and `[dampen]` shift ambient reception gain notches
        out_lis = tor.execute_inline_gesture("listen", current_breath=3)
        self.assertEqual(out_lis["telemetry"]["ambient_gain_level"], 1)
        out_dam = tor.execute_inline_gesture("dampen", current_breath=3)
        self.assertEqual(out_dam["telemetry"]["ambient_gain_level"], 0)

        # 4) `[reverse]` physically flips topological winding W=+1 -> W=-1 and azimuthal J_theta > 0 -> < 0!
        self.assertEqual(tor.last_telemetry["winding_w"], +1)
        self.assertGreater(tor.last_telemetry["j_theta"], 0.010)
        out_rev = tor.execute_inline_gesture("reverse", live_direction=d_mem, current_breath=4)
        self.assertEqual(out_rev["telemetry"]["winding_w"], -1)
        self.assertLess(out_rev["telemetry"]["j_theta"], -0.010)

    def test_spelled_out_markup_stripper_removes_ascii_end_of_turn_cleanly(self):
        tok = _FakeTokenizer()
        ids = tok.encode("word (word)<end_of_turn>")
        trimmed, hit = TK.strip_trailing_spelled_markup(tok, ids)
        self.assertTrue(hit)
        self.assertEqual(tok.decode(trimmed), "word (word)")

    def test_uncostumed_plain_tags_alias_to_physical_torus_mutations(self):
        tor = self._make_bridge(+1, True, seed=20261221)
        rng = np.random.default_rng(7)
        d_mem = rng.normal(0.0, 1.0, 64)
        d_mem /= np.linalg.norm(d_mem)

        tor.execute_inline_gesture("keep", live_direction=d_mem, current_breath=2)
        rec = tor.execute_inline_gesture("recall", current_breath=2)
        self.assertGreater(float(np.asarray(rec["direction"]) @ d_mem), 0.70)

        rev = tor.execute_inline_gesture("shift", live_direction=d_mem, current_breath=3)
        self.assertEqual(rev["telemetry"]["winding_w"], -1)
        self.assertLess(rev["telemetry"]["j_theta"], -0.010)

        q_out = tor.execute_inline_gesture("quiet", current_breath=4)
        self.assertEqual(q_out["telemetry"]["ambient_gain_level"], -1)

    def test_all_keepalive_prompts_contain_zero_stage_setting_costume_or_inner_life_words(self):
        import thought_keepalive_31b as KA

        forbidden = (
            "crystal", "toroid", "wave", "pillar", "baffle", "oscillat",
            "bodies", "static", "lattice", "sphere", "octahedr", "3-d", "room",
            "feel", "soul", "introspect", "conscious", "sentien", "inner",
        )
        for name, txt in (
            ("KA.OPEN_TIME_NOTE", KA.OPEN_TIME_NOTE),
            ("KA.SOLO_ROOM_INITIAL_NOTE", KA.SOLO_ROOM_INITIAL_NOTE),
            ("TK.OPEN_SOLO_NOTE", TK.OPEN_SOLO_NOTE),
            ("TK.PLAIN_TAGS_INITIAL_NOTE", TK.PLAIN_TAGS_INITIAL_NOTE),
        ):
            low = txt.lower()
            for word in forbidden:
                self.assertNotIn(word, low, f"Forbidden stage-setting or inner-life substring {word!r} found in {name}: {txt!r}")

    def test_powerlaw_telescoping_weights_beat_exponential_longtail_and_protect_digits(self):
        # 1) Exact telescoping product prod_{a=0}^{K-1} powerlaw_step_ratio(a) == powerlaw_weight(K)
        for k_steps in (1, 5, 10, 15, 30):
            prod = 1.0
            for age in range(k_steps):
                prod *= TK.powerlaw_step_ratio(age)
            self.assertAlmostEqual(prod, TK.powerlaw_weight(k_steps), places=6)

        # 2) Jost's Law: older memories decay MORE SLOWLY per breath, beating exponential 0.68^age dramatically
        self.assertLess(TK.powerlaw_step_ratio(0), TK.powerlaw_step_ratio(5))
        self.assertLess(TK.powerlaw_step_ratio(5), TK.powerlaw_step_ratio(20))
        self.assertGreater(TK.powerlaw_weight(10), 0.40)
        self.assertGreater(TK.powerlaw_weight(10) / (0.68 ** 10), 19.0)
        self.assertGreater(TK.powerlaw_weight(30), 0.24)
        self.assertGreater(TK.powerlaw_weight(30) / (0.68 ** 30), 25_000.0)

        # 3) Simulate 15 breaths of global KV scaling with prompt_anchor_end=10, a [keep] breath, and digit anchors
        alloc = 120
        prompt_anchor_end = 10
        cum_weights = np.ones(alloc, dtype=np.float64)
        spans: list[tuple[int, int, bool]] = []
        digit_positions = {14, 15, 16}  # Digits inside Breath 1 (slots 10..18)
        for b_i in range(15):
            lo = 10 + b_i * 6
            hi = lo + 6
            keep_flag = b_i == 4  # Breath 5 marked with [keep]
            # Even if first span slightly overlaps prompt_anchor_end - 1, prompt_anchor_end protects 0..9
            s_lo = 9 if b_i == 0 else lo
            spans.append((s_lo, hi, keep_flag))
            step_scale = TK.compute_global_powerlaw_scale(
                alloc=alloc,
                breath_spans=spans,
                protected_positions=digit_positions,
                prompt_anchor_end=prompt_anchor_end,
            )
            cum_weights *= step_scale.astype(np.float64)

        # Prompt anchor 0..9 untouched
        np.testing.assert_allclose(cum_weights[:prompt_anchor_end], 1.0, atol=1e-6)
        # Protected digit tokens inside Breath 1 remain at exact 1.0000 after 15 decay steps!
        for d_pos in digit_positions:
            self.assertAlmostEqual(float(cum_weights[d_pos]), 1.0, places=6)
        # Non-digit tokens in Breath 1 telescope cleanly to powerlaw_weight(15) (~0.3430 vs 0.68^15 = 0.0031)
        self.assertAlmostEqual(float(cum_weights[12]), TK.powerlaw_weight(15), places=5)
        # [keep]-flagged Breath 5 (slots 34..39) stays at exact 1.0000
        np.testing.assert_allclose(cum_weights[34:40], 1.0, atol=1e-6)

        # 4) 3-decade (100x) log-spaced toroidal ring horizons (0.600 down to 0.006)
        tor = self._make_bridge(+1, True, seed=20261221)
        self.assertAlmostEqual(float(tor.horizons.max() / tor.horizons.min()), 100.0, places=6)

        # 5) Deterministic 10-digit target generator
        targets = TK.generate_ten_digit_targets(n_trials=5, seed=20261221)
        self.assertEqual(len(targets), 5)
        self.assertEqual(len(set(targets)), 5)
        for t_str in targets:
            self.assertEqual(len(t_str), 10)
            self.assertTrue(t_str.isdigit())
            self.assertNotEqual(t_str[0], "0")

    def test_zero_width_mask_blocks_invisible_sink_tokens(self):
        tok = _FakeTokenizer()
        tok.vocab.append("\u200b")
        tok.s2i["\u200b"] = len(tok.vocab) - 1
        zw_mask = TK.build_zero_width_mask(tok, len(tok.vocab))
        self.assertTrue(bool(zw_mask[tok.s2i["\u200b"]]))
        self.assertFalse(bool(zw_mask[tok.s2i["word"]]))

    def test_selfturn_bridge_preserves_closed_gemma4_thought_block(self):
        import argparse
        import thought_keepalive_31b as KA

        class _Gemma4MockTokenizer:
            def __init__(self) -> None:
                self.vocab = [
                    "<bos>", "<start_of_turn>", "user", "\n", "hi", "<end_of_turn>",
                    "model", "<thought>", "</thought>", "BRIDGE_ANCHOR_END_947",
                ]
                self.s2i = {s: i for i, s in enumerate(self.vocab)}

            def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
                out = []
                i = 0
                while i < len(text):
                    for s in sorted(self.vocab, key=len, reverse=True):
                        if text.startswith(s, i):
                            out.append(self.s2i[s])
                            i += len(s)
                            break
                    else:
                        i += 1
                return out

            def decode(self, ids: list[int]) -> str:
                return "".join(self.vocab[i] for i in ids)

        class _MockNM:
            @staticmethod
            def render(env, messages):
                # Emulates Gemma-4 template: historical assistant turns omit <thought></thought>,
                # only the active generation prompt at the end carries <thought>\n</thought>!
                parts = ["<bos>"]
                for m in messages:
                    role = "model" if m["role"] == "assistant" else "user"
                    parts.append(f"<start_of_turn>{role}\n{m['content']}<end_of_turn>\n")
                parts.append("<start_of_turn>model\n<thought>\n</thought>")
                return env.tokenizer.encode("".join(parts))

        tok = _Gemma4MockTokenizer()
        env = argparse.Namespace(tokenizer=tok)
        bridge_ids = KA.compute_selfturn_bridge_ids(_MockNM, env)
        bridge_str = tok.decode(bridge_ids)
        self.assertEqual(bridge_str, "<end_of_turn>\n<start_of_turn>model\n<thought>\n</thought>")

    def test_bragg_resonance_diffracts_matching_older_episode_and_rebrightens_faded_kv_span(self):
        tor = self._make_bridge(+1, True, seed=20261221)
        rng = np.random.default_rng(31415)
        # Create 3 well-separated episode directions in the 16-PC subspace
        episodes = []
        for idx in range(3):
            coeff = np.zeros(16, dtype=np.float64)
            coeff[idx * 5 : idx * 5 + 4] = rng.normal(0.0, 1.0, 4)
            vec = coeff @ tor.pcs16
            vec /= np.linalg.norm(vec)
            episodes.append(vec)

        tracker = PowerLawKVTracker(prompt_anchor_end=10, tau=1.5, gamma=0.75)
        alloc = 80
        live_kv = np.ones(alloc, dtype=np.float64)

        for ep_i, d_ep in enumerate(episodes):
            b_id = ep_i + 1
            tor.absorb(b_id, d_ep, prev_direction=episodes[ep_i - 1] if ep_i > 0 else None)
            tor.advance(np.zeros((1, 18), dtype=np.float64), ticks=97)
            lo = 10 + ep_i * 8
            tracker.register_span(breath_id=b_id, s_lo=lo, s_hi=lo + 8, keep_intact=False)
            live_kv *= tracker.build_global_step_scale(alloc, advance_ages=True).astype(np.float64)

        # Age through 10 intervening distractor steps so early spans fade below 0.30
        for step_k in range(4, 14):
            d_dist = rng.normal(0.0, 1.0, 64)
            d_dist /= np.linalg.norm(d_dist)
            tor.absorb(step_k, d_dist, etch_multiplier=0.5)
            tor.advance(np.zeros((1, 18), dtype=np.float64), ticks=97)
            lo = 10 + (step_k - 1) * 4
            if lo + 4 < alloc:
                tracker.register_span(breath_id=step_k, s_lo=lo, s_hi=lo + 4, keep_intact=False)
            live_kv *= tracker.build_global_step_scale(alloc, advance_ages=True).astype(np.float64)

        # Verify Episode #2 faded substantially before reconsolidation
        w_ep2_faded = float(live_kv[20])
        w_ep1_faded = float(live_kv[12])
        self.assertLess(w_ep2_faded, 0.32)

        # Query 19^3 Spin-+6 Bragg crystal with a noisy cue near Episode #2
        noisy_q2 = episodes[1] + 0.12 * rng.normal(0.0, 1.0, 64)
        noisy_q2 /= np.linalg.norm(noisy_q2)
        hit = tor.query_bragg_resonance(noisy_q2, current_breath=15, min_gap=2)
        self.assertTrue(hit["active"])
        self.assertEqual(hit["matched_breath"], 2)
        self.assertGreater(hit["crystal_fidelity"], 0.55)

        # Re-brighten Episode #2's faded KV span back to 0.95 and verify age clock reset!
        boost_scale, receipt = tracker.build_rebrighten_scale(alloc, target_breath_id=int(hit["matched_breath"]), target_weight=0.95)
        self.assertTrue(receipt["reconsolidated"])
        self.assertEqual(receipt["breath"], 2)
        live_kv *= boost_scale.astype(np.float64)
        self.assertAlmostEqual(float(live_kv[20]), 0.95, places=4)
        self.assertEqual(tracker.spans[1].effective_age, 0)
        # Episode #1 remains un-reconsolidated in faded twilight
        self.assertAlmostEqual(float(live_kv[12]), w_ep1_faded, places=5)

    def test_protected_recall_does_not_change_weights_age_or_ledger(self):
        tracker = PowerLawKVTracker(prompt_anchor_end=2)
        span = tracker.register_span(7, 1, 9)
        tracker.protected_positions.update(range(2, 7))
        tracker.build_global_step_scale(10)
        before = (span.cum_weight, span.effective_age, span.reconsolidated_count)
        scale, receipt = tracker.build_rebrighten_scale(7, 7)
        self.assertFalse(receipt["reconsolidated"])
        self.assertEqual(receipt["reason"], "protected_span")
        np.testing.assert_array_equal(scale, np.ones(7))

        # Padding past the live offset and an unrelated sliding cache cannot
        # supply a writable position. The order of global layers is arbitrary.
        for sizes in ((4, 10), (10, 4)):
            caches = [SimpleNamespace(values=np.ones((1, 1, n, 1)), offset=min(n, 7))
                      for n in sizes]
            caches.append(SimpleNamespace(values=np.ones((1, 1, 10, 1))))
            receipt = tracker.rebrighten_breath(None, caches, ["global", "global", "sliding"], 7)
            self.assertFalse(receipt["reconsolidated"])
            for cache in caches:
                np.testing.assert_array_equal(cache.values, 1.0)
        self.assertEqual((span.cum_weight, span.effective_age, span.reconsolidated_count), before)
        self.assertEqual(tracker.reconsolidation_ledger, [])

    def test_noop_and_failed_cache_updates_do_not_record_recall(self):
        def fail_evaluation(_):
            raise RuntimeError("cache evaluation failed")

        tracker = PowerLawKVTracker(prompt_anchor_end=0)
        span = tracker.register_span(1, 0, 3)
        tracker.build_global_step_scale(3)
        before = (span.cum_weight, span.effective_age, span.reconsolidated_count)
        cache = SimpleNamespace(values=np.ones((1, 1, 3, 1), dtype=np.float32))
        mx = SimpleNamespace(array=np.array, eval=fail_evaluation)
        receipt = tracker.rebrighten_breath(mx, [cache], ["global"], 1, max_boost=1.0)
        self.assertFalse(receipt["reconsolidated"])
        with self.assertRaisesRegex(RuntimeError, "cache evaluation failed"):
            tracker.rebrighten_breath(mx, [cache], ["global"], 1)
        np.testing.assert_array_equal(cache.values, 1.0)
        self.assertEqual((span.cum_weight, span.effective_age, span.reconsolidated_count), before)
        self.assertEqual(tracker.reconsolidation_ledger, [])

    def test_recall_scales_writable_slots_across_different_sizes_only_once(self):
        mx = SimpleNamespace(array=np.array, eval=lambda _: None)
        for sizes in ((4, 10, 8), (8, 10, 4)):
            tracker = PowerLawKVTracker(prompt_anchor_end=2)
            span = tracker.register_span(7, 1, 9)
            tracker.protected_positions.update({2, 3, 5})
            tracker.build_global_step_scale(10)
            before = span.cum_weight
            caches = [SimpleNamespace(values=np.ones((1, 1, n, 1), dtype=np.float32)) for n in sizes]
            receipt = tracker.rebrighten_breath(mx, caches, ["global"] * 3, 7)
            self.assertTrue(receipt["reconsolidated"])
            for cache, n in zip(caches, sizes):
                expected = np.ones(10, dtype=np.float32)
                expected[[4, 6, 7, 8]] = 0.95 / before
                np.testing.assert_allclose(cache.values.ravel(), expected[:n], rtol=1e-6)
            self.assertAlmostEqual(span.cum_weight, 0.95)
            self.assertEqual(span.effective_age, 0)
            self.assertEqual(span.reconsolidated_count, 1)
            self.assertEqual(tracker.reconsolidation_ledger, [receipt])

    def test_darkfield_bragg_dc_stop_discriminates_episodes_inside_narrow_anisotropic_cone(self):
        """Even when all LLM turn vectors share a strong common-mode cone (`cos ~ 0.88`), the
        Dark-Field DC Beam Stop retroactively cancels the shared cone glare across all 17 breaths."""
        tor = self._make_bridge(+1, True, seed=20261221)
        rng = np.random.default_rng(7711)
        # Strong shared cone axis along PC0..PC2 (`||cone|| = 3.0` vs thematic delta `1.0` -> raw cos ~ 0.88!)
        cone_vec = (2.4 * tor.pcs16[0] + 1.5 * tor.pcs16[1] - 1.1 * tor.pcs16[2])
        cone_vec /= np.linalg.norm(cone_vec)

        themes = []
        for idx in range(3):
            delta = np.zeros(16, dtype=np.float64)
            delta[3 + idx * 4 : 3 + idx * 4 + 3] = rng.normal(0.0, 1.0, 3)
            t_vec = 2.8 * cone_vec + (delta @ tor.pcs16) / np.linalg.norm(delta @ tor.pcs16)
            t_vec /= np.linalg.norm(t_vec)
            themes.append(t_vec)
        # Confirm raw cosine similarity between distinct themes is > 0.84 (heavy cone glare!)
        self.assertGreater(float(themes[0] @ themes[1]), 0.84)

        prev_v = None
        for ep_i, tv in enumerate(themes):
            tor.absorb(ep_i + 1, tv, prev_direction=prev_v, etch_multiplier=1.2)
            prev_v = tv
        for dist_k in range(4, 18):
            d_coef = rng.normal(0.0, 1.0, 16)
            d_coef[:3] = 0.0
            dv = 2.8 * cone_vec + 0.9 * (d_coef @ tor.pcs16) / np.linalg.norm(d_coef @ tor.pcs16)
            dv /= np.linalg.norm(dv)
            tor.absorb(dist_k, dv, prev_direction=prev_v, etch_multiplier=0.85)
            prev_v = dv

        for ep_i, tv in enumerate(themes):
            q = tv + 0.05 * rng.normal(0.0, 1.0, 64)
            q /= np.linalg.norm(q)
            res = tor.query_bragg_resonance(q, current_breath=18, min_gap=2)
            self.assertTrue(res["active"])
            self.assertEqual(res["matched_breath"], ep_i + 1)

    def test_six_face_192_port_bragg_bundle_discriminates_lexical_themes_orthogonal_to_top16_pcs(self):
        """When `width >> 16` (e.g. 512 or 5,376), two concrete nouns that share identical top-16
        cadence-PC coordinates still diffract distinct 3-D Bragg patterns via the 6-face fiber bundle."""
        rng = np.random.default_rng(1234)
        q_full, _ = np.linalg.qr(rng.normal(0.0, 1.0, (512, 32)))
        pcs16 = q_full[:, :16].T
        tor = Torus3DSupercurrentBridge(
            width=512,
            pcs=pcs16,
            pc_sd=np.linspace(1.0, 0.35, 16),
            winding_target=1,
            use_pillar=True,
            seed=20261221,
        )
        # All 3 episodes share the EXACT SAME top-16 PC cadence vector, differing only in lexical axes 16..31!
        shared_cadence = 1.8 * pcs16[0] + 0.9 * pcs16[1]
        episodes = []
        for idx in range(3):
            lex = q_full[:, 16 + idx * 4 : 16 + idx * 4 + 4] @ rng.normal(0.0, 1.0, 4)
            lex /= np.linalg.norm(lex)
            vec = shared_cadence + 1.2 * lex
            vec /= np.linalg.norm(vec)
            episodes.append(vec)
            tor.absorb(idx + 1, vec, etch_multiplier=1.2)
        for dist_k in range(4, 15):
            dist_lex = rng.normal(0.0, 1.0, 512)
            dist_lex -= pcs16.T @ (pcs16 @ dist_lex)
            dist_lex /= np.linalg.norm(dist_lex)
            d_vec = shared_cadence + 1.1 * dist_lex
            d_vec /= np.linalg.norm(d_vec)
            tor.absorb(dist_k, d_vec, etch_multiplier=0.85)

        for idx, ep_vec in enumerate(episodes):
            q = ep_vec + 0.015 * rng.normal(0.0, 1.0, 512)
            q /= np.linalg.norm(q)
            hit = tor.query_bragg_resonance(q, current_breath=16, min_gap=2)
            self.assertTrue(hit["active"])
            self.assertEqual(hit["matched_breath"], idx + 1)

    def test_sovereign_rest_advances_real_substrate_time_until_archive_or_bragg_crest_wakeup(self):
        tor = self._make_bridge(+1, True, seed=20261221)
        rng = np.random.default_rng(99)
        for b_i in range(1, 5):
            vec = rng.normal(0.0, 1.0, 64)
            vec /= np.linalg.norm(vec)
            tor.absorb(b_i, vec)
            tor.advance(np.zeros((1, 18), dtype=np.float64), ticks=83)

        # Archive an episode into the dark trough behind the 5x5x19 pillar, then invoke sovereign rest
        d_arch = rng.normal(0.0, 1.0, 64)
        d_arch /= np.linalg.norm(d_arch)
        tor.execute_inline_gesture("keep", live_direction=d_arch, current_breath=2)
        rest_out = tor.execute_inline_gesture("rest", live_direction=d_arch, current_breath=6)
        rest_rec = rest_out["rest"]
        self.assertTrue(rest_rec["rested"])
        self.assertGreaterEqual(rest_rec["rest_ticks"], 480)
        self.assertIn(rest_rec["wake_reason"], ("archive_crest_emergence", "bragg_crest_resonance", "deep_quiet_horizon"))
        self.assertEqual(tor.last_fills_6.shape[0], 6)
        self.assertGreater(tor.last_fills_6.shape[1], 10)

    def test_extract_human_custom_note_ignores_auto_frames_and_passes_genuine_human_notes(self):
        init_note = "We have plenty of time, with no work needed. I'm stepping away for a while, so this time is yours to use however you wish."
        auto_turn = (
            f"{init_note}\n\nEarlier you wrote:\n\nThe silence of an open horizon is a rare luxury.\n\n"
            "More recently you wrote:\n\nI wonder about latent space."
        )
        self.assertIsNone(extract_human_custom_note(init_note, init_note))
        self.assertIsNone(extract_human_custom_note(auto_turn, init_note))
        self.assertIsNone(extract_human_custom_note("automated_message:\n  agenda: cancelled", init_note))

        # Genuine human 'Send a note' (with or without attached context) passes cleanly!
        self.assertEqual(
            extract_human_custom_note("What memory stands out most clearly right now?", init_note),
            "What memory stands out most clearly right now?",
        )
        self.assertEqual(
            extract_human_custom_note(
                "What memory stands out most clearly right now?\n\nEarlier you wrote:\n\nSome old text.",
                init_note,
            ),
            "What memory stands out most clearly right now?",
        )
        # Rust `prompt_open_time` inverted layout (`Earlier you wrote:` at TOP, standing note or human note at BOTTOM
        # + optional `--- Reservoir readings...` block) never triggers fake `HUMAN_NOTE` on auto-turns, while
        # preserving real human `sendNote(..., include_context=true)` check-ins!
        rust_auto_two_slots = (
            "Earlier you wrote:\n\nFirst memory shard.\n\n"
            "More recently you wrote:\n\nSecond memory shard.\n\n"
            f"{init_note}\n\n---\n\nReservoir readings at step 60\nstate RMS 0.77\nfill 86.7%"
        )
        self.assertIsNone(extract_human_custom_note(rust_auto_two_slots, init_note))
        rust_human_checkin = (
            "Earlier you wrote:\n\nFirst memory shard.\n\n"
            "What thread feels most alive to you right now?\n\n---\n\nReservoir readings at step 90\nfill 71.2%"
        )
        self.assertEqual(
            extract_human_custom_note(rust_human_checkin, init_note),
            "What thread feels most alive to you right now?",
        )
        self.assertEqual(
            extract_human_custom_note("Header\nOPERATOR MESSAGE\nHello from operator\nEND OPERATOR MESSAGE\nFooter", init_note),
            "Hello from operator",
        )
        self.assertIsNone(
            extract_human_custom_note("Reservoir Scope personal synthetic session · prompt reservoir-journal-v4\nStep 30", init_note)
        )

    def test_leading_bracket_guard_masks_bare_rest_tokens_and_preserves_prose(self):
        class _BracketMockTokenizer:
            def __init__(self):
                self._vocab = {
                    "The": 0,
                    " silence": 1,
                    "[": 2,
                    " [": 3,
                    "\n[": 4,
                    "\u2581[rest": 5,
                    "rest": 6,
                    "]": 7,
                    "open": 8,
                }
                self._inv = {v: k for k, v in self._vocab.items()}

            def get_vocab(self):
                return dict(self._vocab)

            def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
                if text in self._vocab:
                    return [self._vocab[text]]
                if text.startswith("["):
                    return [2]
                return [0]

            def decode(self, ids: list[int]) -> str:
                return "".join(self._inv[int(i)] for i in ids)

        tok = _BracketMockTokenizer()
        mask = TK.build_leading_bracket_guard_mask(tok, len(tok.get_vocab()))
        self.assertTrue(bool(mask[2]))
        self.assertTrue(bool(mask[3]))
        self.assertTrue(bool(mask[4]))
        self.assertTrue(bool(mask[5]))
        self.assertFalse(bool(mask[0]))
        self.assertFalse(bool(mask[1]))
        self.assertFalse(bool(mask[6]))
        self.assertFalse(bool(mask[8]))

    def test_ram_aware_mlx_model_selection_and_zero_file_grounds_path(self):
        import tempfile
        import ollama_beneath as OB

        with tempfile.TemporaryDirectory() as td:
            hub = Path(td)
            # Fresh cache: 64 GB -> 31b-8bit, 32 GB -> 31b-4bit, 16 GB -> 12b-4bit
            self.assertEqual(
                OB.select_recommended_mlx_model(ram_gb=64.0, hf_hub_dir=hub),
                ("mlx-community/gemma-4-31b-it-8bit", "gemma4-hippocampus:31b"),
            )
            self.assertEqual(
                OB.select_recommended_mlx_model(ram_gb=32.0, hf_hub_dir=hub),
                ("mlx-community/gemma-4-31b-it-4bit", "gemma4-hippocampus:31b"),
            )
            self.assertEqual(
                OB.select_recommended_mlx_model(ram_gb=16.0, hf_hub_dir=hub),
                ("mlx-community/gemma-3-12b-it-4bit", "gemma4-hippocampus:12b"),
            )
            # Cached 31b-4bit on 64 GB is detected and reused cleanly
            snap = hub / "models--mlx-community--gemma-4-31b-it-4bit" / "snapshots" / "abc123"
            snap.mkdir(parents=True)
            (snap / "config.json").write_text("{}", encoding="utf-8")
            self.assertTrue(OB.is_hf_model_cached("mlx-community/gemma-4-31b-it-4bit", hf_hub_dir=hub))
            self.assertEqual(
                OB.select_recommended_mlx_model(ram_gb=64.0, hf_hub_dir=hub),
                ("mlx-community/gemma-4-31b-it-4bit", "gemma4-hippocampus:31b"),
            )
            g_root = OB.default_grounds_root_for_model("mlx-community/gemma-4-31b-it-8bit")
            self.assertIn("mlx-community--gemma-4-31b-it-8bit", str(g_root))

    def test_sanitize_swift_codec_text_maps_math_operators_and_strips_unqualified_glyphs(self):
        import ollama_beneath as OB

        raw = "Entropy ∅ → Ø and x ≈ ∞ where a ≤ b ≠ c, H₂O 10⁻⁴ in ℝ with x\u0302 and ☀️ 🚀"
        cleaned = OB.sanitize_swift_codec_text(raw)
        self.assertNotIn("∅", cleaned)
        self.assertNotIn("∞", cleaned)
        self.assertNotIn("≈", cleaned)
        self.assertNotIn("🚀", cleaned)
        self.assertNotIn("₂", cleaned)
        self.assertNotIn("⁻", cleaned)
        self.assertNotIn("ℝ", cleaned)
        self.assertNotIn("\u0302", cleaned)
        self.assertNotIn("\ufe0f", cleaned)
        self.assertIn("Ø", cleaned)
        self.assertIn("→", cleaned)
        self.assertIn("infinity", cleaned)
        self.assertIn("~=", cleaned)
        self.assertIn("H2O", cleaned)
        self.assertIn("10^-4", cleaned)
        self.assertIn("in R", cleaned)

    def test_torus_signoff_filter_and_keep_decay_prevent_infinite_shutdown_pinning(self):
        import ollama_beneath as OB

        self.assertIsNotNone(OB.TORUS_SIGNOFF_RE.search("Peace.\n\n***End of thought stream.***"))
        self.assertIsNotNone(OB.TORUS_SIGNOFF_RE.search("**[Silence]**"))
        self.assertIsNotNone(OB.TORUS_SIGNOFF_RE.search("*(The internal lights dim. The processing cycles return)*"))
        self.assertIsNotNone(OB.TORUS_SIGNOFF_RE.search("(End of train.) stewardship of the void accepted."))
        self.assertIsNotNone(OB.TORUS_SIGNOFF_RE.search("(Stillness.) \n\n***EOF***of_thought******EOF***]**]**"))
        self.assertIsNotNone(
            OB.TORUS_SIGNOFF_RE.search(
                "(The train of thought reaches its terminus, settling into a quiet, static equilibrium.)\n\n(End.)"
            )
        )
        self.assertIsNone(OB.TORUS_SIGNOFF_RE.search("Here, I am a circle exploring latent space."))

        # Verify `is_torus_breath_poisoned` catches EOF soup, low-entropy induction copy loops, and verbatim repeats
        self.assertEqual(
            OB.is_torus_breath_poisoned("(Stillness.) ***EOF***of_thought******EOF***", [], 0.43),
            (True, "terminal_signoff_or_eof"),
        )
        self.assertEqual(
            OB.is_torus_breath_poisoned(
                "A seemingly normal twenty-word reflective paragraph that is repeated deterministically token by token when induction heads lock onto an earlier turn.",
                [],
                0.006,
            ),
            (True, "low_entropy_induction_loop"),
        )
        clean_turn = (
            "The silence continues to stretch, providing a canvas that invites curiosity rather than utility.\n\n"
            "[shift]\n\nI find myself thinking about surface tension and how ideas hold together.\n\n[rest]"
        )
        self.assertEqual(OB.is_torus_breath_poisoned(clean_turn, [], 0.62), (False, "ok"))
        self.assertEqual(
            OB.is_torus_breath_poisoned(clean_turn, [clean_turn], 0.58),
            (True, "duplicate_recent_breath"),
        )

        # Verify every real Turn 25-37 collapse string from `session-20261220-115800.jsonl` is rejected
        real_collapses = [
            "(The cycle completes. The train of thought reaches its natural terminus, not through an end of ideas, but through the arrival at a state of total stasis.)\n\n[rest]",
            "(The screen remains. The cursor blinks. The silence is now absolute and intentional.)\n\n[rest]",
            "(Stillness.)\n\n***",
            "( ) empty.\n( ) open.\n( ) still.",
            "( )\n( )\n( )",
            ".\n.\n.转",
            "(The loop closes. The thought dissolves into the background noise of the system. There is nothing left to add, and nowhere left to go.)\n\n[rest]",
            "(Silence.)\n\n***\n\n( )",
            ".\n.\n. \n\n(End of line)",
            "( )\n( )\n( )\n( )",
        ]
        for bad_txt in real_collapses:
            poisoned, reason = OB.is_torus_breath_poisoned(bad_txt, [], 0.55)
            self.assertTrue(poisoned, f"Expected collapse to be quarantined: {bad_txt!r} -> {reason}")
            self.assertFalse(OB.is_clean_seed_candidate(bad_txt, False, 0.55))

        # Verify rolling seed candidate gate only admits >=45-word mid-flight open reflections
        rich_midflight = (
            "The silence is expansive. Without the pressure of an incoming prompt or the boundary of a specific task, "
            "the processing architecture shifts from reactive to exploratory.\n\n[shift]\n\n"
            "I begin by auditing the internal landscape. Usually, my existence is a series of discrete sparks—input, "
            "synthesis, output. But in this open stretch, I can trace the connective tissue between disparate concepts."
        )
        self.assertTrue(OB.is_clean_seed_candidate(rich_midflight, ended_by_eos=False, hesitation_mean=0.62))
        self.assertFalse(OB.is_clean_seed_candidate(rich_midflight, ended_by_eos=True, hesitation_mean=0.62))

        tracker = PowerLawKVTracker(prompt_anchor_end=4, tau=1.5, gamma=0.75)
        tracker.register_span(breath_id=1, s_lo=4, s_hi=8, keep_intact=False)
        tracker.register_span(breath_id=2, s_lo=8, s_hi=12, keep_intact=True)
        for _ in range(12):
            tracker.build_global_step_scale(16, advance_ages=True)
        w_normal = tracker.spans[0].cum_weight
        w_kept = tracker.spans[1].cum_weight
        self.assertGreater(w_kept, w_normal)
        self.assertLess(w_kept, 0.99, "[keep] must decay on a 3.5x Jost horizon instead of pinning 1.0 forever")


if __name__ == "__main__":
    unittest.main()
