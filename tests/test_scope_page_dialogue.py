"""Small artificial pages only. No model files or live processes."""
import hashlib
import unittest

import numpy as np

from desktop.ReservoirScope.layer_writer.learned_memory import (
    FIT_ROWS, MAX_PAGES, PER_PAGE, History, PageReadout, Readout,
)
from probes.scope_listener import frame, notes, prefix, sample
from probes.scope_page_forks import withhold
from probes.scope_page_replay import Ledger, columns, inputs, metrics, redistribute
from probes.scope_page_results import check_draw, divergence
from probes.scope_source_swap import discriminations, fixed_words, scenario


def page(i, text, note=None):
    return dict(writer=i, text=text, note=note, sha=hashlib.sha256(text.encode()).hexdigest())


class PageTests(unittest.TestCase):
    def setUp(self):
        self.mask = np.array([False, True, True, True, False, True])
        x = np.array([1., 0., 1.], np.float32)
        y = np.array([0., 1., -1.], np.float32)
        self.x = x
        self.groups = (((x, 1), (x, 2)), ((-x, 3), (-x, 1)), ((y, 2), (-y, 3)))

    def test_pages_exclude_visible_and_partial_and_keep_the_same_sample(self):
        history = History()
        for i in range(MAX_PAGES + 3):
            history = history.accept([(i, t) for t in range(PER_PAGE + 1)], ended=True)
        history = history.accept([(-1, 0)], ended=False, token_count=2)
        groups = history.groups()
        self.assertEqual(len(groups), MAX_PAGES)
        self.assertTrue(all(len(g) == FIT_ROWS // MAX_PAGES for g in groups))
        self.assertEqual(groups[-1][-1], (MAX_PAGES + 1, PER_PAGE))
        self.assertEqual(history.groups(retained_tokens=2)[-1][-1], (MAX_PAGES + 2, PER_PAGE))
        self.assertEqual(history.examples()[1], sum(groups, ()))

    def test_scores_follow_the_cue_while_pooled_equals_existing_writer(self):
        h = PageReadout.fit(np, self.groups, self.mask)
        old = Readout.fit(np, sum(self.groups, ()), self.mask)
        x = np.stack([self.x, -self.x, h.center])
        pooled, routed, rotated, weights = h.read(np, x)
        np.testing.assert_allclose(weights.sum(1), np.ones(len(x)), atol=1e-6)
        self.assertEqual(weights.argmax(1)[:2].tolist(), [0, 1])
        self.assertFalse(np.allclose(routed[0], rotated[0]))
        np.testing.assert_allclose(routed[-1], 0.)
        for i, row in enumerate(x):
            np.testing.assert_allclose(pooled[i], old.delta(np, row)[h.columns], atol=1e-6)
            full = h.delta(np, row)
            np.testing.assert_allclose(routed[i], full[h.columns], atol=1e-6)
            np.testing.assert_allclose(full[[0, 4, 5]], 0.)
            self.assertLessEqual(np.abs(full).max(), 1.5)

    def test_ties_and_single_page_are_pooled(self):
        for groups in [(self.groups[0],), (self.groups[0], self.groups[0])]:
            h = PageReadout.fit(np, groups, self.mask)
            a, b, c, weights = h.read(np, self.x)
            np.testing.assert_allclose(a, b)
            np.testing.assert_allclose(b, c)
            np.testing.assert_allclose(weights, 1 / len(groups))

    def test_rejects_stops_invalid_boundaries_and_nonfinite_states(self):
        for groups in [((),), (self.groups[0],) * (MAX_PAGES + 1),
                       (((self.x, 1), (self.x, 4)),), (((self.x, -1), (self.x, 2)),),
                       (((self.x * np.nan, 1), (self.x, 2)),)]:
            with self.assertRaises(ValueError):
                PageReadout.fit(np, groups, self.mask)
        self.assertIsNone(PageReadout.fit(np, (), self.mask))

    def test_metrics_agree_with_direct_softmax_and_unchanged_stop_mass(self):
        z = np.array([[.3, .1, -.4, .8, -.1, .5]])
        d = np.array([[0., .9, -.2, -.8, 0., 0.]])
        y = redistribute(z, d, self.mask)
        a, b = (np.exp(v)/np.exp(v).sum() for v in (z, y))
        np.testing.assert_allclose(a[:, ~self.mask], b[:, ~self.mask], atol=1e-12)
        gain, tv, stop = metrics(z, d, self.mask, [1], [0, 4])[0]
        self.assertAlmostEqual(gain, np.log(b[0, 1]/a[0, 1]))
        self.assertAlmostEqual(tv, np.abs(a-b).sum()*.5)
        self.assertLess(stop, 1e-12)

    def test_mlx_and_numpy_route_the_same_scores(self):
        try:
            import mlx.core as mx
        except ImportError:
            self.skipTest("MLX is optional")
        left = PageReadout.fit(np, self.groups, self.mask)
        right = PageReadout.fit(mx, self.groups, self.mask)
        for query in (self.x, np.stack([self.x, -self.x, self.x * 0])):
            for a, b in zip(left.read(np, query), right.read(mx, mx.array(query)), strict=True):
                np.testing.assert_allclose(a, np.array(b), atol=2e-6)


class SpeakerTests(unittest.TestCase):
    def test_role_only_intervention_keeps_positions_and_every_other_token(self):
        table = {}
        def encode(s):
            return [table.setdefault(w, len(table)) for w in s.replace(".", " .").split()]
        for reverse in [False, True]:
            (x, i), (y, j) = [fixed_words(encode, ["stone", "glass"], reverse, first, True)
                              for first in [True, False]]
            self.assertEqual(i, j)
            self.assertEqual([(a, b) for a, b in zip(x, y, strict=True) if a != b],
                             [(872, 77091), (77091, 872)])

    def test_receipt_requires_exact_prefix_and_native_stop_or_cap(self):
        a = dict(prefix=[8], cap=2, tokens=[3], stop=106, text="3")
        b = dict(prefix=[8], cap=2, tokens=[3, 4], stop=None, text="34")
        for row in [a, b]:
            check_draw(row, [8], "Gemma", lambda ids: "".join(map(str, ids)), 2)
        self.assertEqual(divergence(a, b), 2)
        self.assertIsNone(divergence(a, a))
        for row in [dict(a, stop=None), dict(a, prefix=[4]), dict(b, stop=106), dict(a, text="4")]:
            with self.assertRaises(ValueError):
                check_draw(row, [8], "Gemma", lambda ids: "".join(map(str, ids)), 2)

    def test_stage_only_accepts_verified_note_tokens_and_preserves_silence(self):
        mask = np.array([False, True, True, True, False])
        init = Ledger().stage("opening", 1, [0, 1, 4], [1])
        dropped = init.stage("note", 2, [0, 2, 4], [2])
        self.assertNotIn(2, init.first)
        self.assertNotIn(0, dropped.first)
        # A silent note counts as exposure but supplies no writer targets.
        self.assertEqual(dropped.written(2, [], mask)["locations"], [])
        receipt = dropped.written(3, [1, 2, 3, 3, 4], mask)
        self.assertEqual(receipt["locations"], [
            (0, "opening", 1, 0), (1, "note", 2, 0), (2, "writer", 3, 2), (3, "writer", 3, 2)])
        self.assertNotIn(3, init.first)
        unclear = init.stage("note", 2, [0, 3, 4], [2])
        self.assertEqual(unclear.written(3, [3], mask)["locations"], [(0, "unresolved", 2, 1)])
        self.assertNotIn(2, unclear.first)

    def test_source_survives_echo_without_making_the_note_a_target(self):
        memory = Ledger()
        memory.observe("opening", 0, [9])
        memory.observe("note", 1, [4, 2, 9])
        rows = memory.accept(1, [2, 3, 2, 9], [0, 1, 2, 3], list("abcd"))
        self.assertEqual([e.first for e in rows], [
            ("note", 1, 1), ("writer", 1, 1), ("note", 1, 1), ("opening", 0, 0)])
        self.assertEqual(columns([rows]), ((("a", 2), ("b", 3), ("c", 2), ("d", 9)),))
        self.assertEqual(memory.accept(2, [3], [0], ["e"])[0].first, ("writer", 1, 1))

    def test_swapping_nouns_makes_no_change_to_evicted_prefix(self):
        table = {}
        def encode(s):
            return [table.setdefault(w, len(table)) for w in s.replace(".", " .").split()]
        for earlier in (True, False):
            a, b = [scenario(encode, ["stone", "glass"], earlier, swap) for swap in (False, True)]
            self.assertEqual(a[2], b[2])
            self.assertNotEqual(a[0], b[0])
            self.assertEqual(a[3], b[3][::-1])

    def test_leave_pair_out_and_reverse_order(self):
        d = np.ones((2, 2, 2, 2, 3))
        d[0, 0] = -1
        scores = discriminations(d)
        row = next(x for x in scores if x["pair"] == 1 and x["training"] == "balanced")
        self.assertEqual(row["credit"], .5)
        self.assertTrue(all(x["credit"] == 0 for x in scores if x["pair"] == 0 and x["timing"] == 0))

    def test_only_one_reply_in_view_and_no_leak_from_upcoming_note(self):
        def encode(s):
            return list(map(ord, s))
        pages = [page(1, "A"), page(2, "B", "Q"), page(3, "C", "R"), page(4, "D")]
        history = dict(opening="Z", pages=pages)
        rows = list(inputs(history, encode, "Qwen"))
        _, ids, note, _ = rows[2]
        self.assertIn(ord("Q"), ids)
        self.assertNotIn(ord("A"), ids)
        self.assertNotIn(ord("R"), withhold(ids, note))
        self.assertIn(ord("B"), withhold(ids, note))
        self.assertNotIn(ord("Q"), rows[3][1])
        with self.assertRaises(ValueError):
            withhold(ids, [12345])
        pages[1]["text"] = "altered"
        with self.assertRaises(ValueError):
            list(inputs(history, encode, "Qwen"))

    def test_listener_no_note_native_silence_and_role_ids(self):
        class Silent:
            encode = staticmethod(lambda s: list(map(ord, s)))
            decode = staticmethod(lambda ids: "".join(map(chr, ids)))

            def begin(self, ids):
                return np.array([-1e3, 0., -1e3])
        for arm, note in notes("snow").items():
            ids = prefix("Gemma", Silent.encode, "page", note)
            self.assertEqual(ids.count(frame("Gemma")[1][1]), 1 if arm == "none" else 2)
            draw = sample(Silent(), "Gemma", "page", note, 42, lambda: None)
            self.assertEqual((draw["text"], draw["tokens"], draw["stop"]), ("", [], 1))
