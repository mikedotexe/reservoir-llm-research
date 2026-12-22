"""Open page's optional learned read, including its two local controls."""

import unittest

import numpy as np

from desktop.ReservoirScope.layer_writer.learned_memory import (
    FIT_ROWS, MAX_PAGES, PER_PAGE, History, Readout,
)
from desktop.ReservoirScope.layer_writer.memory_flow import (
    TokenWindow, memory_snapshot, redistribute_content, witnessed_sample,
)


class LearnedMemoryTests(unittest.TestCase):
    def test_only_older_completed_pages_and_no_learning_from_silence(self):
        initial = History()
        capped = initial.accept([1, 2], ended=False)
        self.assertEqual(capped.examples(), (0, ()))
        first = capped.accept([3], ended=True)
        self.assertEqual(first.examples(), (0, ()))
        second = first.accept([4], ended=False)
        self.assertEqual(second.examples(), (0, ()))
        closed = second.close_partial()
        self.assertEqual(closed.examples(), (1, (1, 2, 3)))
        self.assertIs(closed.close_partial(), closed)
        self.assertEqual(first.completed, ((1, 2, 3),))
        self.assertEqual(initial.completed, ())

    def test_aged_pages_have_a_bounded_balanced_sample(self):
        history = History()
        for n in range(MAX_PAGES + 5):
            history = history.accept([(n, i) for i in range(PER_PAGE * 2)], ended=True)
        pages, examples = history.examples()
        self.assertEqual(pages, MAX_PAGES)
        self.assertLessEqual(len(examples), FIT_ROWS)
        self.assertEqual(examples[0], (4, 0))
        self.assertEqual(examples[-1], (MAX_PAGES + 3, 2 * PER_PAGE - 1))
        for n in range(4, MAX_PAGES + 4):
            self.assertEqual(sum(k == n for k, _ in examples), FIT_ROWS // MAX_PAGES)

    def test_full_eviction_releases_a_page_during_a_long_continuation(self):
        history = History().accept([1, 2], ended=True)
        history = history.accept([8], ended=False, token_count=8)
        self.assertEqual(history.examples(retained_tokens=9), (0, ()))
        self.assertEqual(history.examples(retained_tokens=8), (1, (1, 2)))
        self.assertEqual(history.examples(retained_tokens=0), (1, (1, 2)))

    def test_actual_token_window_preserves_a_note_capped_reply_and_silence(self):
        w = TokenWindow((1, 2), [
            ((), False, (99, 98)), ((8, 9), True, (5,)), ((), False, (6,)),
            ((3,), False, ()),
        ])
        self.assertTrue(w.keep_latest_reply())
        def begin():
            return w.begin([3], note=False, limit=60, reserve=20)[0]
        self.assertEqual(begin(), [1, 2, 8, 9, 5, 6, 3, 3])
        self.assertFalse(w.keep_latest_reply())
        w.accept([7])
        self.assertTrue(w.keep_latest_reply())
        self.assertEqual(begin(), [1, 2, 7, 3])

    def test_invalid_readout_never_scores_stops_or_bad_states(self):
        mask = np.array([False, True])
        self.assertIsNone(Readout.fit(np, [(np.ones(2), 1)], mask))
        for t, v in ((0, 1), (-1, 1), (2, 1), (1, np.nan)):
            with self.assertRaises(ValueError):
                Readout.fit(np, [(np.array([v, 1]), t)] * 2, mask)

    def test_factored_readout_matches_direct_ridge_including_unseen_words(self):
        rng = np.random.default_rng(6123)
        rows = rng.normal(size=(19, 7)).astype(np.float32)
        labels = rng.choice([1, 3, 6, 7], size=len(rows))
        mask = np.array([False, True, False, True, False, True, True, True])
        # Solve in feature space, independently of the writer's dual fit
        # and compressed vocabulary. Include cues that were never trained.
        center = rows.mean(axis=0)
        features = rows - center
        features /= np.linalg.norm(features, axis=1, keepdims=True)
        targets = np.eye(len(mask))[labels]
        weights = np.linalg.solve(features.T @ features + np.eye(rows.shape[1]),
                                  features.T @ targets)
        head = Readout.fit(np, list(zip(rows, labels)), mask)
        for x in [*rows, center, rng.normal(size=rows.shape[1])]:
            delta = head.delta(np, x)
            cue = (x - center) / max(1e-8, np.linalg.norm(x - center))
            expected = np.clip(3.0 * (cue @ weights), -1.5, 1.5)
            np.testing.assert_allclose(delta, expected, atol=1e-6)

    def test_only_publish_verified_in_range_positions(self):
        m = dict(read_steps=7, learned_draw_checks=7, learned_draw_changes=2)
        items = [dict(step=0, muted_id=73), dict(step=6, muted_id=42)]
        def snap():
            return memory_snapshot(dict(underneath=dict(after_response=dict(
                one_invitation=1, open_page=1, learned_memory=1,
                memory=m, learned_changed_draws=items))))
        self.assertEqual(snap()["learned_changed_positions"], [1, 7])
        self.assertNotIn("muted_id", str(snap()))
        for step in (0, -1, 7, True):
            items[1]["step"] = step
            self.assertNotIn("learned_changed_positions", snap())
        m["learned_draw_checks"] = 6
        self.assertNotIn("learned_draw_checks", snap())

    def test_mlx_matches_both_control_streams_and_preserves_stop_mass(self):
        try:
            import mlx.core as mx
            from mlx_lm.sample_utils import make_sampler
        except ImportError:
            self.skipTest("MLX test environment required")
        sample = make_sampler(temp=1., top_p=1., top_k=0)
        mask = np.array([False, True, True, True, False])
        x = np.array([1., -1.], np.float32)
        head = Readout.fit(mx, [(x, 1), (-x, 3)] * 4, mask)
        extra = head.delta(mx, mx.array(x))
        native = mx.array([-1., .1, .2, .3, -2.])
        h6 = mx.array([0., -.2, .3, .4, 0.])
        baseline, _ = redistribute_content(mx, native, h6, mx.array(mask), 1.)
        learned, _ = redistribute_content(mx, native, h6 + extra, mx.array(mask), 1.)
        np.testing.assert_allclose(np.array(mx.softmax(native))[~mask],
                                   np.array(mx.softmax(learned))[~mask], atol=1e-6)

        def logp(a):
            return a[None, :] - mx.logsumexp(a)
        def stream(a):
            mx.random.seed(241)
            return [sample(logp(a)).item() for _ in range(64)]
        live, off, usual = map(stream, (learned, native, baseline))
        state = mx.random.state[0].tolist()
        self.assertNotEqual(live, usual)
        mx.random.seed(241)
        for triple in zip(live, off, usual):
            t, witness = witnessed_sample(mx, sample, logp(learned), native[None, :], 1., baseline[None, :])
            self.assertEqual(t.item(), triple[0])
            self.assertEqual(tuple(i.item() for i in witness), triple)
        self.assertEqual(mx.random.state[0].tolist(), state)
