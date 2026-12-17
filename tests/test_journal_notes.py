"""research/arms/journal_notes.py over a very small Gemma 4 with random weights and a
tokenizer of words and marks: how a journal is laid out in a prompt, and that each protocol
writes one row per trial, leaves the record in the state its condition names, and resumes."""
import argparse
import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research", "arms"))

HAVE = all(importlib.util.find_spec(name) is not None for name in ("numpy", "mlx", "mlx_lm"))
VOCAB, WINDOW, WIDTH = 512, 64, 32
WORDS = ("tide ledger water salt harbour lamp rope gull morning stone quiet count left took open again "
         "window night river paper thread glass winter door field").split()


class Pieces:
    """A tokenizer of words, spaces, breaks and marks, with the calls native_memory makes."""
    RX = re.compile(r"\n\n|\n| |[A-Za-z0-9']+|[^A-Za-z0-9'\s]")

    def __init__(self):
        self.vocab, self.back = {}, {}

    def one(self, piece):
        if piece not in self.vocab:
            i = len(self.vocab) + 1
            if i >= VOCAB:
                raise AssertionError("the test's vocabulary is full")
            self.vocab[piece], self.back[i] = i, piece
        return self.vocab[piece]

    def __call__(self, text, add_special_tokens=False, return_offsets_mapping=False):
        found = list(self.RX.finditer(text))
        return {"input_ids": [self.one(m.group()) for m in found], "offset_mapping": [m.span() for m in found]}

    @property
    def _tokenizer(self):
        return self

    def encode(self, text, add_special_tokens=False):
        return self(text)["input_ids"]

    def decode(self, ids):
        return "".join(self.back.get(int(i), f" w{int(i)}") for i in ids)    # a random model writes ids no text has used

    def apply_chat_template(self, messages, add_generation_prompt=True, enable_thinking=False, tokenize=True):
        text = "".join(f"<{m['role']}>\n{m['content']}<end>\n" for m in messages) + "<model>\n"
        return self.encode(text) if tokenize else text


def entry(seed, sentences=14):
    import random
    rng = random.Random(seed)
    return " ".join(" ".join(rng.choice(WORDS) for _ in range(rng.randint(5, 9))).capitalize() + "." for _ in range(sentences))


def small_env():
    import mlx.core as mx
    from mlx_lm.models import gemma4_text
    import journal_notes as jn
    nm = jn.NM
    mx.set_default_device(mx.cpu)
    mx.random.seed(0)
    model = gemma4_text.Model(gemma4_text.ModelArgs.from_dict({
        "model_type": "gemma4_text", "hidden_size": WIDTH, "num_hidden_layers": 6, "intermediate_size": 64,
        "num_attention_heads": 2, "head_dim": 8, "global_head_dim": 16, "num_key_value_heads": 1,
        "num_global_key_value_heads": 1, "num_kv_shared_layers": 0, "vocab_size": VOCAB, "vocab_size_per_layer_input": VOCAB,
        "hidden_size_per_layer_input": 0, "sliding_window": WINDOW, "sliding_window_pattern": 3, "attention_k_eq_v": True,
        "max_position_embeddings": 8192}))

    class Tapped(gemma4_text.DecoderLayer):
        def __call__(self, x, mask=None, cache=None, per_layer_input=None, shared_kv=None, offset=None):
            h, kv, off = gemma4_text.DecoderLayer.__call__(self, x, mask, cache, per_layer_input=per_layer_input,
                                                           shared_kv=shared_kv, offset=offset)
            tap = nm.TAPS.get(self.layer_idx)
            return (tap(h) if tap is not None else h), kv, off

    for one in model.layers:
        one.__class__ = Tapped
    model.eval()
    kinds = ["sliding" if one.self_attn.is_sliding else "global" for one in model.layers]
    return argparse.Namespace(mx=mx, model=model, tokenizer=Pieces(), name="small", layer=3, kinds=kinds, window=WINDOW,
                              stops=set(), never=mx.zeros((1, VOCAB), dtype=mx.bool_))


@unittest.skipUnless(HAVE, "MLX is not installed")
class JournalNotesOnAVerySmallGemma4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import journal_notes as jn
        cls.jn, cls.nm, cls.env = jn, jn.NM, small_env()

    def setUp(self):
        self.load = self.nm.load_model
        self.nm.load_model = lambda name, layer=3: self.env

    def tearDown(self):
        self.nm.load_model = self.load
        self.nm.TAPS.clear()

    def corpus(self, folder, arms=4):
        import numpy as np
        root = os.path.join(folder, "corpus")
        for k in range(arms):
            arm = os.path.join(root, f"open-time-arm{k}-gemma4-12b")
            os.makedirs(arm)
            with open(os.path.join(arm, "entries.jsonl"), "w", encoding="utf-8") as f:
                for turn in self.nm.PAGE_TURNS:
                    f.write(json.dumps({"turn": turn, "reply": entry(f"{k}:{turn}")}) + "\n")
        ground = os.path.join(folder, "ground.npz")
        np.savez(ground, mu=np.zeros(WIDTH, dtype=np.float32), nu=1.0)
        return root, ground

    def test_a_journal_is_laid_out_page_by_page(self):
        pages = [(1, entry("a", 3)), (2, entry("b", 2)), (3, entry("c", 4))]
        ids, spots = self.jn.layout(self.env, pages, "What next?")
        decode = self.env.tokenizer.decode
        self.assertIn("Earlier you wrote:\n\n[1]\n\n", decode(ids))
        for n, text in pages:
            a, b = spots[n]["text"]
            self.assertEqual(decode(ids[a:b]), text)
            self.assertEqual(len(spots[n]["stops"]), text.count("."))
            self.assertTrue(all(decode([ids[i]]) == "." for i in spots[n]["stops"]))
            self.assertTrue(spots[n]["words"] < set(range(a, b)))
        self.assertEqual(decode(ids[slice(*spots[1]["mark"])]), "[1]\n\n")
        self.assertEqual(decode(ids[slice(*spots[2]["mark"])]), "\n\n[2]\n\n")      # the break before a number goes with it
        self.assertEqual(spots[2]["mark"][0], spots[1]["text"][1])
        self.assertEqual(decode(ids[spots[3]["text"][1]:])[:12], "\n\nWhat next?")

    def run_reach(self, folder, conditions, pages=3):
        root, ground = self.corpus(folder)
        out = os.path.join(folder, "reach")
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            self.jn.reach(argparse.Namespace(model="small", layer=3, corpus=root, ground=ground, out=out, pages=pages,
                                             page_tokens=200, max_tokens=6, seeds=[5], targets=0, conditions=conditions))
        return self.nm.read_rows(os.path.join(out, "trials-reach.jsonl")), printed.getvalue()

    def test_reach_writes_one_row_a_trial_and_leaves_the_record_as_the_condition_says(self):
        with tempfile.TemporaryDirectory() as folder:
            rows, printed = self.run_reach(folder, list(self.jn.REACH))
            self.assertEqual(len(rows), 3 * len(self.jn.REACH))
            self.assertIn("all trials written", printed)
            self.assertEqual(sorted(f for f in os.listdir(os.path.join(folder, "reach")) if f.startswith("prompt-")),
                             ["prompt-far.txt", "prompt-near.txt", "prompt-notes.txt"])
            by = {(r["page"], r["condition"]): r for r in rows}
            page = rows[0]["page"]
            whole, stops, packed, gone = (by[(page, f"near:{c}")] for c in ("whole", "stops", "stops-packed", "gone"))
            self.assertTrue(all(r["uniform"] and r["tokens"] == 6 and len(r["cos_pages"]) == 3 for r in rows))
            self.assertEqual(whole["positions_kept"], 0)
            self.assertGreater(stops["positions_kept"], 3)
            self.assertEqual(stops["positions_kept"], packed["positions_kept"])
            # in place the page still takes its positions; packed it takes as many as it has notes
            self.assertEqual(stops["record_positions"], whole["record_positions"])
            self.assertEqual(packed["record_positions"], whole["record_positions"] - whole["page_tokens"] + packed["positions_kept"])
            self.assertEqual(stops["rows_before_question"]["global"], whole["rows_before_question"]["global"] - whole["page_tokens"] + stops["positions_kept"])
            self.assertEqual(gone["rows_before_question"]["global"], whole["rows_before_question"]["global"] - whole["page_tokens"])
            self.assertEqual(by[(page, "near:random-64")]["positions_kept"], 64)
            half, tenth = by[(page, "near:stops-spaced-0.5")], by[(page, "near:stops-spaced-0.1")]
            self.assertLess(packed["record_positions"], tenth["record_positions"])
            self.assertLess(tenth["record_positions"], half["record_positions"])
            self.assertLess(half["record_positions"], stops["record_positions"])
            far, brought, carried = (by[(page, f"far:{c}")] for c in ("stops", "stops-brought", "stops-carried"))
            self.assertEqual(far["pages_shown"], 3)
            self.assertEqual(brought["rows_before_question"]["global"], far["rows_before_question"]["global"])   # moved, none added
            self.assertGreater(brought["record_positions"], far["record_positions"])                             # and they take new positions
            self.assertGreater(carried["record_positions"], brought["record_positions"])                         # more of them with the distances kept
            before, after = by[(page, "far:gone")], by[(page, "far:gone-after")]
            self.assertEqual(before["rows_before_question"]["global"], after["rows_before_question"]["global"])  # the same rows are gone either way
            self.assertNotEqual(before["ids"], after["ids"])                                                     # but not the same record
            there, tight, loose = (by[(page, f"notes:{c}")] for c in ("in-place", "packed", "spaced-0.25"))
            self.assertEqual(there["rows_before_question"]["global"], tight["rows_before_question"]["global"])
            self.assertLess(tight["record_positions"], loose["record_positions"])
            self.assertLess(loose["record_positions"], there["record_positions"])
            # a second run finds everything on disk
            again, printed = self.run_reach_again(folder)
            self.assertEqual(len(again), len(rows))

    def run_reach_again(self, folder):
        out = os.path.join(folder, "reach")
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            self.jn.reach(argparse.Namespace(model="small", layer=3, corpus=os.path.join(folder, "corpus"),
                                             ground=os.path.join(folder, "ground.npz"), out=out, pages=3, page_tokens=200,
                                             max_tokens=6, seeds=[5], targets=0, conditions=list(self.jn.REACH)))
        return self.nm.read_rows(os.path.join(out, "trials-reach.jsonl")), printed.getvalue()

    def test_an_unknown_condition_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(SystemExit):
                self.run_reach(folder, ["near:everything"])

    def test_the_question_names_no_inner_life(self):
        spec = importlib.util.spec_from_file_location("prompt_word_audit", os.path.join(ROOT, "probes", "prompt_word_audit.py"))
        audit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(audit)
        self.assertEqual([name for name, rx in audit.RX.items() if rx.search(self.jn.ASK)], [])


if __name__ == "__main__":
    unittest.main()
