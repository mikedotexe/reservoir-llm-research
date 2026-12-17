"""research/arms/feature_dictionary.py: the reader of a sparse dictionary, on files the test writes."""
import importlib.util
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research", "arms"))
import feature_dictionary as fd  # noqa: E402

HAVE_NUMPY = importlib.util.find_spec("numpy") is not None


@unittest.skipUnless(HAVE_NUMPY, "numpy is not installed")
class ADictionaryOnDisk(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.np = np
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = self.tmp.name
        width, features = 6, 7
        w_dec = np.vstack([np.eye(width), np.full((1, width), 1 / np.sqrt(width))]).astype(np.float32)   # six axes and one diagonal
        fd.write_safetensors(os.path.join(self.folder, "params.safetensors"), {
            "w_enc": w_dec.T.copy(), "b_enc": np.zeros(features, dtype=np.float32),
            "threshold": np.array([0.5] * width + [9.0], dtype=np.float32), "w_dec": w_dec, "b_dec": np.zeros(width, dtype=np.float32)})
        with open(os.path.join(self.folder, "config.json"), "w", encoding="utf-8") as f:
            f.write('{"hf_hook_point_in": "model.layers.2.output", "width": 7, "l0": 2}')
        tokens = np.arange(3 * 20, dtype=np.int32).reshape(3, 20)                      # three passages of twenty tokens
        acts = np.zeros((features, 5), dtype=np.float32)
        acts[4] = [1.0, 9.0, 3.0, 7.0, 0.0]                                            # stored out of order, as in the real files
        seqs = np.zeros((features, 5), dtype=np.int64)
        seqs[4] = [0, 1, 1, 2, 0]
        positions = np.zeros((features, 5), dtype=np.int32)
        positions[4] = [3, 10, 11, 0, 5]
        fd.write_safetensors(os.path.join(self.folder, "examples.safetensors"), {
            "feature_frequencies": np.linspace(0, 0.6, features), "top_tokens": np.tile(np.arange(10, dtype=np.int32), (features, 1)),
            "bottom_tokens": np.tile(np.arange(10, 20, dtype=np.int32), (features, 1)), "activations": acts, "seq_ids": seqs,
            "positions": positions, "tokens": tokens})

    def tearDown(self):
        self.tmp.cleanup()

    def test_safetensors_round_trip(self):
        np = self.np
        path = os.path.join(self.folder, "x.safetensors")
        a = {"f": np.arange(12, dtype=np.float32).reshape(3, 4), "i": np.array([[1, -2], [3, 4]], dtype=np.int64), "d": np.array([0.5, 0.25])}
        fd.write_safetensors(path, a)
        back = fd.read_safetensors(path)
        self.assertEqual(set(back), set(a))
        for k in a:
            self.assertEqual(back[k].dtype, a[k].dtype)
            self.assertTrue(np.array_equal(np.asarray(back[k]), a[k]))
        with open(path, "r+b") as f:                                                   # a header that lies about a shape is refused
            raw = f.read()
            f.seek(0)
            f.write(raw.replace(b'"shape": [3, 4]', b'"shape": [3, 5]'))
        with self.assertRaises(ValueError):
            fd.read_safetensors(path)

    def test_a_feature_is_active_only_above_its_threshold(self):
        np = self.np
        d = fd.Dictionary(self.folder)
        self.assertEqual((d.width, d.features), (6, 7))
        state = np.array([2.0, 0.3, 0.0, -1.0, 0.6, 0.0], dtype=np.float32)
        activity = d.encode(state)
        self.assertEqual(activity.shape, (1, 7))
        self.assertTrue(np.allclose(activity[0], [2.0, 0, 0, 0, 0.6, 0, 0]))            # 0.3 is under 0.5; the diagonal needs 9
        self.assertTrue(np.allclose(d.decode(activity)[0], [2.0, 0, 0, 0, 0.6, 0]))
        sparse = np.array([[2.0, 0, 0, 0, 0, 0], [0, 0, 3.0, 0, 0, 0], [0, 0, 0, 0, 0, 4.0]], dtype=np.float32)
        found = d.explained(sparse)
        self.assertAlmostEqual(found["variance_explained"], 1.0, places=5)
        self.assertEqual(found["active_per_state"], 1.0)
        low = d.explained(sparse * 0.1)                                                 # the same states rescaled fall under every threshold
        self.assertEqual(low["active_per_state"], 0.0)
        self.assertLess(low["variance_explained"], 0.01)

    def test_which_features_a_direction_is_made_of(self):
        np = self.np
        d = fd.Dictionary(self.folder)
        first = d.of_direction(np.array([0, 0, 0, -5.0, 0, 0]), top=2)
        self.assertEqual(first[0][0], 3)
        self.assertAlmostEqual(first[0][1], -1.0, places=5)
        self.assertEqual(d.of_direction(np.ones(6), top=1)[0][0], 6)

    def test_a_feature_in_words(self):
        d = fd.Dictionary(self.folder)
        found = d.describe(4, decode=lambda ids: " ".join(str(i) for i in ids), places=3, before=2, after=2)
        self.assertEqual(found["raises"][:2], ["0", "1"])
        self.assertEqual([p["activity"] for p in found["places"]], [9.0, 7.0, 1.0])     # most active first, one place per passage
        self.assertEqual(found["places"][0], {"activity": 9.0, "before": "28 29", "at": "30", "after": "31 32"})
        self.assertEqual(found["places"][1]["before"], "")                              # the passage's first token has nothing before it
        self.assertIn("feature 4", fd.line(found))
        self.assertEqual(d.describe(4)["places"][0]["at"], [30])                        # without a tokenizer, token ids

    def test_files_that_do_not_fit_are_refused(self):
        np = self.np
        fd.write_safetensors(os.path.join(self.folder, "params.safetensors"), {
            "w_enc": np.zeros((6, 7), dtype=np.float32), "b_enc": np.zeros(7, dtype=np.float32), "threshold": np.zeros(7, dtype=np.float32),
            "w_dec": np.zeros((7, 5), dtype=np.float32), "b_dec": np.zeros(5, dtype=np.float32)})
        with self.assertRaises(ValueError):
            fd.Dictionary(self.folder)


if __name__ == "__main__":
    unittest.main()
