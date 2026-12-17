"""research/arms/note_cache.py: the attention record in which each row keeps its own position.

Two kinds of test. The record against mlx_lm's own caches, with made-up rows and no model:
what it hands back and the mask it gives for a pass. And the record under a very small
Gemma 4 with random weights (six layers, a window of sixteen, on the CPU): the checks of
`journal_notes.py check`, which the real model runs before anything else does."""
import argparse
import importlib.util
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research", "arms"))

HAVE = all(importlib.util.find_spec(name) is not None for name in ("numpy", "mlx", "mlx_lm"))
VOCAB, WINDOW = 97, 16                      # more tokens than the sampler's top 64


class Words:
    def decode(self, ids):
        return " ".join(str(int(i)) for i in ids)


def small_gemma4(window=WINDOW):
    """A six-layer Gemma 4 with random weights (local, local, global, twice) whose layers
    read native_memory's TAPS and HIDE as the loaded model's do."""
    import mlx.core as mx
    from mlx_lm.models import gemma4_text
    import journal_notes as jn
    nm = jn.NM
    mx.set_default_device(mx.cpu)
    mx.random.seed(0)
    model = gemma4_text.Model(gemma4_text.ModelArgs.from_dict({
        "model_type": "gemma4_text", "hidden_size": 32, "num_hidden_layers": 6, "intermediate_size": 64,
        "num_attention_heads": 2, "head_dim": 8, "global_head_dim": 16, "num_key_value_heads": 1,
        "num_global_key_value_heads": 1, "num_kv_shared_layers": 0, "vocab_size": VOCAB, "vocab_size_per_layer_input": VOCAB,
        "hidden_size_per_layer_input": 0, "sliding_window": window, "sliding_window_pattern": 3, "attention_k_eq_v": True,
        "max_position_embeddings": 4096}))

    class Tapped(gemma4_text.DecoderLayer):
        def __call__(self, x, mask=None, cache=None, per_layer_input=None, shared_kv=None, offset=None):
            hidden = nm.HIDE["sliding" if self.self_attn.is_sliding else "global"]
            if hidden is not None:
                mask = hidden
            h, kv, off = gemma4_text.DecoderLayer.__call__(self, x, mask, cache, per_layer_input=per_layer_input,
                                                           shared_kv=shared_kv, offset=offset)
            tap = nm.TAPS.get(self.layer_idx)
            return (tap(h) if tap is not None else h), kv, off

    for one in model.layers:
        one.__class__ = Tapped
    model.eval()
    kinds = ["sliding" if one.self_attn.is_sliding else "global" for one in model.layers]
    return argparse.Namespace(mx=mx, model=model, tokenizer=Words(), name="small", layer=3, kinds=kinds, window=window,
                              stops=set(), never=mx.zeros((1, VOCAB), dtype=mx.bool_))


def tokens(n, seed=1):
    import numpy as np
    return [int(t) for t in np.random.default_rng(seed).integers(1, VOCAB, size=n)]


@unittest.skipUnless(HAVE, "MLX is not installed")
class TheRecordAgainstMlxLmsCaches(unittest.TestCase):
    """Rows whose first number is the position they were stored at, fed to both."""

    def rows(self, first, n):
        import mlx.core as mx
        import numpy as np
        marks = np.arange(first, first + n, dtype=np.float32)[None, None, :, None] * np.ones((1, 1, 1, 2), dtype=np.float32)
        return mx.array(marks), mx.array(marks + 0.5)

    def marks(self, keys):
        import numpy as np
        return sorted(np.array(keys)[0, 0, :, 0].astype(int).tolist())

    def test_a_global_layer_hands_back_every_row_and_the_same_masks(self):
        import mlx.core as mx
        import numpy as np
        from mlx_lm.models.cache import KVCache
        import note_cache as nc
        theirs, mine, at = KVCache(), nc.LayerRecord(), 0
        for n in (5, 1, 1, 7, 1, 300, 1, 3):
            self.assertEqual(theirs.offset, mine.offset)
            for want_array in (False, True):
                a = theirs.make_mask(n, return_array=want_array, window_size=None)
                b = mine.make_mask(n, return_array=want_array, window_size=None)
                if isinstance(a, mx.array):
                    self.assertTrue(np.array_equal(np.array(a), np.array(b)), n)
                else:
                    self.assertEqual(a, b, n)
            k, v = self.rows(at, n)
            tk, tv = theirs.update_and_fetch(k, v)
            mk, mv = mine.update_and_fetch(k, v)
            self.assertTrue(np.array_equal(np.array(tk), np.array(mk)), n)
            self.assertTrue(np.array_equal(np.array(tv), np.array(mv)), n)
            at += n
        self.assertEqual(mine.rows, at)

    def test_a_local_layer_hands_back_the_window_and_the_same_masks(self):
        import mlx.core as mx
        import numpy as np
        from mlx_lm.models.cache import RotatingKVCache
        import note_cache as nc
        for sizes in ((5, 1, 1, 7, 1, 1, 20, 1, 1, 3, 40, 1), (30, 1, 1, 1), (1,) * 40, (3, 9, 2, 16, 17)):
            theirs, mine, at = RotatingKVCache(max_size=WINDOW), nc.LayerRecord(WINDOW), 0
            for n in sizes:
                self.assertEqual(theirs.offset, mine.offset)
                a, b = theirs.make_mask(n, window_size=WINDOW), mine.make_mask(n, window_size=WINDOW)
                if isinstance(a, mx.array):
                    self.assertTrue(np.array_equal(np.array(a), np.array(b)), (sizes, n))
                else:
                    self.assertEqual(a, b, (sizes, n))
                k, v = self.rows(at, n)
                tk, _ = theirs.update_and_fetch(k, v)
                mk, _ = mine.update_and_fetch(k, v)
                at += n
                self.assertEqual(self.marks(tk), self.marks(mk), (sizes, n))             # the same rows
                self.assertEqual(self.marks(mk), list(np.array(mk)[0, 0, :, 0].astype(int)))   # and mine in order of position
                if n > 1:
                    self.assertTrue(np.array_equal(np.array(tk), np.array(mk)), (sizes, n))   # a pass: the same order too

    def test_keys_are_turned_rightly_on_the_gpu_too(self):
        """Back, forward and nowhere, each row its own distance, on the device the real model runs on.
        mlx 0.32.5 returns wrong values there for a negative offset; `turned` must not depend on one."""
        import mlx.core as mx
        import numpy as np
        from mlx_lm.models.rope_utils import initialize_rope
        import note_cache as nc
        if not mx.metal.is_available():
            self.skipTest("no GPU")
        ropes = {"local": (256, 8, initialize_rope(dims=256, traditional=False, base=10000.0, max_position_embeddings=131072,
                                                    scaling_config={"rope_theta": 10000.0, "rope_type": "default"})),
                 "global": (512, 1, initialize_rope(dims=512, traditional=False, base=1000000.0, max_position_embeddings=131072,
                                                     scaling_config={"partial_rotary_factor": 0.25, "rope_theta": 1000000.0,
                                                                     "rope_type": "proportional"}))}
        deltas = [5, -3, 0, 1000, -100, 17, -2000]
        rng = np.random.default_rng(0)
        before = mx.default_device()
        try:
            for name, (dims, heads, rope) in ropes.items():
                raw = rng.normal(size=(1, heads, len(deltas), dims)).astype(np.float32)
                start = [2000 + 10 * i for i in range(len(deltas))]
                mx.set_default_device(mx.cpu)                             # the reference: made on the CPU at where each row ends up
                x = mx.array(raw)
                want = np.array(mx.concatenate([rope(x[:, :, i:i + 1, :], offset=p + d) for i, (p, d) in enumerate(zip(start, deltas))], axis=2))
                made = np.array(mx.concatenate([rope(x[:, :, i:i + 1, :], offset=p) for i, p in enumerate(start)], axis=2))
                mx.set_default_device(mx.gpu)
                got = np.array(nc.turned(rope, mx.array(made), deltas))
                self.assertLess(float(np.abs(got - want).max() / np.abs(want).max()), 1e-3, name)
                self.assertTrue(np.array_equal(got[:, :, 2, :], made[:, :, 2, :]), name)     # the row moved nowhere is untouched
        finally:
            mx.set_default_device(before)

    def test_a_window_of_another_size_is_refused(self):
        import note_cache as nc
        with self.assertRaises(ValueError):
            nc.LayerRecord(WINDOW).make_mask(4, window_size=WINDOW * 2)

    def test_deleted_rows_leave_the_mask_and_what_is_fetched(self):
        import numpy as np
        import note_cache as nc
        r = nc.LayerRecord(8)
        r.update_and_fetch(*self.rows(0, 6))
        self.assertEqual(r.delete([1, 2, 99]), 2)
        self.assertEqual(r.positions.tolist(), [0, 3, 4, 5])
        mask = np.array(r.make_mask(4, window_size=8))                 # tokens at 6..9 over rows 0, 3, 4, 5 and themselves
        self.assertEqual(mask.shape, (4, 8))
        self.assertEqual(mask[:, 0].tolist(), [True, True, False, False])      # position 0 is eight back from position 8
        self.assertEqual(mask[0].tolist(), [True, True, True, True, True, False, False, False])
        keys, _ = r.update_and_fetch(*self.rows(6, 4))
        self.assertEqual(self.marks(keys), [0, 3, 4, 5, 6, 7, 8, 9])
        keys, _ = r.update_and_fetch(*self.rows(10, 1))                # position 10 sees 3 and later
        self.assertEqual(self.marks(keys), [3, 4, 5, 6, 7, 8, 9, 10])
        self.assertEqual(r.offset, 11)

    def test_kept_rows_stay_in_storage_and_a_hold_keeps_what_a_cut_would_need(self):
        import note_cache as nc
        saved, nc.STEP = nc.STEP, 4
        try:
            r = nc.LayerRecord(8)
            r.update_and_fetch(*self.rows(0, 10))
            r.keep([2, 3])
            for p in range(10, 40):
                keys, _ = r.update_and_fetch(*self.rows(p, 1))
            self.assertEqual(self.marks(keys), list(range(32, 40)))       # what the last token saw: its window, no more
            self.assertEqual(r.positions.tolist()[:2], [2, 3])            # and the kept rows are still stored
            self.assertLess(r.rows, 8 + 2 + 4 + 1)
            with self.assertRaises(ValueError):
                r.cut(20)                                                 # the rows a token at 20 would see are gone
            r.hold = 40
            for p in range(40, 70):
                r.update_and_fetch(*self.rows(p, 1))
            self.assertLessEqual(set(range(33, 40)), set(r.positions.tolist()))   # everything a token at 40 sees is still here
            self.assertLess(r.rows, 2 + 7 + 30 + 4)                       # and rows older than that were let go
            r.cut(40)
            keys, _ = r.update_and_fetch(*self.rows(40, 1))
            self.assertEqual(self.marks(keys), list(range(33, 41)))
            self.assertEqual(r.offset, 41)
        finally:
            nc.STEP = saved

    def test_rows_taken_out_go_back_where_they_were(self):
        import numpy as np
        import note_cache as nc
        r = nc.LayerRecord()
        r.update_and_fetch(*self.rows(0, 9))
        before = np.array(r.keys[..., :r.rows, :])
        saved = r.take([4, 5, 6, 77])
        self.assertEqual(saved["pos"].tolist(), [4, 5, 6])
        r.delete([4, 5, 6])
        with self.assertRaises(ValueError):
            r.put({**saved, "pos": np.array([3, 5, 6])})                  # position 3 is taken
        self.assertEqual(r.put(saved), 3)
        self.assertEqual(r.positions.tolist(), list(range(9)))
        self.assertTrue(np.array_equal(np.array(r.keys[..., :r.rows, :]), before))

    def test_a_move_reorders_by_position_and_refuses_a_collision(self):
        import mlx.core as mx
        import note_cache as nc
        r = nc.LayerRecord()
        r.update_and_fetch(*self.rows(0, 8))
        r.delete([5, 6])

        def still(keys, offset=0):                                        # a rotation that turns nothing: positions only
            return keys

        with self.assertRaises(ValueError):
            r.move({1: 4}, still)                                         # a row stands at 4
        with self.assertRaises(ValueError):
            r.move({1: 8}, still)                                         # position 8 has not been read
        self.assertEqual(r.move({1: 6, 0: 5}, still), 2)
        self.assertEqual(r.positions.tolist(), [2, 3, 4, 5, 6, 7])
        self.assertEqual(mx.array(r.values[0, 0, :, 0]).tolist(), [2.5, 3.5, 4.5, 0.5, 1.5, 7.5])   # each row's value went with it


@unittest.skipUnless(HAVE, "MLX is not installed")
class TheRecordUnderAVerySmallGemma4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import journal_notes as jn
        import note_cache as nc
        cls.jn, cls.nc, cls.env = jn, nc, small_gemma4()

    def setUp(self):
        self.step = self.nc.STEP

    def tearDown(self):
        self.nc.STEP = self.step
        self.jn.NM.TAPS.clear()
        self.jn.NM.HIDE["sliding"] = self.jn.NM.HIDE["global"] = None

    def test_the_small_model_has_both_kinds_of_layer(self):
        self.assertEqual(self.env.kinds, ["sliding", "sliding", "global"] * 2)
        ctx = self.nc.Context.of(self.env)
        self.assertEqual([r.window for r in ctx.records], [WINDOW, WINDOW, None] * 2)

    def test_nothing_deleted_inside_the_window_is_mlx_lms_own_arithmetic(self):
        r = self.jn.against_stock(self.env, tokens(10), 5)
        self.assertTrue(r["same"] and r["uniform"], r)
        self.assertEqual(r["difference"], 0.0)

    def test_nothing_deleted_past_the_window_gives_the_same_tokens(self):
        self.nc.STEP = 4                                                  # the local layers let rows go four at a time
        for chunk in (None, 7):
            r = self.jn.against_stock(self.env, tokens(70), 12, chunk)
            self.assertTrue(r["same"] and r["uniform"], r)
            self.assertLess(r["difference"], 1e-4)
            self.assertEqual(r["rows"]["global"], 81)
            self.assertLess(r["rows"]["sliding"], WINDOW + 4)

    def test_deleting_rows_is_hiding_them(self):
        import numpy as np
        env, mx, nm = self.env, self.env.mx, self.jn.NM
        ids, upto, hidden = tokens(13), 8, [2, 3, 5]
        for layers in ("all", "sliding", "global"):
            read = self.jn.stock_reader(env)
            read(ids[:upto])
            flags = np.ones((1, len(ids)), dtype=bool)
            flags[0, hidden] = False
            for position in range(upto, len(ids)):
                for kind in ("sliding", "global"):
                    nm.HIDE[kind] = mx.array(flags[:, :position + 1]) if layers in ("all", kind) else None
                masked = np.array(read([ids[position]])[-1])
            nm.HIDE["sliding"] = nm.HIDE["global"] = None
            ctx = self.nc.Context.of(env)
            ctx.read(ids[:upto])
            whole = np.array(self.nc.Context.of(env).read(ids)[-1])
            self.assertEqual(ctx.delete(hidden, layers).count(3), {"all": 6, "sliding": 4, "global": 2}[layers])
            for position in range(upto, len(ids)):
                deleted = np.array(ctx.read([ids[position]])[-1])
            self.assertLess(float(np.abs(masked - deleted).max()), 1e-5, layers)
            self.assertGreater(float(np.abs(whole - deleted).max()), 1e-4, layers)      # and it is not the untouched record
            self.assertTrue(ctx.uniform())

    def test_a_span_is_cut_down_to_the_positions_kept(self):
        ctx = self.nc.Context.of(self.env)
        ctx.read(tokens(12))
        ctx.reduce(3, 9, keep=[5, 8])
        self.assertEqual(ctx.records[0].positions.tolist(), [0, 1, 2, 5, 8, 9, 10, 11])
        self.assertEqual(ctx.rows(), {"sliding": 8, "global": 8})
        self.assertEqual(len(ctx), 12)                                    # the tokens read are still twelve

    def test_rows_saved_to_a_file_deleted_and_put_back(self):
        with tempfile.TemporaryDirectory() as folder:
            r = self.jn.saved_and_restored(self.env, tokens(14), 3, 9, os.path.join(folder, "page.npz"))
        self.assertEqual(r["restored"], 0.0)
        self.assertGreater(r["deleted"], 1e-4)
        self.assertTrue(r["same_choice"] and r["uniform"])

    def test_a_moved_key_is_the_key_the_layer_makes_there(self):
        r = self.jn.moved_keys(self.env)
        self.assertEqual(sorted(r), ["global", "sliding"])
        for kind, v in r.items():
            self.assertEqual(v["unmoved"], 0.0, kind)
            self.assertLess(v["moved"], 1e-3, kind)
            self.assertLess(v["closed_up"], 1e-3, kind)                   # a different distance for every row
            self.assertTrue(v["positions"] and v["closed_positions"], kind)

    def test_the_whole_record_moved_along_changes_nothing(self):
        r = self.jn.shifted_whole(self.env, tokens(12), 4, by=1000)
        self.assertTrue(r["same"], r)
        self.assertLess(r["difference"], 1e-3)

    def test_reading_on_writing_and_cutting_back_returns_to_the_same_scores(self):
        self.nc.STEP = 4                                                  # so the local layers let rows go while writing aside
        r = self.jn.cut_back(self.env, tokens(60), 40, 30)
        self.assertEqual(r["position"], 40)
        for name in ("again", "fresh"):
            self.assertTrue(r[name]["same"], (name, r[name]))
            self.assertEqual(r[name]["difference"], 0.0, name)

    def test_without_a_hold_a_cut_past_what_was_let_go_is_refused(self):
        self.nc.STEP = 4
        ctx = self.nc.Context.of(self.env)
        ctx.read(tokens(40))
        for token in tokens(30, seed=2):
            ctx.read([token])
        with self.assertRaises(ValueError):
            ctx.cut(40)

    def test_kept_notes_are_out_of_a_local_layers_sight_until_they_are_moved_near(self):
        import numpy as np
        self.nc.STEP = 4
        env, ids = self.env, tokens(60)

        def after(change):
            ctx = self.nc.Context.of(env)
            ctx.read(ids[:10])
            ctx.keep([2, 3])
            for token in ids[10:59]:
                ctx.read([token])
            change(ctx)
            return np.array(ctx.read([ids[59]])[-1]), ctx

        far, ctx = after(lambda ctx: None)
        self.assertEqual(ctx.records[0].positions.tolist()[:2], [2, 3])           # stored in a local layer, forty positions past its window
        gone, _ = after(lambda ctx: ctx.delete([2, 3], "sliding"))
        self.assertEqual(float(np.abs(far - gone).max()), 0.0)                   # and not seen there: deleting them changes nothing

        def near(ctx):
            ctx.delete([50, 51])
            self.assertEqual(ctx.move({2: 50, 3: 51}), [2] * 6)

        moved, ctx = after(near)
        self.assertTrue(ctx.uniform())
        local = ctx.records[0].positions.tolist()
        self.assertTrue(2 not in local and 3 not in local and 50 in local and 51 in local, local)
        self.assertEqual(ctx.records[2].positions.tolist()[:3], [0, 1, 4])        # a global layer: the two rows left their places
        without, _ = after(lambda ctx: ctx.delete([50, 51, 2, 3]))
        self.assertGreater(float(np.abs(moved - without).max()), 1e-4)           # moved near, they are seen

    def test_packing_the_end_of_the_record_closes_the_gap(self):
        import numpy as np
        env, ids = self.env, tokens(22)
        ctx = self.nc.Context.of(env)
        ctx.read(ids[:20])
        self.assertEqual(ctx.pack(8, 20, keep=[15, 10, 19]), 11)
        self.assertEqual(len(ctx), 11)
        self.assertEqual(ctx.ids[8:], [ids[10], ids[15], ids[19]])
        self.assertEqual([r.offset for r in ctx.records], [11] * 6)
        self.assertEqual(ctx.records[0].positions.tolist(), list(range(11)))
        self.assertTrue(ctx.uniform())
        ctx.read(ids[20:])
        self.assertEqual(len(ctx), 13)
        with self.assertRaises(ValueError):
            ctx.pack(2, 9, keep=[4])                                      # not the end of the record
        with self.assertRaises(ValueError):
            ctx.pack(9, 13, keep=[3])                                     # a kept position outside the span
        # packed from the very start, the kept rows are only moved along together: the scores are those of deleting in place
        packed = self.nc.Context.of(env)
        packed.read(ids[:12])
        packed.pack(0, 12, keep=range(8, 12))
        there = self.nc.Context.of(env)
        there.read(ids[:12])
        there.delete(range(8))
        a, b = np.array(packed.read(ids[12:16])[-1]), np.array(there.read(ids[12:16])[-1])
        self.assertLess(float(np.abs(a - b).max()), 1e-3)
        self.assertEqual((len(packed), len(there)), (8, 16))

    def test_a_span_drawn_together_keeps_a_share_of_its_distances(self):
        import numpy as np
        env, ids = self.env, tokens(34)

        def after(spacing):
            ctx = self.nc.Context.of(env)
            ctx.read(ids[:30])
            end = ctx.pack(6, 30, keep=[9, 17, 18, 29], spacing=spacing)
            return ctx, end, np.array(ctx.read(ids[30:])[-1])

        ctx, end, half = after(0.5)
        self.assertEqual(ctx.records[0].positions.tolist()[6:10], [7, 11, 12, 17])    # 6 + half of 3, 11, 12 and 23
        self.assertEqual(end, 18)
        self.assertEqual(ctx.ids[6:18], [-1, ids[9], -1, -1, -1, ids[17], ids[18], -1, -1, -1, -1, ids[29]])
        self.assertEqual(len(ctx), 22)
        ctx, end, tenth = after(0.1)
        self.assertEqual(ctx.records[0].positions.tolist()[6:10], [6, 7, 8, 9])       # rounding would stack them: each takes the next free one
        self.assertEqual(end, 10)
        ctx, end, closed = after(0.0)
        self.assertEqual((ctx.records[0].positions.tolist()[6:10], end), ([6, 7, 8, 9], 10))
        self.assertEqual(float(np.abs(tenth - closed).max()), 0.0)
        self.assertGreater(float(np.abs(half - closed).max()), 1e-4)
        # at a spacing of 1 nothing moves: it is cutting in place
        ctx, end, one = after(1.0)
        there = self.nc.Context.of(env)
        there.read(ids[:30])
        there.reduce(6, 30, [9, 17, 18, 29])
        self.assertEqual(end, 30)
        self.assertEqual(float(np.abs(one - np.array(there.read(ids[30:])[-1])).max()), 0.0)
        with self.assertRaises(ValueError):
            ctx.pack(30, len(ctx), keep=[31], spacing=1.5)

    def test_a_span_packed_to_its_front_is_the_prompt_cut_short(self):
        ids = tokens(15)
        r = self.jn.packed_front(self.env, ids, 3, 12, 4, 3)                 # nine tokens cut to their first four
        self.assertTrue(r["same"] and r["uniform"], r)
        self.assertLess(r["difference"], 1e-4)
        self.assertEqual(r["positions"], 3 + 4 + 2 + 3)                   # before, kept, the rest of the prompt less one, three fed while writing
        r = self.jn.packed_whole(self.env, ids, 3, 12, 3)
        self.assertTrue(r["same"])
        self.assertEqual(r["difference"], 0.0)

    def test_rows_brought_to_the_present_stand_after_everything_read(self):
        import numpy as np
        self.nc.STEP = 4
        env, ids = self.env, tokens(61)

        def after(change):
            ctx = self.nc.Context.of(env)
            ctx.read(ids[:10])
            ctx.keep([2, 3])
            for token in ids[10:60]:
                ctx.read([token])
            change(ctx)
            return np.array(ctx.read([ids[60]])[-1]), ctx

        plain, _ = after(lambda ctx: None)
        brought, ctx = after(lambda ctx: self.assertEqual(ctx.bring([3, 2]), [2] * 6))
        self.assertEqual(len(ctx), 63)
        self.assertEqual(ctx.ids[60:62], [ids[2], ids[3]])
        self.assertEqual(ctx.records[2].positions.tolist(), [0, 1] + list(range(4, 63)))
        self.assertEqual(ctx.records[0].positions.tolist()[-3:], [60, 61, 62])
        self.assertTrue(ctx.uniform())
        self.assertGreater(float(np.abs(plain - brought).max()), 1e-4)
        spaced = self.nc.Context.of(env)                                  # brought with the distance between them kept
        spaced.read(ids[:20])
        self.assertEqual(spaced.bring([4, 9, 11], spaced=True), [3] * 6)
        self.assertEqual(spaced.records[2].positions.tolist()[-3:], [20, 25, 27])
        self.assertEqual(spaced.ids[20:], [ids[4], -1, -1, -1, -1, ids[9], -1, ids[11]])
        self.assertEqual([r.offset for r in spaced.records], [28] * 6)
        self.assertEqual(spaced.bring([]), [0] * 6)
        unkept = self.nc.Context.of(env)                                  # rows a local layer has let go are brought in the global ones alone
        unkept.read(ids[:10])
        for token in ids[10:60]:
            unkept.read([token])
        self.assertEqual(unkept.bring([2, 3]), [0, 0, 2, 0, 0, 2])
        self.assertTrue(unkept.uniform())
        with self.assertRaises(ValueError):
            unkept.bring([200])

    def test_writing_on_the_record_is_native_memorys_writing(self):
        env, nm = self.env, self.jn.NM
        ids = tokens(11)
        for temperature in (0.0, 0.7):
            theirs = nm.write(env, ids, 5, seed=3, read_upto=6, temperature=temperature)
            ctx = self.nc.Context.of(env)
            ctx.read(ids[:6])
            mine = self.jn.write_on(env, ctx, ids[6:], 5, seed=3, temperature=temperature, one_by_one=True)
            self.assertEqual(mine["ids"], theirs["ids"], temperature)
            self.assertEqual(mine["hesitation"], theirs["hesitation"], temperature)
            self.assertEqual(mine["states"].shape, (5, 32))
            self.assertEqual(len(ctx), len(ids) + 4)                      # every token fed is in the record; the last drawn is not
        self.assertEqual(nm.TAPS, {})


if __name__ == "__main__":
    unittest.main()
