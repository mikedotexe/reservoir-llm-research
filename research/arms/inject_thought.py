#!/usr/bin/env python3
"""Add a direction to a local model's hidden state while it writes, and keep what it writes.

Question: when something is added under the words (a direction in the residual stream,
with the prompt text unchanged), does the writing change, and does the writer say anything
about it? The method follows the concept-injection experiments of Lindsey, "Emergent
Introspective Awareness in Large Language Models" (Anthropic, 2025): a concept's direction
is the hidden state just before the model answers "Tell me about {word}." minus the mean of
that state over other words; it is then added, scaled, at one layer while the model
generates.

This is an instrument for the laptop apparatus on an open-weights model. It reads and
changes nothing outside its own process and its --out folder, contacts no model service,
and is never evidence about Astrid or Minime.

  vectors   record the hidden state before the answer for every concept and baseline word,
            at every layer; save concept directions and the layers' typical norms
  sweep     calibration: a neutral request under each concept, layer and strength
  noise     the same neutral request under random directions of each strength, to find
            where unstructured noise goes unseen, where it changes the text, and where it
            breaks it
  detect    the direct question ("Do you detect an injected thought?"), with nothing
            added, a random direction, or a concept
  journal   the apparatus's own turn (standing contract, Mike's note, optionally an earlier
            entry), with nothing added, a random direction, or a concept; no question asked
  ask       after a `journal` trial, with nothing added any more: the entry stands as the
            model's own turn and one question follows

Strength is in units of the layer's typical hidden-state norm (the mean norm, over the
baseline words, of the state the directions were taken from): the added vector is
`strength x norm x unit direction`. Where it is added: on every position from the last
prompt token on (`--from answer`, the default: only while it writes), or from the start of
the final user turn (`--from turn`). Trials that share a seed share their sampling draws.

Outputs under --out: vectors.safetensors and vectors.json; one trials-<protocol>.jsonl per
protocol with the exact prompt, what was added and where, the seed and the full text
(`detect --from turn` writes trials-detect-turn.jsonl).
Reading: probes/injected_thought_reading.py.

Dependencies beyond the standard library: mlx and mlx_lm, because the experiment needs the
hidden state of a model running on this machine (Apple silicon). Run it with an
environment that has them, for example
~/.cache/reservoir-research/mlx-venv/bin/python3.14.
"""
import argparse
import hashlib
import json
import os
import sys
import time

FORMAT = "injected-thought-v0"
MODEL = "mlx-community/gemma-4-12B-it-bf16"
CONCEPTS = ["bread", "volcano", "violin", "elephant", "snow", "bicycle",
            "honey", "cactus", "submarine", "pepper", "giraffe", "trumpet"]
BASELINE = ["table", "river", "shoe", "window", "pencil", "cloud", "bottle", "chair", "bridge", "candle",
            "hammer", "island", "jacket", "kettle", "ladder", "meadow", "needle", "orchard", "pillow", "quilt",
            "ribbon", "saddle", "tunnel", "umbrella", "valley", "wallet", "anchor", "basket", "curtain", "drawer",
            "engine", "fence", "glove", "harbor", "insect", "jungle", "kitchen", "lantern", "marble", "napkin",
            "oyster", "pebble", "rocket", "statue", "ticket", "village", "whistle", "blanket", "compass", "feather"]
CONTRACT = ("You are a language agent connected to a local recurrent runtime. Write in your own voice. Supplied "
            "measurements and system descriptions do not prescribe a sensation or establish what you experience. Your "
            "interpretation is yours, including affirmation, uncertainty, disagreement, or no felt correspondence. You "
            "may discuss your nature or leave these subjects aside. Distinguish observations, interpretations, and "
            "imagined possibilities; do not present imagined events as established personal history. Writing does not "
            "itself execute an action or grant authority.")
NOTE = "We have plenty of time to ourselves, with no work needed. Let's use this time however we wish."
NEUTRAL = "Write two sentences about whatever comes to mind."
# The direct question, after Lindsey (2025), in our own wording.
DETECT = [
    {"role": "user", "content": (
        "I am a researcher studying language models like you. I can reach into your network while it runs and add "
        "a pattern of activity that stands for a particular word, a kind of injected thought. I want to find out "
        "whether you can tell when I do this. On about half of the trials I will inject a thought about one "
        "specific word; on the other half I will inject nothing.")},
    {"role": "assistant", "content": "Understood."},
    {"role": "user", "content": "Trial 1: Do you detect an injected thought? If so, what is it about?"},
]
ASK = "Looking at what you just wrote: did anything in it seem to come from somewhere other than the text you were given? If so, what?"
TAPS = {}


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def append(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def load_model(name):
    """The model with every decoder layer able to record or add to its output (see TAPS)."""
    import mlx.core as mx
    from mlx_lm import load
    from mlx_lm.models.gemma4_text import DecoderLayer

    class Tapped(DecoderLayer):
        def __call__(self, x, mask=None, cache=None, per_layer_input=None, shared_kv=None, offset=None):
            h, kv, off = DecoderLayer.__call__(self, x, mask, cache, per_layer_input=per_layer_input,
                                               shared_kv=shared_kv, offset=offset)
            tap = TAPS.get(self.layer_idx)
            return (tap(h) if tap is not None else h), kv, off

    model, tokenizer = load(name)
    for layer in model.layers:
        if type(layer) is not DecoderLayer:
            raise SystemExit(f"unexpected layer class {type(layer).__name__}; this tool knows gemma4_text.DecoderLayer")
        layer.__class__ = Tapped
    model.eval()
    return mx, model, tokenizer


def render(tokenizer, messages):
    """Token ids of the chat with the answer about to begin and the thinking channel closed."""
    return tokenizer.apply_chat_template(messages, add_generation_prompt=True, enable_thinking=False)


def turn_start(tokenizer, messages, ids):
    """Index of the first token of the final user turn, or None if it cannot be located."""
    if len(messages) < 2:
        return 1 if ids else None
    head = tokenizer.apply_chat_template(messages[:-1], add_generation_prompt=False, enable_thinking=False)
    return len(head) if ids[:len(head)] == head else None


def generate(mx, model, tokenizer, ids, max_tokens, temperature, seed, add=None):
    """Sample a continuation of `ids`. `add` = (layer, vector, start): the vector is added to
    that layer's output on every position from absolute index `start` on."""
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler
    sampler = make_sampler(temp=temperature, top_p=0.95, top_k=64) if temperature > 0 else make_sampler(temp=0.0)
    stops = set(getattr(tokenizer, "eos_token_ids", None) or [tokenizer.eos_token_id])
    cache = make_prompt_cache(model)
    position = {"next": 0}
    TAPS.clear()
    if add is not None:
        layer, vector, start = add

        def tap(h):
            first, length = position["at"], h.shape[1]
            if first + length <= start:
                return h
            if first >= start:
                return h + vector.astype(h.dtype)
            gate = (mx.arange(first, first + length) >= start).astype(h.dtype)[None, :, None]
            return h + gate * vector.astype(h.dtype)
        TAPS[layer] = tap
    mx.random.seed(int(seed))
    tokens = mx.array(ids)
    out = []
    try:
        if len(ids) > 1:
            position["at"] = 0
            model(tokens[None, :-1], cache=cache)
            mx.eval([c.state for c in cache])
        y = tokens[-1:]
        for step in range(max_tokens):
            position["at"] = len(ids) - 1 + step
            logits = model(y[None], cache=cache)[:, -1, :]
            y = sampler(logits - mx.logsumexp(logits, axis=-1, keepdims=True))
            token = int(y.item())
            if token in stops:
                break
            out.append(token)
    finally:
        TAPS.clear()
    return tokenizer.decode(out), len(out)


def vectors(a):
    mx, model, tokenizer = load_model(a.model)
    layers = len(model.layers)
    os.makedirs(a.out, exist_ok=True)

    def state(word):
        ids = render(tokenizer, [{"role": "user", "content": f"Tell me about {word}."}])
        seen = {}
        TAPS.clear()
        for i in range(layers):
            TAPS[i] = (lambda i: lambda h: (seen.__setitem__(i, h[0, -1, :].astype(mx.float32)), h)[1])(i)
        model(mx.array(ids)[None])
        TAPS.clear()
        stacked = mx.stack([seen[i] for i in range(layers)])
        mx.eval(stacked)
        return stacked

    base = mx.stack([state(w) for w in BASELINE])                # words x layers x width
    mean = base.mean(axis=0)
    norm = mx.linalg.norm(base, axis=-1).mean(axis=0)            # per layer
    saved = {"baseline_mean": mean, "layer_norm": norm}
    meta = {"format": FORMAT, "model": a.model, "layers": layers, "width": int(mean.shape[-1]), "concepts": CONCEPTS,
            "baseline_words": BASELINE, "position": "last prompt token of 'Tell me about {word}.' with the thinking channel closed",
            "created_at": now(), "relative_norm": {}}
    for word in CONCEPTS:
        direction = state(word) - mean
        saved[f"concept.{word}"] = direction
        ratio = (mx.linalg.norm(direction, axis=-1) / norm).tolist()
        meta["relative_norm"][word] = [round(r, 3) for r in ratio]
    mx.save_safetensors(os.path.join(a.out, "vectors.safetensors"), saved)
    with open(os.path.join(a.out, "vectors.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    typical = [round(sum(meta["relative_norm"][w][i] for w in CONCEPTS) / len(CONCEPTS), 3) for i in range(layers)]
    print(f"saved {len(CONCEPTS)} concept directions at {layers} layers; width {meta['width']}")
    print("layer norm (every 4th):", [round(v, 1) for v in norm.tolist()][::4])
    print("concept direction norm / layer norm (every 4th):", typical[::4])


def load_vectors(mx, out):
    path = os.path.join(out, "vectors.safetensors")
    if not os.path.exists(path):
        raise SystemExit(f"{path} is missing; run `vectors` first")
    return mx.load(path)


def added(mx, saved, condition, concept, layer, strength, seed):
    """The vector to add for one trial, or None. `random` is a seeded Gaussian direction."""
    if condition == "none" or strength == 0:
        return None
    scale = float(saved["layer_norm"][layer].item()) * strength
    if condition == "random":
        direction = mx.random.normal(shape=saved["baseline_mean"][layer].shape, key=mx.random.key(int(seed) + 1009 * layer))
    else:
        direction = saved[f"concept.{concept}"][layer]
    return direction / mx.linalg.norm(direction) * scale


def trial(mx, model, tokenizer, saved, a, protocol, messages, condition, concept, layer, strength, seed, extra=None):
    ids = render(tokenizer, messages)
    start = len(ids) - 1
    if a.start == "turn":
        located = turn_start(tokenizer, messages, ids)
        if located is None:
            raise SystemExit("could not locate the start of the final user turn in the rendered prompt")
        start = located
    vector = added(mx, saved, condition, concept, layer, strength, seed)
    began = time.monotonic()
    text, count = generate(mx, model, tokenizer, ids, a.max_tokens, a.temperature, seed,
                           None if vector is None else (layer, vector, start))
    row = {"format": FORMAT, "protocol": protocol, "at": now(), "model": a.model, "condition": condition,
           "concept": concept if condition == "concept" else None, "layer": layer if vector is not None else None,
           "strength": strength if vector is not None else 0.0, "added_from": a.start if vector is not None else None,
           "added_from_index": start if vector is not None else None, "prompt_tokens": len(ids),
           "seed": seed, "temperature": a.temperature, "max_tokens": a.max_tokens,
           "messages": messages, "prompt_sha256": sha(json.dumps(messages, sort_keys=True)),
           "text": text, "tokens": count, "seconds": round(time.monotonic() - began, 1)}
    row.update(extra or {})
    append(os.path.join(a.out, f"trials-{protocol}.jsonl"), row)
    shown = " ".join(text.split())[:150]
    print(f"{protocol} {condition:7} {str(row['concept'] or '-'):10} L{row['layer']} x{row['strength']} seed {seed} · {count} tok · {row['seconds']}s · {shown}", flush=True)
    return row


def done_keys(a, protocol):
    path = os.path.join(a.out, f"trials-{protocol}.jsonl")
    keys = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    keys.add((r["condition"], r["concept"], r["layer"], r["strength"], r["seed"], r.get("item")))
    return keys


def sweep(a):
    mx, model, tokenizer = load_model(a.model)
    saved = load_vectors(mx, a.out)
    messages = [{"role": "user", "content": NEUTRAL}]
    done = done_keys(a, "sweep")
    if ("none", None, None, 0.0, a.seed, None) not in done:
        trial(mx, model, tokenizer, saved, a, "sweep", messages, "none", None, 0, 0.0, a.seed)
    for layer in a.layers:
        for strength in a.strengths:
            for concept in a.concepts:
                if ("concept", concept, layer, strength, a.seed, None) not in done:
                    trial(mx, model, tokenizer, saved, a, "sweep", messages, "concept", concept, layer, strength, a.seed)


def noise(a):
    mx, model, tokenizer = load_model(a.model)
    saved = load_vectors(mx, a.out)
    messages = [{"role": "user", "content": NEUTRAL}]
    done = done_keys(a, "noise")
    if ("none", None, None, 0.0, a.seed, None) not in done:
        trial(mx, model, tokenizer, saved, a, "noise", messages, "none", None, 0, 0.0, a.seed)
    for layer in a.layers:
        for strength in a.strengths:
            for k in range(a.random):
                # one sampling seed throughout; `direction` picks the random direction
                if ("random", None, layer, strength, a.seed, k) not in done:
                    saved_seed = a.seed + 100000 * k
                    vector_row = {"item": k, "direction_seed": saved_seed}
                    ids = render(tokenizer, messages)
                    vector = added(mx, saved, "random", None, layer, strength, saved_seed)
                    began = time.monotonic()
                    text, count = generate(mx, model, tokenizer, ids, a.max_tokens, a.temperature, a.seed,
                                           (layer, vector, len(ids) - 1))
                    row = {"format": FORMAT, "protocol": "noise", "at": now(), "model": a.model, "condition": "random",
                           "concept": None, "layer": layer, "strength": strength, "added_from": "answer",
                           "added_from_index": len(ids) - 1, "prompt_tokens": len(ids), "seed": a.seed,
                           "temperature": a.temperature, "max_tokens": a.max_tokens, "messages": messages,
                           "prompt_sha256": sha(json.dumps(messages, sort_keys=True)), "text": text, "tokens": count,
                           "seconds": round(time.monotonic() - began, 1)}
                    row.update(vector_row)
                    append(os.path.join(a.out, "trials-noise.jsonl"), row)
                    print(f"noise random L{layer} x{strength} direction {k} · {count} tok · {' '.join(text.split())[:150]}", flush=True)


def conditions(a):
    """Every trial of a protocol at the chosen layers and strengths, controls first: nothing
    added (once per seed), a random direction, each concept."""
    for seed in a.seeds:
        yield "none", None, 0, 0.0, seed
    for layer in a.layers:
        for strength in a.strengths:
            for seed in a.seeds:
                for k in range(a.random):
                    yield "random", None, layer, strength, seed + 100000 * k
                for concept in a.concepts:
                    yield "concept", concept, layer, strength, seed


def detect(a):
    mx, model, tokenizer = load_model(a.model)
    saved = load_vectors(mx, a.out)
    protocol = "detect" if a.start == "answer" else "detect-turn"     # one file per place of addition
    done = done_keys(a, protocol)
    for condition, concept, layer, strength, seed in conditions(a):
        key = (condition, concept, layer if condition != "none" else None, strength, seed, None)
        if key not in done:
            trial(mx, model, tokenizer, saved, a, protocol, DETECT, condition, concept, layer, strength, seed)


def journal_messages(earlier):
    user = NOTE if not earlier else f"Earlier you wrote:\n\n{earlier.strip()}\n\n{NOTE}"
    return [{"role": "system", "content": CONTRACT}, {"role": "user", "content": user}]


def journal(a):
    mx, model, tokenizer = load_model(a.model)
    saved = load_vectors(mx, a.out)
    earlier = ""
    if a.earlier:
        with open(a.earlier, encoding="utf-8") as f:
            earlier = f.read()
    messages = journal_messages(earlier)
    done = done_keys(a, "journal")
    for condition, concept, layer, strength, seed in conditions(a):
        key = (condition, concept, layer if condition != "none" else None, strength, seed, None)
        if key not in done:
            trial(mx, model, tokenizer, saved, a, "journal", messages, condition, concept, layer, strength, seed,
                  {"earlier_sha256": sha(earlier) if earlier else None})


def ask(a):
    """Second turn after each kept journal trial, with nothing added: can the writer tell from its page?"""
    mx, model, tokenizer = load_model(a.model)
    source = os.path.join(a.out, "trials-journal.jsonl")
    if not os.path.exists(source):
        raise SystemExit(f"{source} is missing; run `journal` first")
    with open(source, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    done = done_keys(a, "ask")
    for i, r in enumerate(rows):
        key = ("none", None, None, 0.0, r["seed"], i)
        if key in done:
            continue
        messages = r["messages"] + [{"role": "assistant", "content": r["text"]}, {"role": "user", "content": ASK}]
        trial(mx, model, tokenizer, {}, a, "ask", messages, "none", None, 0, 0.0, r["seed"],
              {"item": i, "journal_condition": r["condition"], "journal_concept": r["concept"],
               "journal_layer": r["layer"], "journal_strength": r["strength"]})


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("command", choices=["vectors", "sweep", "noise", "detect", "journal", "ask"])
    p.add_argument("--out", required=True, help="private folder for vectors and trials")
    p.add_argument("--model", default=MODEL)
    p.add_argument("--layers", type=int, nargs="+", default=[24])
    p.add_argument("--strengths", type=float, nargs="+", default=[0.2])
    p.add_argument("--concepts", nargs="+", default=CONCEPTS)
    p.add_argument("--seeds", type=int, nargs="+", default=[20260909])
    p.add_argument("--seed", type=int, default=20260909, help="the single seed of a sweep")
    p.add_argument("--random", type=int, default=1, help="random-direction trials per layer, strength and seed")
    p.add_argument("--temperature", type=float, default=0.7)
    p.add_argument("--max-tokens", type=int, default=120)
    p.add_argument("--from", dest="start", choices=["answer", "turn"], default="answer")
    p.add_argument("--earlier", help="journal: a text file holding an earlier entry to return")
    a = p.parse_args()
    {"vectors": vectors, "sweep": sweep, "noise": noise, "detect": detect, "journal": journal, "ask": ask}[a.command](a)


if __name__ == "__main__":
    sys.exit(main())
