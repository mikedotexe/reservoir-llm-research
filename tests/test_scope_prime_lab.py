"""No model, network, or MLX required."""
import unittest

import numpy as np

from probes.scope_prime_lab import ASSISTANT, END, chain, complete
from probes.scope_prime_replay import fresh

HEADER = [11, 12]


class Driver:
    eligible = np.array([True, True, False])
    stops = (2,)
    decode = staticmethod(lambda ids: "".join(str(t) for t in ids))

    def __init__(self, replies):
        self.replies = iter(replies)
        self.starts = []

    def next(self, ids, *, first):
        if first:
            self.starts.append(ids)
            self.tokens = iter(next(self.replies))
        target = next(self.tokens)
        logits = np.full(3, -100.)
        logits[target] = 0.
        return np.array([len(ids), ids[-1]], np.float32), logits


class Mover:
    def __init__(self, events):
        self.events = iter(events)
        self.seen = []
        self.starts = []
        self.fits = []

    def request(self, *, opening):
        self.starts.append(opening)
        return dict(prime_event=next(self.events))

    def fit(self, mx, history, eligible, retained_tokens):
        self.fits.append((len(history.completed), retained_tokens))

    def observe(self, page):
        self.seen.append(page)


def pilot(replies, mover, cap=10):
    driver = Driver(replies)
    report = []
    called = chain(driver, HEADER, mover, seed=51, windows=4, calls=3, cap=cap,
                   guard=lambda: None, save=lambda arm, row: report.append(row))
    assert called == len(driver.starts)
    return report, driver.starts


class PrimeLabTests(unittest.TestCase):
    def test_no_inference_on_quiet_and_same_call_indexed_random_stream(self):
        replies = [[0, 1, 2], [1, 2], [0, 2]]
        mover = Mover([1, 0, 2, 2])
        rows, starts = pilot(replies, mover)
        plain, plain_starts = pilot(replies, None)
        self.assertEqual([r["call"] for r in rows], [1, None, 2, 3])
        self.assertNotIn("tokens", rows[1])
        self.assertEqual(starts, [HEADER, HEADER+[0, 1]+END+ASSISTANT, HEADER+[1]+END+ASSISTANT])
        self.assertEqual(starts, plain_starts)
        self.assertEqual([r["stream"] for r in rows if r["call"]], [r["stream"] for r in plain])
        self.assertEqual(rows[-1]["examples"], 2)
        self.assertEqual(mover.starts, [True, False, False, False])
        self.assertEqual(mover.fits, [(0, 0), (1, 2), (2, 1)])
        self.assertEqual(mover.seen[0][0][1], 0)
        np.testing.assert_array_equal(mover.seen[0][0][0], [len(HEADER), HEADER[-1]])
        np.testing.assert_array_equal(mover.seen[0][1][0], [1, 0])

    def test_silence_keeps_framing_without_training_and_cap_ends_pilot(self):
        mover = Mover([1, 2, 2])
        rows, starts = pilot([[2], [0, 1]], mover, cap=2)
        self.assertEqual(len(starts), 2)
        self.assertEqual(starts[-1], HEADER + END + ASSISTANT)
        self.assertTrue(rows[0]["silent"])
        self.assertEqual(rows[0]["stop"], 2)
        self.assertTrue(rows[1]["capped"])
        self.assertIsNone(rows[1]["stop"])
        self.assertEqual(mover.seen, [])

    def test_changed_draw_uses_one_uniform_and_preserves_stop_mass(self):
        class Balanced(Driver):
            def next(self, ids, *, first):
                return np.ones(2), np.array([0., 0., -4.])

        class Prefer:
            def __init__(self, sign):
                self.sign = sign

            def delta(self, mx, hidden):
                return self.sign * np.array([3., -3., 0.])

        receipt, _ = complete(Balanced([]), HEADER, 1, [51, 1], Prefer(1), Prefer(-1), lambda: None)
        self.assertEqual(receipt["checks"], 1)
        change, = receipt["changes"]
        self.assertEqual((change["sampled"], change["learned_only"]), (0, 1))
        self.assertEqual(change["u"], np.random.default_rng([51, 1]).random())
        self.assertLess(receipt["max_stop_error"], 1e-10)
        self.assertGreater(receipt["weighted_tv_sum"], receipt["native_tv_sum"])
        self.assertGreater(receipt["native_tv_sum"], 0.)
        self.assertEqual(receipt["native_changes"][0]["native"], 1)

    def test_trace_direction_and_stimulation_controls(self):
        page = [(None, 12)] * 50
        result = fresh(page, 5, "intact")
        self.assertTrue(result["hit"])
        self.assertEqual(fresh(page, 5, "reverse"), result)
        self.assertTrue(fresh(page, 5, "cut")["hit"])
        for arm in ("no_writing", "no_trace", "no_matrix", "cut_and_clear"):
            self.assertFalse(fresh(page, 5, arm)["hit"])
        other = fresh(page, 5, "other_page", [(None, 46)] * 50)
        self.assertGreater(other["elapsed"], result["elapsed"])
