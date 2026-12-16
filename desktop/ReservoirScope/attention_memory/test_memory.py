"""Offline protocol checks plus independent, unbranched attention parity."""

import copy
import json
import unittest
from unittest.mock import patch
from . import protocol as p
from .audit import crossed, metrics, verify
from .writer import digest, summarize


def embeddings(texts, identity):
    assert identity == "test"
    return [[1.0, float(i + 1)] + [0.0] * 766 for i, t in enumerate(texts)]


class FakeWriter:
    def write(self, prompts, seeds, limit, temperature):
        rows = []
        for prompt, seed in zip(prompts, seeds):
            text = f"local entry {seed} after {digest(prompt)[:10]}"
            i = seed % 4
            obs = [[0.1 + 0.2 * int(k == i) for k in range(4)] for _ in range(8)]
            base = [[0.15] * 4 for _ in range(8)]
            trace = summarize([[v / sum(r) for v in r] for r in obs], [[0.25] * 4] * 8)
            rows.append(
                dict(
                    text=text,
                    text_sha256=digest(text),
                    prompt=prompt,
                    seed=seed,
                    tokens=[7] * 16,
                    greedy_tokens=[2] * 16,
                    rendered_prompt=prompt,
                    prompt_ids=[9],
                    observed_mass=obs,
                    greedy_mass=base,
                    trace=trace,
                    stopped=False,
                )
            )
        return rows


class Protocol(unittest.TestCase):
    def test_component_swaps_hold_query_and_candidates_fixed(self):
        def entry(i, trace, similarity=0):
            return dict(
                text=str(i),
                trace=[trace],
                embedding=[1],
                choice=dict(
                    candidates=[
                        dict(id=1, semantic=0.6, attention=0.4),
                        dict(id=2, semantic=0.8, attention=similarity),
                    ]
                ),
            )

        run = dict(
            config=dict(weight=0.5),
            warmup=[entry(1, 0)],
            arms=dict(
                semantic=[entry(2, 1), entry(3, 2), entry(4, 2, 0.5)],
                hybrid=[entry(2, -1), entry(3, 2), entry(4, 3, -0.5)],
            ),
        )
        r = crossed(run)[-1]
        self.assertEqual((r["turn"], r["changed_trace_ids"]), (3, [2]))
        self.assertEqual((r["original"]["pick"], r["all_swapped"]["pick"]), (2, 1))
        run["arms"]["hybrid"][1]["trace"] = [-1]
        self.assertEqual([x["turn"] for x in crossed(run)], [1])

    def test_nomissing_windows(self):
        observed = [[1.0, 0, 0, 0]] * 9
        baseline = [[0.0, 1.0, 0, 0]] * 8 + [[1.0, 0, 0, 0]]
        trace = summarize(observed, baseline)
        self.assertEqual(trace, [[1.0, -1.0, 0.0, 0.0]] * 7 + [[0.5, -0.5, 0.0, 0.0]])
        with self.assertRaises(ValueError):
            summarize(observed[:7], baseline[:7])

    def test_embedding_is_local_and_exact(self):
        meta = {"models": [{"name": p.EMBEDDER, "digest": "ref"}]}
        answer = {"model": p.EMBEDDER, "embeddings": [[0.1] * 768]}
        with patch.object(p, "_local", side_effect=[meta, answer, meta]) as http:
            self.assertEqual(len(p.embed(["test"], "ref")[0]), 768)
            self.assertEqual(
                http.call_args_list[1].args,
                ("/api/embed", dict(model=p.EMBEDDER, input=["test"], truncate=False)),
            )
        with patch.object(
            p,
            "_local",
            side_effect=[
                meta,
                answer,
                {"models": [dict(name=p.EMBEDDER, digest="new")]},
            ],
        ):
            with self.assertRaises(ValueError):
                p.embed(["test"], "ref")

    @unittest.skipUnless(p.SELECTOR.is_file(), "build Rust example first")
    def test_complete_run_replay_and_tampering(self):
        cfg = dict(
            seed=47,
            limit=16,
            temperature=0.8,
            turns=4,
            embedding_digest="test",
            weight=0.35,
        )
        run = p.warmup(FakeWriter(), cfg, embeddings)
        with self.assertRaises(ValueError):
            verify(run)
        for _ in range(4):
            p.advance([run], FakeWriter(), p.SELECTOR, embeddings)
        self.assertGreaterEqual(verify(json.loads(p.canonical(run))), 4)
        self.assertEqual(metrics(run)["turns"], 4)
        for arm in p.ARMS:
            history = run["warmup"].copy()
            for item in run["arms"][arm]:
                self.assertEqual(
                    item["prompt"],
                    p.invitation(history[item["selected_id"] - 1]["text"]),
                )
                self.assertNotIn("trace", item["prompt"])
                self.assertNotIn("weight", item["prompt"])
                self.assertNotIn("seed", item["prompt"])
                history.append(item)
        for key, value in [
            ("seed", 1),
            ("trace", [[0] * 4] * 8),
            ("prompt", "hello"),
            ("text", "tampered"),
            ("choice", None),
            ("selected_id", 8),
        ]:
            changed = copy.deepcopy(run)
            row = changed["arms"]["hybrid"][1]
            row[key] = value
            row["receipt"] = p.seal(row)
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(changed)
        run["warmup"][0]["embedding"][0] = 1.5
        with self.assertRaises(ValueError):
            verify(run)

    @unittest.skipUnless(p.SELECTOR.is_file(), "build Rust example first")
    def test_zero_weight_collapses_all_paths(self):
        cfg = dict(
            seed=12,
            limit=16,
            temperature=0.8,
            turns=4,
            embedding_digest="test",
            weight=0.0,
        )
        run = p.warmup(FakeWriter(), cfg, embeddings)
        for _ in range(4):
            p.advance([run], FakeWriter(), p.SELECTOR, embeddings)
        self.assertEqual(verify(run), 4)
        for arm in p.ARMS:
            self.assertEqual(run["arms"][arm], run["arms"]["semantic"])


class Attention(unittest.TestCase):
    def test_independent_prefix(self):
        try:
            import torch
            from transformers import Qwen2Config, Qwen2ForCausalLM
        except ImportError:
            self.skipTest("optional local inference packages unavailable")
        from .writer import Writer

        with torch.inference_mode(), torch.random.fork_rng(devices=[]):
            torch.manual_seed(655)
            w = Writer.__new__(Writer)
            w.torch = torch
            cfg = Qwen2Config(
                vocab_size=48,
                hidden_size=32,
                intermediate_size=64,
                num_hidden_layers=2,
                num_attention_heads=4,
                num_key_value_heads=2,
            )
            cfg._attn_implementation = "eager"
            w.model = Qwen2ForCausalLM(cfg).eval()
            prefix = torch.randint(48, (2, 6))
            pad = torch.tensor([2, 0])
            real = torch.randint(48, (2, 18))
            alternatives = torch.randint(48, (2, 18))
            alternatives[:, 9] = real[:, 9]
            actual = w._measure(prefix, pad, real, alternatives)
            for i in range(2):
                for j in (8, 9, 17):
                    for k, source in enumerate((real, alternatives)):
                        head = prefix[i, pad[i] :]
                        ids = torch.cat([head, real[i, :j], source[i, j : j + 1]])
                        out = w.model.model(
                            input_ids=ids[None], output_attentions=True, use_cache=False
                        )
                        ref = (
                            torch.stack(
                                [
                                    a[0, :, -1, len(head) : len(head) + 8].double()
                                    for a in out.attentions
                                ]
                            )
                            .mean((0, 1))
                            .reshape(4, 2)
                            .sum(1)
                        )
                        torch.testing.assert_close(
                            actual[i, k, j - 8], ref, rtol=2e-5, atol=1e-7
                        )
            other = w._measure(prefix, pad, real, torch.zeros_like(alternatives))
            torch.testing.assert_close(other[:, 0], actual[:, 0], rtol=0, atol=0)


if __name__ == "__main__":
    unittest.main()
