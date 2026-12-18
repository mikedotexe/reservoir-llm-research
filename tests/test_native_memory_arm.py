"""The parts of research/arms/native_memory.py that need no model: text handling, the
conditions, which entries may be recalled, and the reservoir's fading memory."""
import contextlib
import importlib.util
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research", "arms"))
spec = importlib.util.spec_from_file_location("native_memory", os.path.join(ROOT, "research", "arms", "native_memory.py"))
nm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nm)

PAGE = "The tide ledger is open again. I count what the water took, and what it left.\n\nNothing here was owed to me."


class TextHandling(unittest.TestCase):
    def test_trim_cuts_back_to_a_whole_sentence(self):
        self.assertEqual(nm.trim("One whole sentence. A second one? And a frag"), "One whole sentence. A second one?")
        self.assertEqual(nm.trim('He said "stop." Then the'), 'He said "stop."')
        self.assertEqual(nm.trim("no sentence end at all"), "no sentence end at all")

    def test_lost_words_are_the_same_for_every_condition_of_a_page(self):
        a = nm.pick_words(PAGE, 0.5, "page-1")
        b = nm.pick_words(PAGE, 0.5, "page-1")
        self.assertEqual(a, b)
        self.assertNotEqual(a, nm.pick_words(PAGE, 0.5, "page-2"))
        self.assertTrue(0 < sum(lost for _, _, lost in a) < len(a))

    def test_tear_removes_exactly_the_lost_words_and_keeps_paragraphs(self):
        picks = nm.pick_words(PAGE, 0.5, "page-1")
        torn = nm.tear(PAGE, picks)
        kept = [PAGE[a:b] for a, b, lost in picks if not lost]
        self.assertEqual(torn.split(), kept)
        self.assertNotIn("  ", torn.replace("\n\n", ""))
        self.assertEqual(nm.tear(PAGE, [(a, b, False) for a, b, _ in picks]), PAGE)

    def test_conditions(self):
        self.assertEqual(nm.parse_condition("far")["kind"], "far")
        self.assertEqual(nm.parse_condition("gone")["kind"], "gone")
        self.assertEqual({v[0] for v in nm.QUESTIONS.values()}, {"ask", "quote", "words"})
        self.assertEqual(nm.parse_condition("dim:0.25"), {"name": "dim:0.25", "kind": "dim", "amount": 0.25})
        for bad in ("dim", "far:0.5", "mask:2", "whatever", "keep", "keep:breaks:3", "keep:last", "keep:last:0", "keep:some:4"):
            with self.assertRaises(SystemExit):
                nm.parse_condition(bad)
        self.assertEqual(nm.parse_condition("keep:breaks"), {"name": "keep:breaks", "kind": "keep", "which": "breaks"})
        self.assertEqual(nm.parse_condition("keep:last:8")["count"], 8)
        self.assertEqual(nm.parse_condition("keep:random:b")["count"], "b")
        self.assertEqual(nm.parse_condition("keep:crux:16"), {"name": "keep:crux:16", "kind": "keep", "which": "crux", "count": 16})
        self.assertEqual(nm.parse_condition("look:1.5:crux:16"),
                         {"name": "look:1.5:crux:16", "kind": "look", "bias": 1.5, "which": "crux", "count": 16})
        self.assertEqual(nm.parse_condition("look:-1.5:page"), {"name": "look:-1.5:page", "kind": "look", "bias": -1.5, "which": "page"})
        self.assertEqual(nm.parse_condition("look:2:breaks")["which"], "breaks")
        for bad in ("look", "look:crux:16", "look:1.5", "look:1.5:crux", "look:1.5:page:3", "keep:page", "keep:crux", "look:x:page"):
            with self.assertRaises(SystemExit):
                nm.parse_condition(bad)

    def test_a_scaling_can_be_put_somewhere_other_than_the_page(self):
        self.assertEqual(nm.parse_condition("dim:0.5:heading"),
                         {"name": "dim:0.5:heading", "kind": "dim", "amount": 0.5, "where": "heading"})
        for bad in ("dim:0.5:page", "dim:2:before", "dim:x:before", "dim:0.5:"):
            with self.assertRaises(SystemExit):
                nm.parse_condition(bad)
        # a prompt of one-character tokens: a standing text, the heading and its break, the page, a question
        text = "S" * 6 + nm.HEADING + "PAGE WORDS." + "\n\nQ"
        spans = [(i, i + 1) for i in range(len(text))]
        start = text.index("PAGE")
        p0, p1 = start, start + len("PAGE WORDS.")
        self.assertEqual(nm.heading_positions(spans, start, p0), list(range(6, p0)))
        saved = nm.locate
        nm.locate = lambda env, messages, part: (list(range(len(text))), p0, p1, spans, start)
        try:
            page = list(range(p0, p1))
            for name, positions, layers in (("dim:0.5", page, "all"), ("dim:0.5:heading", list(range(6, p0)), "all"),
                                            ("dim:0.5:before", list(range(1, p0)), "all"),
                                            ("dim:0.5:sliding", page, "sliding"), ("dim:0.5:global", page, "global")):
                ids, kw, info = nm.faded(None, "PAGE WORDS.", name, "Q", "tag")
                self.assertEqual(kw, {"read_upto": p1, "fade": {"dim": {"positions": positions, "factor": 0.5, "layers": layers}}})
                self.assertEqual(info.get("where"), name.partition(":")[2].partition(":")[2] or None)
            self.assertEqual(info["positions_scaled"], len(page))
        finally:
            nm.locate = saved

    def test_positions_kept_when_the_rest_of_a_page_is_hidden(self):
        positions = list(range(100, 112))
        pieces = ["The", " cage", ".", "\n\n", "It", " holds", "!", "”", " ", "And", " more", "."]
        words = {100, 101, 102, 104, 105, 106, 107, 109, 110, 111}        # 103 and 108 hold no part of a word
        self.assertEqual(nm.kept_positions("breaks", None, positions, words, pieces, "p"), [103, 108])
        self.assertEqual(nm.kept_positions("stops", None, positions, words, pieces, "p"), [102, 106, 111])
        self.assertEqual(nm.kept_positions("last", 3, positions, words, pieces, "p"), [109, 110, 111])
        self.assertEqual(nm.kept_positions("first", "b", positions, words, pieces, "p"), [100, 101])
        some = nm.kept_positions("random", 4, positions, words, pieces, "p")
        self.assertEqual(some, nm.kept_positions("random", 4, positions, words, pieces, "p"))
        self.assertEqual(len(some), 4)
        self.assertTrue(set(some) <= words)
        self.assertNotEqual(some, nm.kept_positions("random", 4, positions, words, pieces, "another page"))
        self.assertEqual(len(nm.kept_positions("random", 50, positions, words, pieces, "p")), 10)

    def test_positions_named_by_the_models_own_hesitation(self):
        positions = list(range(100, 112))
        pieces = ["The", " cage", ".", "\n\n", "It", " holds", "!", "”", " ", "And", " more", "."]
        words = {100, 101, 102, 104, 105, 106, 107, 109, 110, 111}
        #          The  cage   .   \n\n   It  holds   !    ”   sp   And  more   .
        hes = [0.2, 0.1, 2.5, 3.0, 0.4, 1.9, 2.2, 0.3, 0.05, 0.6, 0.0, 1.0]
        crux = nm.kept_positions("crux", 3, positions, words, pieces, "p", hes)
        self.assertEqual(crux, [102, 103, 106])                          # after the stop, at the break, after the "!"
        self.assertEqual(nm.kept_positions("chosen", 3, positions, words, pieces, "p", hes), [103, 104, 107])   # what followed each
        self.assertEqual(nm.kept_positions("fork", 2, positions, words, pieces, "p", hes), [105, 109])          # inside sentences only
        self.assertEqual(nm.kept_positions("calm", 2, positions, words, pieces, "p", hes), [108, 110])
        self.assertEqual(nm.kept_positions("crux", "b", positions, words, pieces, "p", hes), [102, 103])        # as many as the breaks
        self.assertEqual(nm.kept_positions("page", None, positions, words, pieces, "p"), positions)
        self.assertEqual(nm.kept_positions("chosen", 1, positions, words, pieces, "p", [0] * 11 + [9.0]), [111])  # nothing follows the last
        with self.assertRaises(ValueError):
            nm.kept_positions("crux", 3, positions, words, pieces, "p")

    def test_which_entries_may_be_recalled(self):
        self.assertEqual(nm.candidates(2), [0])            # only the latest exists
        self.assertEqual(nm.candidates(3), [1])            # still the latest
        self.assertEqual(nm.candidates(4), [0, 1])         # from here on, every entry but the latest
        self.assertEqual(nm.candidates(7), [0, 1, 2, 3, 4])

    def test_seeds_follow_the_open_time_arms(self):
        self.assertEqual(nm.turn_seed(20260909, 3), (20260909 + 7919 * 3) % 2**31)

    def test_every_yoked_arm_names_an_arm_that_exists(self):
        for name, spec_ in nm.ARMS.items():
            if "of" in spec_:
                self.assertIn(spec_["of"], nm.ARMS)


@unittest.skipIf(nm.np is None, "numpy is not installed")
class ReservoirMemory(unittest.TestCase):
    def test_same_seed_same_reservoir(self):
        a, b = nm.Reservoir(5), nm.Reservoir(5)
        u = nm.np.ones(5)
        self.assertTrue(nm.np.allclose(a.step(u), b.step(u)))
        self.assertFalse(nm.np.allclose(nm.Reservoir(5, seed=1).w, a.w))

    def test_an_input_fades_fastest_in_the_fast_band(self):
        np = nm.np
        marked, plain = nm.Reservoir(3), nm.Reservoir(3)
        rng = np.random.default_rng(0)
        marked.step(np.array([4.0, -4.0, 4.0]))
        plain.step(np.zeros(3))
        gap = []
        for _ in range(400):
            u = rng.normal(size=3)
            gap.append(np.abs(marked.step(u) - plain.step(u)))
        fast = slice(0, nm.BANDS[0][0])
        slow = slice(nm.BANDS[0][0] + nm.BANDS[1][0], None)
        self.assertLess(gap[40][fast].mean(), 0.2 * gap[0][fast].mean())      # gone within a few dozen tokens
        self.assertGreater(gap[40][slow].mean(), 0.5 * gap[0][slow].mean())   # still held an entry-length later
        self.assertLess(gap[-1].max(), gap[0].max())                          # and nothing grows

    def test_the_key_is_the_two_slower_bands(self):
        r = nm.Reservoir(4)
        r.step(nm.np.ones(4))
        self.assertEqual(nm.slow(r.x).shape[0], nm.BANDS[1][0] + nm.BANDS[2][0])

    def test_readout_turns_a_state_into_a_unit_direction(self):
        np = nm.np
        rng = np.random.default_rng(1)
        units = sum(k for k, _ in nm.BANDS)
        g = {"w_out": rng.normal(size=(nm.PCS + 1, units + 1)), "pc_sd": np.ones(nm.PCS),
             "pcs": np.linalg.qr(rng.normal(size=(40, nm.PCS)))[0].T}
        d = nm.echo_direction(g, rng.normal(size=units))
        self.assertAlmostEqual(float(np.linalg.norm(d)), 1.0, places=6)
        self.assertEqual(d.shape, (40,))


@unittest.skipIf(nm.np is None, "numpy is not installed")
class ChainsWithAStubModel(unittest.TestCase):
    """The chains' bookkeeping, with the model replaced by a stub that returns random states."""

    def run_chains(self, out, turns):
        import argparse
        np = nm.np
        rng = np.random.default_rng(7)
        width, units = 24, sum(k for k, _ in nm.BANDS)
        ground = os.path.join(out, "ground.npz")
        if not os.path.exists(ground):
            np.savez(ground, mu=np.zeros(width, dtype=np.float32), nu=10.0,
                     pcs=np.linalg.qr(rng.normal(size=(width, nm.PCS)))[0].T.astype(np.float32), pc_sd=np.ones(nm.PCS),
                     hes_mean=1.0, hes_sd=1.0, sur_mean=2.0, sur_sd=2.0, w_out=rng.normal(size=(nm.PCS + 1, units + 1)))
        calls = []

        def write(env, ids, max_tokens, seed, lean=None, fade=None, read_upto=None, temperature=0.7):
            calls.append({"lean": lean is not None, "fade": sorted((fade or {}).keys()), "read_upto": read_upto})
            n = 12
            states = rng.normal(size=(n, width)) + (lean / 3 if lean is not None else 0)
            return {"text": f"Entry {len(calls)} with seed {seed}. A second sentence", "tokens": n, "ended": False, "ids": [7] * n,
                    "hesitation": list(rng.random(n) * 2), "surprise": list(rng.random(n) * 4), "sink": [0.0] * n,
                    "pieces": ["x"] * n, "states": states.astype(np.float32)}

        saved = (nm.load_model, nm.write, nm.render, nm.locate)
        nm.load_model = lambda name, layer=34: argparse.Namespace(layer=layer, window=1024)
        nm.write = write
        nm.render = lambda env, messages: list(range(20))
        nm.locate = lambda env, messages, part: (list(range(50)), 10, 40, None, 0)
        try:
            nm.chains(argparse.Namespace(model="stub", layer=34, ground=ground, out=os.path.join(out, "chains"), arms=list(nm.ARMS),
                                         turns=turns, strength=0.3, dim=0.1, gain=None, fresh=5, max_tokens=20, max_hours=1.0, seed=nm.SEED))
        finally:
            nm.load_model, nm.write, nm.render, nm.locate = saved
        return calls

    def test_every_arm_advances_in_step_and_resumes(self):
        import contextlib
        import io
        import tempfile
        np = nm.np
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            calls = self.run_chains(out, 6)
            arms = {name: nm.Arm(name, os.path.join(out, "chains"), 24) for name in nm.ARMS}
            self.assertEqual(len(calls), 5 + 1 + 5 * len(nm.ARMS))        # five fresh replies; the first entry is written once
            fresh = np.load(os.path.join(out, "chains", "fresh.npz"))
            self.assertEqual(fresh["mu"].shape, (24,))
            self.assertEqual(float(fresh["replies"]), 5.0)
            means = arms["lean"].means
            self.assertEqual(means.shape, (6, 24))
            centred = (means[2] - fresh["mu"]) / np.linalg.norm(means[2] - fresh["mu"])
            self.assertTrue(np.allclose(arms["lean"].dirs[2], centred, atol=1e-5))      # directions are taken from the fresh centre
            self.assertTrue(np.allclose(arms["lean"].leans[3], arms["lean"].dirs[2], atol=1e-6))
            ground = arms["lean-ground"].means[2] / np.linalg.norm(arms["lean-ground"].means[2])   # the stub's grounding mean is zero
            self.assertTrue(np.allclose(arms["lean-ground"].dirs[2], ground, atol=1e-5))
            self.assertFalse(np.allclose(arms["lean-ground"].dirs[0], arms["lean"].dirs[0], atol=1e-3))   # one first entry, two centres
            self.assertTrue(np.allclose(arms["lean-ground"].means[0], arms["lean"].means[0]))
            for name, arm in arms.items():
                self.assertEqual([r["turn"] for r in arm.rows], [1, 2, 3, 4, 5, 6], name)
                self.assertEqual(arm.dirs.shape, (6, 24))
                self.assertEqual(arm.states.shape[0], 6)
                self.assertEqual(arm.rows[0]["text"], arms["none"].rows[0]["text"])
                bump = nm.ARMS[name].get("bump", 0)
                self.assertEqual(arm.rows[1]["text"], "Entry " + arm.rows[1]["text"].split()[1] + f" with seed {nm.turn_seed(nm.SEED, 2, bump)}.")
            self.assertTrue(all(r["returned"] == {} for r in arms["none"].rows))
            self.assertEqual([r["returned"]["source_turn"] for r in arms["lean"].rows[1:]], [1, 2, 3, 4, 5])
            self.assertEqual(arms["page"].rows[3]["returned"]["page"], "intact")
            self.assertEqual(arms["far-page"].rows[3]["returned"]["page"], "far")
            for name in ("choose-near", "choose-far", "lean-random"):
                for r in arms[name].rows[3:]:                             # from the fourth turn the latest entry is not a candidate
                    self.assertLess(r["returned"]["source_turn"], r["turn"] - 1, name)
            near, far = arms["choose-near"].rows[5]["returned"], arms["choose-far"].rows[5]["returned"]
            self.assertEqual(near["likeness"][str(near["source_turn"])], max(near["likeness"].values()))
            self.assertEqual(far["likeness"][str(far["source_turn"])], min(far["likeness"].values()))
            self.assertTrue(np.allclose(arms["echo-yoked"].leans[1:], arms["echo"].leans[1:]))
            self.assertNotEqual([r["seed"] for r in arms["echo-yoked"].rows[1:]], [r["seed"] for r in arms["echo"].rows[1:]])
            self.assertEqual([r["seed"] for r in arms["lean"].rows], [r["seed"] for r in arms["none"].rows])
            tail = arms["lean-tail-6"]
            self.assertTrue(np.allclose(tail.leans[1], tail.dirs[0], atol=1e-6))       # turn 2: nothing had been passed yet
            carried = tail.dirs[1] + 0.6 * tail.leans[1]                                # turn 3: the last entry, and what was passed before
            self.assertTrue(np.allclose(tail.leans[2], carried / np.linalg.norm(carried), atol=1e-5))
            self.assertEqual([r["returned"].get("tail") for r in tail.rows[1:]], [0.6] * 5)
            self.assertLess(tail.rows[3]["returned"]["cos_previous_entry"], 1.0)        # no longer the last entry alone
            self.assertNotIn("tail", arms["lean"].rows[2]["returned"])
            soft = [r["returned"]["strength"] for r in arms["lean-soft"].rows[1:]]
            self.assertTrue(all(abs(v - 0.225) < 1e-9 for v in soft))
            self.assertTrue(np.allclose(np.linalg.norm(arms["echo"].leans[1:], axis=1), 1.0, atol=1e-5))
            strengths = [r["returned"]["strength"] for r in arms["regulated"].rows[1:]]
            self.assertTrue(all(0.15 - 1e-9 <= v <= 0.42 + 1e-9 for v in strengths))
            self.assertGreater(len(set(strengths)), 1)                    # the calibrated gain moves it
            kinds = {(c["lean"], tuple(c["fade"]), c["read_upto"] is not None) for c in calls}
            self.assertIn((False, ("hide",), True), kinds)                # far-page
            self.assertIn((False, ("dim",), True), kinds)                 # dim-page
            self.assertIn((False, (), True), kinds)                       # page
            self.assertIn((True, (), False), kinds)                       # the lean arms
            for name, arm in arms.items():                               # every token the reservoir heard is kept, entry by entry
                self.assertEqual(list(arm.heard_ends), [12, 24, 36, 48, 60, 72], name)
                self.assertEqual(arm.heard.shape, (72, nm.PCS + 2))
                self.assertEqual(arm.rows[3]["ids"], [7] * 12)
            self.assertTrue(np.allclose(arms["page"].heard[:12], arms["none"].heard[:12]))    # the shared first entry was heard alike
            for name in ("heard.npy", "heard_ends.npy"):                  # an arm begun before this was kept: its old entries add none
                os.remove(os.path.join(out, "chains", "echo", name))
            before = [r["text"] for r in arms["lean"].rows]
            more = self.run_chains(out, 8)                                # resume: two more turns for every arm
            self.assertEqual(len(more), 2 * len(nm.ARMS))
            again = nm.Arm("lean", os.path.join(out, "chains"), 24)
            self.assertEqual([r["text"] for r in again.rows[:6]], before)
            self.assertEqual(len(again.rows), 8)
            self.assertEqual(list(again.heard_ends), [12, 24, 36, 48, 60, 72, 84, 96])
            old = nm.Arm("echo", os.path.join(out, "chains"), 24)
            self.assertEqual(list(old.heard_ends), [0, 0, 0, 0, 0, 0, 12, 24])
            self.assertEqual(old.heard.shape, (24, nm.PCS + 2))


@unittest.skipIf(nm.np is None, "numpy is not installed")
class DepthWithAStubModel(unittest.TestCase):
    """The layer protocol's bookkeeping, with the model replaced by stubs."""

    def run_depth(self, out, layers, calls):
        import argparse
        np = nm.np
        width = 12
        rng = np.random.default_rng(11)
        ground = os.path.join(out, "ground.npz")
        if not os.path.exists(ground):
            np.savez(ground, mu=np.full(width, 0.5, dtype=np.float32), nu=10.0)
        entries = {tuple(nm.GROUND_TURNS): [{"id": f"g:{i}", "arm": "a", "turn": i, "text": f"grounding entry {i}"} for i in range(6)],
                   tuple(nm.SOURCE_TURNS): [{"id": f"s:{i}", "arm": "a", "turn": i, "text": f"source entry {i}"} for i in range(4)]}

        def read_ids(env, body, layers_asked):
            seed = sum(body) % 9973                                    # the same ids give the same states
            r = np.random.default_rng(seed)
            return {L: (r.normal(size=(5, width)) + L).astype(np.float32) for L in layers_asked}

        def write(env, ids, max_tokens, seed, lean=None, fade=None, read_upto=None, temperature=0.7, lean_layer=None):
            calls.append({"layer": lean_layer, "norm": None if lean is None else float(np.linalg.norm(lean)), "lean": lean})
            n = 6
            return {"text": f"Written entry {len(calls)}. Another sentence", "tokens": n, "ended": False, "ids": [len(calls)] * n,
                    "hesitation": [1.0] * n, "surprise": [2.0] * n, "sink": [0.0] * n, "pieces": ["x"] * n,
                    "states": rng.normal(size=(n, width)).astype(np.float32)}

        tok = argparse.Namespace(encode=lambda text, add_special_tokens=False: [ord(c) for c in text])
        saved = (nm.load_model, nm.write, nm.render, nm.read_ids, nm.corpus, nm.prepared)
        nm.load_model = lambda name, layer=34: argparse.Namespace(layer=layer, tokenizer=tok)
        nm.write, nm.read_ids = write, read_ids
        nm.render = lambda env, messages: list(range(20))
        nm.corpus = lambda root, turns: [dict(e) for e in entries[tuple(turns)]]
        nm.prepared = lambda env, text, max_tokens: text
        try:
            nm.depth(argparse.Namespace(model="stub", layer=34, ground=ground, out=os.path.join(out, "depth"), corpus="unused",
                                        layers=layers, strengths=[0.2, 0.4], sources=3, only=[], ground_tokens=320,
                                        max_tokens=20, seeds=[nm.SEED]))
        finally:
            nm.load_model, nm.write, nm.render, nm.read_ids, nm.corpus, nm.prepared = saved

    def test_one_trial_per_layer_strength_and_source_and_a_rerun_adds_none(self):
        import contextlib
        import io
        import json
        import tempfile
        np = nm.np
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            calls = []
            self.run_depth(out, [7, 19, 34], calls)
            self.assertEqual(len(calls), 1 + 3 * 2 * 3)                    # nothing added once; layers x strengths x sources
            self.assertEqual(calls[0]["layer"], None)
            self.assertIsNone(calls[0]["lean"])
            z = np.load(os.path.join(out, "depth", "depth.npz"))
            self.assertEqual([int(v) for v in z["layers"]], [7, 19, 34])
            for c in calls[1:]:                                           # each lean is strength x that layer's own norm
                self.assertIn(round(c["norm"] / float(z[f"nu_{c['layer']}"]), 4), (0.2, 0.4))
            first = calls[1]                                              # layer 7, strength 0.2, the first source: its direction at layer 7
            want = z["src_7"][0] - z["mu_7"]
            self.assertTrue(np.allclose(first["lean"] / np.linalg.norm(first["lean"]), want / np.linalg.norm(want), atol=1e-5))
            with open(os.path.join(out, "depth", "trials-depth.jsonl"), encoding="utf-8") as f:
                rows = [json.loads(line) for line in f]
            self.assertEqual(len(rows), 19)
            self.assertEqual({r["added_at"] for r in rows}, {None, 7, 19, 34})
            self.assertEqual({r["read_at"] for r in rows}, {34})
            self.assertEqual(set(rows[1]["cos_sources"]), {"s:0", "s:1", "s:2", "s:3"})      # every source is a candidate
            self.assertNotEqual(rows[1]["cos_sources"], rows[1]["cos_sources_while_writing"])
            again = []
            self.run_depth(out, [7, 19, 34], again)                       # a rerun finds every trial done
            self.assertEqual(again, [])
            with self.assertRaises(SystemExit):                           # a layer the stored grounding lacks is refused
                self.run_depth(out, [7, 25], again)



class Dimensions(unittest.TestCase):
    """December 17: the number of directions and the size of the reservoir's bands are options of
    `ground`, read back from the ground file by every later step; the defaults are as built."""

    def tearDown(self):
        nm.set_dimensions(nm.DEFAULT_PCS, nm.DEFAULT_BANDS[0][0])

    def test_the_defaults_are_the_instrument_as_built(self):
        self.assertEqual(nm.PCS, 16)
        self.assertEqual(nm.BANDS, ((32, 0.3), (32, 0.03), (32, 0.003)))
        self.assertEqual((nm.DEFAULT_PCS, nm.DEFAULT_BANDS), (nm.PCS, nm.BANDS))

    def test_set_dimensions_sizes_the_reservoir_and_keeps_the_leaks(self):
        nm.set_dimensions(64, 128)
        self.assertEqual(nm.PCS, 64)
        self.assertEqual(nm.BANDS, ((128, 0.3), (128, 0.03), (128, 0.003)))
        r = nm.Reservoir(nm.PCS + 2)
        self.assertEqual(r.w.shape, (384, 384))
        self.assertEqual(r.w_in.shape, (384, 66))
        self.assertEqual(nm.slow(r.x).shape[0], 256)
        x = r.step(nm.np.ones(66))
        self.assertEqual(x.shape, (384,))
        with self.assertRaises(SystemExit):
            nm.set_dimensions(0)
        with self.assertRaises(SystemExit):
            nm.set_dimensions(None, 2)

    def test_a_ground_file_carries_its_dimensions_and_an_old_one_reads_as_before(self):
        import tempfile
        np = nm.np
        with tempfile.TemporaryDirectory() as d:
            base = {"mu": np.zeros(12, dtype=np.float32), "nu": 1.0, "pc_sd": np.ones(8), "hes_mean": 0.0, "hes_sd": 1.0,
                    "sur_mean": 0.0, "sur_sd": 1.0}
            np.savez(os.path.join(d, "wide.npz"), pcs=np.eye(8, 12, dtype=np.float32), band_units=40, **base)
            g = nm.load_ground(os.path.join(d, "wide.npz"))
            self.assertEqual((nm.PCS, nm.BANDS[0][0], nm.BANDS[2]), (8, 40, (40, 0.003)))
            self.assertEqual(float(g["band_units"]), 40.0)
            np.savez(os.path.join(d, "old.npz"), pcs=np.eye(16, 20, dtype=np.float32), **dict(base, mu=np.zeros(20, dtype=np.float32), pc_sd=np.ones(16)))
            nm.load_ground(os.path.join(d, "old.npz"))
            self.assertEqual((nm.PCS, nm.BANDS), (16, ((32, 0.3), (32, 0.03), (32, 0.003))))

    def test_per_arm_spreads_entries_over_an_arms_turns_and_the_default_keeps_the_fixed_turns(self):
        import json
        import tempfile
        long = " ".join(["word"] * 95)
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "open-time-a-gemma4-12b"))
            os.makedirs(os.path.join(d, "open-time-noise-gemma4-12b"))
            with open(os.path.join(d, "open-time-a-gemma4-12b", "entries.jsonl"), "w") as f:
                for t in range(1, 41):
                    f.write(json.dumps({"turn": t, "reply": long if t != 5 else "short"}) + "\n")
            with open(os.path.join(d, "open-time-noise-gemma4-12b", "entries.jsonl"), "w") as f:
                f.write(json.dumps({"turn": 8, "reply": long}) + "\n")
            fixed = nm.corpus(d, nm.GROUND_TURNS)
            self.assertEqual([e["turn"] for e in fixed], [8, 20, 33])
            spread = nm.corpus(d, nm.GROUND_TURNS, per_arm=6)
            self.assertEqual(len(spread), 6)
            self.assertNotIn(5, [e["turn"] for e in spread])
            self.assertEqual({e["arm"] for e in spread}, {"open-time-a-gemma4-12b"})
            self.assertEqual(len(nm.corpus(d, nm.GROUND_TURNS, per_arm=100)), 39)


class GroundAtTwoSizes(unittest.TestCase):
    """One reading of the grounding entries, fitted at the default size and again at another
    (--also), with a stub in place of the model."""

    def test_one_reading_gives_two_ground_files_and_the_default_one_is_as_before(self):
        import argparse
        import json
        import tempfile
        np = nm.np
        rng = np.random.default_rng(3)
        width = 48
        saved = (nm.load_model, nm.read_entry, nm.prepared, nm.corpus)
        texts = [f"entry {i}" for i in range(40)]

        def read_entry(env, text):
            i = texts.index(text)
            n = 60 + i % 7
            base = rng.normal(size=width) * 3
            return {"states": (base + rng.normal(size=(n, width))).astype(np.float32),
                    "hesitation": list(rng.random(n)), "surprise": list(rng.random(n) * 4), "tokens": n}

        try:
            nm.load_model = lambda name, layer=34: argparse.Namespace(layer=layer)
            nm.read_entry = read_entry
            nm.prepared = lambda env, text, max_tokens: text
            nm.corpus = lambda root, turns, per_arm=None: [{"id": f"a{i % 4}:{i}", "arm": f"a{i % 4}", "turn": i, "text": t}
                                                         for i, t in enumerate(texts)]
            with tempfile.TemporaryDirectory() as d:
                a = argparse.Namespace(model="stub", layer=34, seed=7, max_tokens=300, corpus=d, out=os.path.join(d, "g16"),
                                       ridge=1.0, vectors=None, directions=16, units=32, per_arm=None,
                                       also=[f"30:48:{os.path.join(d, 'g30')}"])
                with contextlib.redirect_stdout(io.StringIO()):
                    nm.ground(a)
                g16 = nm.load_ground(os.path.join(d, "g16", "ground.npz"))
                self.assertEqual((nm.PCS, nm.BANDS[0][0]), (16, 32))
                self.assertNotIn("band_units", g16)
                self.assertEqual(g16["pcs"].shape, (16, width))
                self.assertEqual(g16["w_out"].shape, (17, 97))
                g30 = nm.load_ground(os.path.join(d, "g30", "ground.npz"))
                self.assertEqual((nm.PCS, nm.BANDS[0][0]), (30, 48))
                self.assertEqual(g30["pcs"].shape, (30, width))
                self.assertEqual(g30["w_out"].shape, (31, 145))
                # the same reading: the first 16 directions agree, up to sign, and the centre is one
                self.assertTrue(np.allclose(np.abs(np.sum(g16["pcs"] * g30["pcs"][:16], axis=1)), 1, atol=1e-4))
                self.assertTrue(np.array_equal(g16["mu"], g30["mu"]))
                with open(os.path.join(d, "g30", "ground.json")) as f:
                    meta = json.load(f)
                self.assertEqual((meta["directions"], meta["reservoir"]["units"], meta["reservoir"]["inputs"]), (30, 144, 32))
                # too few entries for the directions asked: refused before any reading
                a.directions, a.also = 40, []
                with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                    nm.ground(a)
        finally:
            nm.load_model, nm.read_entry, nm.prepared, nm.corpus = saved
            nm.set_dimensions(nm.DEFAULT_PCS, nm.DEFAULT_BANDS[0][0])

if __name__ == "__main__":
    unittest.main()
