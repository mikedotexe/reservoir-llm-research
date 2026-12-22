"""A leader is not a sampled alternative. Scope's status never carries raw tokens."""
import unittest
from types import SimpleNamespace
import numpy as np

from desktop.ReservoirScope.layer_writer.memory_flow import DrawEvidence, memory_snapshot, witnessed_sample


class DrawChecks(unittest.TestCase):
    def test_same_leader_can_have_changed_sample_and_reverse(self):
        e = DrawEvidence()
        for step in range(10):
            self.assertEqual(e.observe(step, 9, (np.array(9), np.array(4)), 1, 1), 4)
        self.assertEqual(e.observe(10, 1, (np.array(1), np.array(1)), 8, 1), 1)
        self.assertEqual(e.summary(11), dict(draw_changes=10, draw_checks=11))
        self.assertEqual(len(e.examples), 8)
        self.assertEqual(e.examples[0],dict(step=0,sampled_id=9,muted_id=4,before_id=1,after_id=1))

    def test_missing_mismatched_or_partial_never_means_zero(self):
        e = DrawEvidence()
        self.assertEqual(e.summary(0), {})
        e.observe(0, 2, (np.array(2), np.array(2)), 1, 3)
        self.assertEqual(e.summary(2), {})
        self.assertEqual(e.summary(1)["draw_changes"],0)
        self.assertIsNone(e.observe(1, 2, (np.array(3), np.array(2)), 1, 3))
        self.assertEqual(e.summary(1), {})
        self.assertIsNone(e.observe(2, 2, (), 1, 3))

    def test_counts_only(self):
        for n,m in [(5,0),(4,0),(5,6),(False,0),(5,-1),(5,True)]:
            row = {"underneath":{"after_response":{"changed_draws":[{"muted_id":56}],"memory":
                   dict(read_steps=5,draw_checks=n,draw_changes=m)}}}
            summary = memory_snapshot(row)
            self.assertNotIn("changed_draws",summary)
            self.assertEqual("draw_changes" in summary, n==5 and type(m) is int and m==0)

    def test_greedy_and_unknown_random_backend(self):
        mx = SimpleNamespace(argmax=np.argmax, random=SimpleNamespace())
        def sample(x):
            return np.argmax(x,axis=-1)
        a,b = np.array([[0,2]]),np.array([[3,0]])
        t,pair = witnessed_sample(mx,sample,a,b,0.)
        self.assertEqual((int(t.item()),*pair),(1,1,0))
        t,pair = witnessed_sample(mx,sample,a,b,1.)
        self.assertEqual((t.item(),pair),(1,()))

    def test_mlx_matches_full_stream(self):
        try:
            import mlx.core as mx
            from mlx_lm.sample_utils import make_sampler
        except ImportError:
            self.skipTest("MLX test environment required")
        for temperature in (0.,.7,1.,1.2):
            sampler = make_sampler(temp=temperature, top_p=1., top_k=0)
            rng = np.random.default_rng(31)
            original = [mx.array(rng.normal(size=(1,512)).astype(np.float32)) for _ in range(48)]
            live = [a if j%3==0 else -a for j,a in enumerate(original)]
            def logp(x):
                return x-mx.logsumexp(x,axis=-1,keepdims=True)
            def baseline(arrays):
                mx.random.seed(430179178)
                return [int(sampler(logp(x)).item()) for x in arrays], mx.random.state[0].tolist()
            actual, end = baseline(live)
            off, _ = baseline(original)
            mx.random.seed(430179178)
            for j,(a,b) in enumerate(zip(live,original)):
                choice,pair = witnessed_sample(mx,sampler,logp(a),b,temperature)
                mx.eval(choice,*pair)
                self.assertEqual((choice.item(),pair[0].item(),pair[1].item()),(actual[j],actual[j],off[j]))
            self.assertEqual(mx.random.state[0].tolist(),end)
