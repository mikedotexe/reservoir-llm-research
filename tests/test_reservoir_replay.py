"""probes/reservoir_replay.py: the replayed reservoirs and their scoring, on made-up streams."""
import importlib.util
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAVE_NUMPY = importlib.util.find_spec("numpy") is not None
if HAVE_NUMPY:
    sys.path.insert(0, os.path.join(ROOT, "probes"))
    sys.path.insert(0, os.path.join(ROOT, "research", "arms"))
    import numpy as np
    import native_memory as nm
    import reservoir_replay as rr


@unittest.skipUnless(HAVE_NUMPY, "numpy is not installed")
class Candidates(unittest.TestCase):
    def test_the_default_candidate_is_the_runners_reservoir(self):
        rng = np.random.default_rng(1)
        ours, theirs = rr.Esn(), nm.Reservoir(nm.PCS + 2)
        x = ours.start()
        for u in rng.normal(size=(50, nm.PCS + 2)):
            x = ours.step(x, u)
            theirs.step(u)
        self.assertTrue(np.allclose(x, theirs.x, atol=1e-12))

    def test_a_running_average_is_one(self):
        c = rr.Ema([0.5, 0.1], n_in=3)
        x = c.start()
        for _ in range(200):
            x = c.step(x, np.array([1.0, -2.0, 0.5]))
        self.assertTrue(np.allclose(x, [1.0, -2.0, 0.5, 1.0, -2.0, 0.5], atol=1e-6))
        self.assertEqual(c.size, 6)

    def test_a_leak_that_follows_hesitation_takes_more_in_when_the_model_is_undecided(self):
        u = np.zeros(nm.PCS + 2)
        u[0] = 1.0
        calm, torn = u.copy(), u.copy()
        calm[rr.HES], torn[rr.HES] = -1.5, 1.5
        opens = rr.Ema([0.01], beta=1.0)
        self.assertGreater(opens.step(opens.start(), torn)[0], 10 * opens.step(opens.start(), calm)[0])
        same = rr.Ema([0.01])
        self.assertAlmostEqual(same.step(same.start(), torn)[0], same.step(same.start(), calm)[0])

    def test_adaptation_brings_every_units_output_to_the_width_asked_for(self):
        rng = np.random.default_rng(2)
        stream = rng.normal(size=(6000, 4))
        for scale in (0.05, 5.0):                              # a reservoir driven far too weakly, and far too hard
            c = rr.Esn(((30, 1.0),), n_in=4, seed=5, in_scale=scale)

            def spread(c):
                x, ys = c.start(), []
                for u in stream[:1500]:
                    x = c.step(x, u)
                    ys.append(x.copy())
                return float(np.median(np.std(ys, axis=0)))

            before = spread(c)
            c.adapt([stream], sigma=0.2, eta=0.002)
            after = spread(c)
            self.assertGreater(abs(before - 0.2), 0.1, scale)
            self.assertLess(abs(after - 0.2), 0.06, scale)

    def test_a_tokens_level_is_its_arms_mean_or_its_own_entrys(self):
        h = np.array([1.0, 1.0, 3.0, 3.0, 3.0, 5.0])
        self.assertTrue(np.allclose(rr.levels(h, [2, 5], within=False), [h.mean()] * 6))
        self.assertTrue(np.allclose(rr.levels(h, [2, 5], within=True), [1.0, 1.0, 3.0, 3.0, 3.0, h.mean()]))
        self.assertTrue(np.allclose(rr.levels(h, [2, 9], within=True), [1.0, 1.0, 3.5, 3.5, 3.5, 3.5]))   # an end past the stream stops at it

    def test_states_are_taken_at_entry_ends(self):
        stream = np.arange(40, dtype=float).reshape(10, 4)
        at_ends, sampled = rr.run(rr.Ema([1.0], n_in=4), stream, [3, 7, 10], every=5)
        self.assertTrue(np.allclose(at_ends, stream[[2, 6, 9]]))
        self.assertTrue(np.allclose(sampled, stream[[0, 5]]))


@unittest.skipUnless(HAVE_NUMPY, "numpy is not installed")
class Scoring(unittest.TestCase):
    def arms(self, noise, lag=0):
        rng = np.random.default_rng(3)
        mix = rng.normal(size=(16, 24))
        feats, targets = {}, {}
        for a in "abcde":
            y = rng.normal(size=(30, 16)) + rng.normal(size=16) * 5            # an arm's own offset earns nothing
            source = np.roll(y, lag, axis=0)
            feats[a] = source @ mix + rng.normal(size=(30, 24)) * noise + rng.normal(size=24) * 9
            targets[a] = y
        return feats, targets

    def test_a_state_that_holds_the_entry_scores_and_one_that_does_not_does_not(self):
        feats, targets = self.arms(noise=0.01)
        found = rr.score(feats, targets, lags=(0, 1))
        self.assertGreater(found[0][0], 0.95)
        self.assertGreater(found[0][1], 0.95)
        self.assertLess(found[1][0], 0.1)                                      # nothing of the entry before
        noise, targets = self.arms(noise=300.0)
        self.assertLess(rr.score(noise, targets, lags=(0,))[0][0], 0.1)

    def test_a_state_that_holds_the_entry_before_scores_at_lag_one(self):
        feats, targets = self.arms(noise=0.01, lag=1)
        found = rr.score(feats, targets, lags=(0, 1), warm=2)
        self.assertGreater(found[1][0], 0.9)
        self.assertLess(found[0][0], 0.1)

    def test_groups_of_arms_can_be_held_out_together(self):
        feats, targets = self.arms(noise=0.01)
        found = rr.evaluate([(["a", "b"], feats), (["c", "d", "e"], feats)], targets, lags=(0,))
        self.assertGreater(found[0][0], 0.95)
        self.assertEqual(found[0][2], 5 * 28)                                  # every arm tried once, two entries of each heard first


@unittest.skipUnless(HAVE_NUMPY, "numpy is not installed")
class TheBenchmark(unittest.TestCase):
    def test_tenth_order_recurrence(self):
        u, y = rr.narma10(60, np.random.default_rng(4))
        self.assertTrue(np.all(y[:10] == 0))
        k = 30
        self.assertAlmostEqual(y[k + 1], 0.3 * y[k] + 0.05 * y[k] * y[k - 9:k + 1].sum() + 1.5 * u[k - 9] * u[k] + 0.1)
        self.assertTrue(0 <= u.min() and u.max() <= 0.5)


if __name__ == "__main__":
    unittest.main()
