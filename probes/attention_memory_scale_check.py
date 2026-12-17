#!/usr/bin/env python3
"""Scale check: does a larger writer of the same family also recite the entry it is shown?

Writes the attention-memory experiment's five warm-up entries with a given Qwen2-family
model, then crosses each warm-up entry (returned under the experiment's invitation) with
sampling draws, exactly as probes/attention_memory_copy_map.py does for the pilot's
writer. The output uses the copy-map row format, so
`attention_memory_copy_map.py --analyze` and `attention_memory_looking_test.py` read it.

This is a lean generator: same prompts, chat template, masking (special tokens never,
EOS not in the first 16 tokens), token cap and Gumbel-max sampling as the instrumented
writer, with the top-choice token recorded at every step, but no attention replay, so
rows carry no trace. It can run on the Apple GPU in half precision, which the
instrumented CPU writer cannot; results on mps are not bit-identical to cpu.

Inputs: a local Qwen2-family snapshot directory. Output: one new JSON file. Local model
writing from an isolated experiment; never evidence about Astrid or Minime.

Dependencies beyond the standard library: torch and transformers.

Usage:
  python3 probes/attention_memory_scale_check.py --model DIR --out DIR --name NAME.json \
      --seed 941 --draws 12 --device mps --half
"""

import argparse
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop" / "ReservoirScope"))
from attention_memory.protocol import STARTS, canonical, invitation, starter  # noqa: E402
from attention_memory.writer import token_seed  # noqa: E402


def grams(text):
    words = re.findall(r"\w+", text.casefold())
    return list(zip(words, words[1:], words[2:]))


def copy_fraction(text, memory):
    source, mine = set(grams(memory)), grams(text)
    return sum(g in source for g in mine) / len(mine) if mine else 0.0


class Lean:
    def __init__(self, path, device, half, threads):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        torch.set_num_threads(threads)
        self.torch = torch
        self.dev = torch.device(device)
        self.tok = AutoTokenizer.from_pretrained(path, local_files_only=True, trust_remote_code=False)
        self.model = AutoModelForCausalLM.from_pretrained(
            path,
            dtype=torch.float16 if half else torch.float32,
            attn_implementation="eager",
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
        ).eval().to(self.dev)
        if self.model.config.model_type != "qwen2":
            raise ValueError("expected a Qwen2 causal decoder")
        self.eos = self.tok.eos_token_id
        self.vocab = min(len(self.tok), self.model.config.vocab_size)
        self.forbidden = [j for j in self.tok.all_special_ids if j != self.eos and j < self.vocab]

    def write(self, prompt, seeds, limit, temperature):
        """One prompt, one generation per seed. Returns rows and the first-token distribution."""
        torch = self.torch
        rendered = self.tok.apply_chat_template(
            [dict(role="user", content=prompt)], tokenize=False, add_generation_prompt=True
        )
        head = self.tok.encode(rendered, add_special_tokens=False)
        batch = len(seeds)
        generators = [torch.Generator().manual_seed(s) for s in seeds]
        ids = torch.tensor([head] * batch, device=self.dev)
        cache, first = None, None
        done = torch.zeros(batch, dtype=torch.bool)
        lengths = torch.full((batch,), limit)
        tokens, greedy = [], []
        with torch.inference_mode():
            for step in range(limit):
                out = self.model(input_ids=ids, past_key_values=cache, use_cache=True, logits_to_keep=1)
                cache = out.past_key_values
                logits = out.logits[:, -1, : self.vocab].float().cpu()
                if not torch.isfinite(logits).all():
                    raise ValueError("nonfinite logits")
                logits[:, self.forbidden] = -torch.inf
                if step < 16:
                    logits[:, self.eos] = -torch.inf
                if step == 0:
                    first = torch.softmax(logits[0] / temperature, -1)
                top = logits.argmax(-1)
                noise = torch.stack([torch.empty(self.vocab).exponential_(1, generator=g) for g in generators])
                sample = (logits - temperature * noise.log()).argmax(-1)
                finished = (sample == self.eos) & ~done
                lengths[finished] = step
                done |= finished
                if done.all():
                    break
                nxt = sample.masked_fill(done, self.eos)
                tokens.append(nxt[:, None])
                greedy.append(top[:, None])
                ids = nxt[:, None].to(self.dev)
        sampled, best = torch.cat(tokens, dim=1), torch.cat(greedy, dim=1)
        rows = []
        for j, n in enumerate(lengths.tolist()):
            seq = sampled[j, :n].tolist()
            rows.append(
                dict(
                    text=self.tok.decode(seq, skip_special_tokens=False, clean_up_tokenization_spaces=False),
                    prompt=prompt,
                    seed=seeds[j],
                    tokens=seq,
                    greedy_tokens=best[j, :n].tolist(),
                    stopped=bool(done[j]),
                )
            )
        return rows, first


def main(a):
    a.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = a.out / a.name
    if target.exists():
        raise SystemExit(f"refusing to overwrite {target}")
    start = time.monotonic()
    lean = Lean(a.model, a.device, a.half, a.threads)
    print(round(time.monotonic() - start, 1), "loaded", flush=True)
    warm = []
    for i in range(len(STARTS)):
        rows, _ = lean.write(starter(i), [token_seed(a.seed, "start", i)], a.limit, a.temperature)
        warm.append(rows[0])
        print(round(time.monotonic() - start, 1), f"warm{i + 1}:", rows[0]["text"].replace("\n", " / ")[:150], flush=True)
    draws = [token_seed(a.seed, "write", j) for j in range(a.draws)]
    out = []
    for i, w in enumerate(warm):
        prompt = invitation(w["text"])
        rows, first = lean.write(prompt, draws, a.limit, a.temperature)
        top = int(first.argmax())
        stats = dict(
            top_token=lean.tok.decode([top]),
            p_top=float(first[top]),
            p_first_of_entry=float(first[w["tokens"][0]]),
        )
        for j, r in enumerate(rows):
            kick = next((k for k, (x, y) in enumerate(zip(r["tokens"], r["greedy_tokens"])) if x != y), None)
            out.append(
                dict(
                    variant="base",
                    temperature=a.temperature,
                    journal_seed=a.seed,
                    model=str(a.model),
                    device=a.device,
                    entry=f"warm{i + 1}",
                    entry_text=w["text"],
                    draw=j,
                    first=stats,
                    copy_fraction=copy_fraction(r["text"], w["text"]),
                    departures=sum(x != y for x, y in zip(r["tokens"][8:], r["greedy_tokens"][8:])),
                    first_difference=kick,
                    **r,
                )
            )
        print(round(time.monotonic() - start, 1), f"warm{i + 1} crossed with {len(draws)} draws", flush=True)
    with target.open("x", encoding="utf8") as f:
        f.write(canonical(out) + "\n")
    print(f"wrote {target}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--name", required=True)
    p.add_argument("--seed", type=int, default=941)
    p.add_argument("--draws", type=int, default=12)
    p.add_argument("--limit", type=int, default=64)
    p.add_argument("--temperature", type=float, default=0.85)
    p.add_argument("--device", default="cpu")
    p.add_argument("--half", action="store_true")
    p.add_argument("--threads", type=int, default=6)
    main(p.parse_args())
