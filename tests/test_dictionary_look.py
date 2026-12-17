"""research/arms/dictionary_look.py: its bookkeeping with a stub model and a dictionary the test
writes, and (where MLX is installed) its taps on a very small Gemma 3 with random weights."""
import argparse
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research", "arms"))
import dictionary_look as dl  # noqa: E402
import feature_dictionary as fd  # noqa: E402

HAVE_NUMPY = importlib.util.find_spec("numpy") is not None
HAVE_MLX = importlib.util.find_spec("mlx") is not None and importlib.util.find_spec("mlx_lm") is not None
WIDTH = 6


def write_dictionary(np, folder):
    """Six axis features and one diagonal, as in the dictionary reader's own test."""
    os.makedirs(folder)
    features = WIDTH + 1
    w_dec = np.vstack([np.eye(WIDTH), np.full((1, WIDTH), 1 / np.sqrt(WIDTH))]).astype(np.float32)
    fd.write_safetensors(os.path.join(folder, "params.safetensors"), {
        "w_enc": w_dec.T.copy(), "b_enc": np.zeros(features, dtype=np.float32),
        "threshold": np.array([0.5] * WIDTH + [9.0], dtype=np.float32), "w_dec": w_dec, "b_dec": np.zeros(WIDTH, dtype=np.float32)})
    fd.write_safetensors(os.path.join(folder, "examples.safetensors"), {
        "feature_frequencies": np.linspace(0, 0.6, features), "top_tokens": np.tile(np.arange(10, dtype=np.int32), (features, 1)),
        "bottom_tokens": np.tile(np.arange(10, 20, dtype=np.int32), (features, 1)), "activations": np.ones((features, 5), dtype=np.float32),
        "seq_ids": np.tile(np.arange(5, dtype=np.int64) % 3, (features, 1)), "positions": np.full((features, 5), 4, dtype=np.int32),
        "tokens": np.arange(3 * 20, dtype=np.int32).reshape(3, 20)})


@unittest.skipUnless(HAVE_NUMPY, "numpy is not installed")
class ReadingInFeatures(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.np = np
        self.tmp = tempfile.TemporaryDirectory()
        write_dictionary(np, os.path.join(self.tmp.name, "d"))
        self.d = fd.Dictionary(os.path.join(self.tmp.name, "d"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_what_an_entry_has_beyond_the_others_and_what_a_direction_points_toward(self):
        np = self.np
        base = np.array([0, 0, 0, 0, 0, 1.0])
        states = np.stack([base + 3 * np.eye(WIDTH)[k] for k in (0, 0, 1, 1, 2, 2)])
        activity = dl.entry_activity(self.d, states, [(0, 2), (2, 4), (4, 6)])
        self.assertEqual(activity.shape, (3, WIDTH + 1))
        self.assertEqual(dl.beyond_the_others(activity, 1), [(1, 3.0)])                # its own feature, and nothing it only shares
        toward = dl.points_toward(self.d, np.array([0, 2.0, 0, 0, 0, 0]))
        self.assertEqual(toward[0][0], 1)
        self.assertTrue(all(c > 0 for _, c in toward))
        self.assertEqual(dl.shared(toward, dl.beyond_the_others(activity, 1)), [1])
        self.assertEqual(dl.risen(self.d, states[2:4], states[0:2]), [(1, 3.0)])       # what rose; what fell is left out
        self.assertEqual(dl.risen(self.d, states[0:2], states[0:2]), [])


@unittest.skipUnless(HAVE_NUMPY, "numpy is not installed")
class TheLookWithAStubModel(unittest.TestCase):
    def run_look(self, out, scope):
        np = self.np
        writes = []
        base = np.array([0, 0, 0, 0, 0, 1.0], dtype=np.float32)

        def write(env, ids, max_tokens, seed, temperature=0.7, add=None):
            writes.append(seed)
            if add is not None:                                    # a leaned entry is about what was added
                return [200 + int(np.argmax(add[1]))] * 5
            fresh = {dl.entry_seed(k): k for k in range(4)}
            return [100 + fresh[seed]] * 5 if seed in fresh else [300] * 5      # a twin has nothing of its own

        def read(env, ids, layers):
            rows = []
            for t in ids:
                own = np.eye(WIDTH, dtype=np.float32)[t % 100] * 3 if 100 <= t < 300 else 0
                rows.append(base * (t >= 100) + own)
            x = np.stack(rows)
            return {layer: x if layer in (2, 4) else x * 0.1 for layer in layers}     # another layer's states do not fit

        tokenizer = argparse.Namespace(apply_chat_template=lambda messages, **kw: [1, 2, 3], decode=lambda ids: " ".join(map(str, ids)))
        saved = (dl.load_model, dl.write, dl.read)
        dl.load_model = lambda name: argparse.Namespace(tokenizer=tokenizer, name=name)
        dl.write, dl.read = write, read
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                dl.look(argparse.Namespace(out=out, model="stub", scope=scope, layers=[2, 4], entries=4, sources=[0, 1],
                                           strengths=[0.15, 0.3], twins=2, max_tokens=5))
        finally:
            dl.load_model, dl.write, dl.read = saved
        return writes

    def test_entries_fit_directions_and_leans_and_a_rerun_writes_nothing(self):
        import numpy as np
        self.np = np
        with tempfile.TemporaryDirectory() as tmp:
            scope = os.path.join(tmp, "scope")
            for layer in (2, 4):
                write_dictionary(np, os.path.join(scope, "rev", dl.SITE.format(layer=layer)))
            out = os.path.join(tmp, "look")
            writes = self.run_look(out, scope)
            self.assertEqual(len(writes), 4 + 2 + 2 * 2 * 2)       # entries, twins, and each source at each strength and seed
            with open(os.path.join(out, "entries.jsonl"), encoding="utf-8") as f:
                rows = [json.loads(x) for x in f]
            self.assertEqual([r["ids"] for r in rows], [[100 + k] * 5 for k in range(4)])
            with open(os.path.join(out, "look.json"), encoding="utf-8") as f:
                report = json.load(f)
            self.assertAlmostEqual(report["fit"]["dictionary 2 on layer 2"]["variance_explained"], 1.0, places=5)
            self.assertLess(report["fit"]["dictionary 2 on layer 1"]["variance_explained"], 0.5)
            self.assertEqual(set(report["fit"]), {"dictionary 2 on layer 2", "dictionary 2 on layer 1", "dictionary 2 on layer 3", "dictionary 4 on layer 4"})
            self.assertEqual(report["tokens_read"], 20)
            self.assertEqual([s["shared"] for s in report["sources"]], [[0], [1]])
            self.assertEqual([e["beyond_the_others"]["2"] for e in report["entries"]], [[[k, 3.0]] for k in range(4)])
            leans = report["leans"]
            self.assertEqual(len(leans), 8)
            for r in leans:
                other = 1 - r["source"]
                for layer in ("2", "4"):
                    self.assertEqual(r["risen"][layer][f"of_source_{r['source']}"], [r["source"]])
                    self.assertEqual(r["risen"][layer][f"of_source_{other}"], [])
                self.assertGreater(r["cos_sources"][str(r["source"])], r["cos_sources"][str(other)])
            self.assertIn("2:0", report["described"])
            self.assertEqual(self.run_look(out, scope), [])        # everything is on disk


@unittest.skipUnless(HAVE_NUMPY and HAVE_MLX, "MLX is not installed")
class TapsOnAVerySmallGemma3(unittest.TestCase):
    def test_a_clean_read_and_a_push_while_writing(self):
        import mlx.core as mx
        import numpy as np
        from mlx_lm.models import gemma3_text
        mx.set_default_device(mx.cpu)
        mx.random.seed(0)
        model = gemma3_text.Model(gemma3_text.ModelArgs.from_dict({
            "model_type": "gemma3_text", "hidden_size": 32, "num_hidden_layers": 3, "intermediate_size": 64, "num_attention_heads": 2,
            "head_dim": 16, "vocab_size": 50, "num_key_value_heads": 1, "sliding_window": 8, "sliding_window_pattern": 2}))
        env = argparse.Namespace(mx=mx, model=dl.tap_blocks(model), tokenizer=None, stops=set())
        ids = [1, 5, 9, 12]
        first = dl.read(env, ids, [0, 2])
        self.assertEqual((first[0].shape, first[2].shape), ((4, 32), (4, 32)))
        plain = dl.write(env, ids, 6, seed=3, temperature=0)
        self.assertEqual(len(plain), 6)
        self.assertEqual(dl.write(env, ids, 6, seed=3, temperature=0), plain)
        pushed = dl.write(env, ids, 6, seed=3, temperature=0, add=(1, np.linspace(-40, 40, 32).astype(np.float32)))
        self.assertNotEqual(pushed, plain)                         # a large push at a block's output changes what is written
        self.assertEqual(dl.it.TAPS, {})
        again = dl.read(env, ids, [2])[2]
        self.assertTrue(np.allclose(again, first[2], atol=1e-4))   # and nothing of it is left for the next read


if __name__ == "__main__":
    unittest.main()
