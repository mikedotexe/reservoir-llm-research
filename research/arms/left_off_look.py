"""A look, not a study: save where Gemma 4 12B 'left off' after reading one page, reload it,
and record how undecided it is before each word of the entry it then writes.

Page: the last entry of an open-time run (a folder holding entries.jsonl), returned the way
that run's configuration returns entries. Model: mlx-community/gemma-4-12B-it-bf16 through MLX
(not the Ollama build that wrote the page). Prints its numbers and writes result.json.

    ~/.cache/reservoir-research/mlx-venv/bin/python3.14 research/arms/left_off_look.py \
        research/arms/configs/open-time-ours-contract-system-gemma4-12b.json <that run's folder> <new private dir>

One entry, one seed: an illustration (analyses/2026-12-16-lossy-memories-first-look.md, 7a).
"""
import collections
import json
import math
import os
import sys
import time

if len(sys.argv) != 4:
    raise SystemExit(__doc__)
CONFIG, RUN, HERE = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(HERE, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inject_thought as it

from mlx.utils import tree_flatten
from mlx_lm.models.cache import load_prompt_cache, make_prompt_cache, save_prompt_cache
from mlx_lm.sample_utils import make_sampler

config = json.load(open(CONFIG, encoding="utf-8"))
rows = [json.loads(l) for l in open(os.path.join(RUN, "entries.jsonl"), encoding="utf-8") if l.strip()]
page = rows[-1]["reply"].strip()
user = config["later"].format(earlier=page, invitation=config["invitation"])
messages = [{"role": "system", "content": config["system"]}, {"role": "user", "content": user}]

t = time.time()
mx, model, tokenizer = it.load_model("mlx-community/gemma-4-12B-it-bf16")
print(f"model loaded in {time.time() - t:.1f}s", flush=True)
ids = it.render(tokenizer, messages)
tokens = mx.array(ids)
stops = set(getattr(tokenizer, "eos_token_ids", None) or [tokenizer.eos_token_id])


def read(upto):
    cache = make_prompt_cache(model)
    start = time.time()
    model(tokens[None, :upto], cache=cache)
    mx.eval([c.state for c in cache])
    return cache, time.time() - start


def size(cache):
    return sum(v.nbytes for _, v in tree_flatten([c.state for c in cache]) if isinstance(v, mx.array))


def shapes(cache):
    kinds = collections.Counter()
    for c in cache:
        arrays = [v for _, v in tree_flatten(c.state) if isinstance(v, mx.array)]
        kinds[(type(c).__name__, tuple(tuple(a.shape) for a in arrays[:2]), str(arrays[0].dtype) if arrays else "-")] += 1
    return [{"class": k[0], "shapes": k[1], "dtype": k[2], "layers": n} for k, n in kinds.items()]


def write(cache, n, sampler, seed=None, trace=None):
    if seed is not None:
        mx.random.seed(seed)
    y, out = tokens[-1:], []
    for _ in range(n):
        logits = model(y[None], cache=cache)[:, -1, :].astype(mx.float32)
        logp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
        y = sampler(logp)
        token = int(y.item())
        if token in stops:
            break
        if trace is not None:
            entropy = float((-(mx.exp(logp) * logp).sum() / math.log(2)).item())
            trace.append({"at": time.time(), "piece": tokenizer.decode([token]), "hesitation_bits": round(entropy, 3),
                          "surprise_bits": round(float(-logp[0, token].item()) / math.log(2), 3)})
        out.append(token)
    return tokenizer.decode(out)


result = {"prompt_tokens": len(ids), "prompt_text_bytes": len((config["system"] + user).encode("utf-8")), "page_text_bytes": len(page.encode("utf-8"))}

half, _ = read(len(ids) // 2)
result["half"] = {"tokens": len(ids) // 2, "state_bytes": size(half)}
del half

cache, seconds = read(len(ids) - 1)
result["read_seconds"] = round(seconds, 2)
result["state_bytes"] = size(cache)
result["state_layout"] = shapes(cache)
path = os.path.join(HERE, "left-off.safetensors")
t = time.time()
save_prompt_cache(path, cache, {"what": "after reading the page, before the first written token"})
result["save_seconds"] = round(time.time() - t, 2)
result["file_bytes"] = os.path.getsize(path)

greedy = make_sampler(temp=0.0)
reread_text = write(cache, 48, greedy)
t = time.time()
resumed = load_prompt_cache(path)
mx.eval([c.state for c in resumed])
result["load_seconds"] = round(time.time() - t, 2)
resumed_text = write(resumed, 48, greedy)
result["greedy_after_reading"] = reread_text
result["greedy_after_reloading"] = resumed_text
result["same_48_tokens"] = reread_text == resumed_text

trace = []
entry = write(load_prompt_cache(path), 520, make_sampler(temp=0.7, top_p=0.95, top_k=64), seed=20260909, trace=trace)
result["entry"] = entry
result["entry_tokens"] = len(trace)
result["trace"] = trace
os.remove(path)
json.dump(result, open(os.path.join(HERE, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

mb = 1024 * 1024
print(f"prompt: {result['prompt_tokens']} tokens, {result['prompt_text_bytes']} bytes of text (the page alone {result['page_text_bytes']})")
print(f"state after reading: {result['state_bytes'] / mb:.1f} MiB in memory, {result['file_bytes'] / mb:.1f} MiB as a file "
      f"= {result['state_bytes'] / (len(ids) - 1) / 1024:.0f} KiB per token; at half the prompt ({result['half']['tokens']} tokens) "
      f"{result['half']['state_bytes'] / mb:.1f} MiB = {result['half']['state_bytes'] / result['half']['tokens'] / 1024:.0f} KiB per token")
print(f"state is {result['state_bytes'] / result['prompt_text_bytes']:.0f} times the bytes of the text it came from")
for row in result["state_layout"]:
    print("  ", row)
print(f"read {result['read_seconds']}s · save {result['save_seconds']}s · load {result['load_seconds']}s")
print("same 48 greedy tokens after reloading as after reading:", result["same_48_tokens"])
print("  after reading  :", " ".join(reread_text.split())[:200])
print("  after reloading:", " ".join(resumed_text.split())[:200])
hs = [r["hesitation_bits"] for r in trace]
print(f"entry: {len(trace)} tokens; hesitation bits median {sorted(hs)[len(hs) // 2]:.2f}, mean {sum(hs) / len(hs):.2f}, max {max(hs):.2f}; "
      f"under 0.1 bit: {sum(h < 0.1 for h in hs)}/{len(hs)}; over 3 bits: {sum(h > 3 for h in hs)}/{len(hs)}")
print("ENTRY:\n" + entry)
