#!/usr/bin/env python3
"""What an entry is made of, and what a lean carries, in a feature dictionary's words.

Question (Mike, December 16, 2026, raising Gemma Scope 2, and of the lean: "that shape.. it
seems like it's a call back"): the instruments of the December accounts pass a direction
forward and read cosines. A sparse dictionary gives directions names. Gemma Scope 2 has
dictionaries for Gemma 3 only, so the writer here is Gemma 3 12B through MLX, under the
standing text and note every other arm has, and what is learned is about that model.

    dictionary_look.py look --out <new private dir> [--entries 8] [--sources 0 1]
                            [--strengths 0.15 0.3] [--layers 24 31] [--max-tokens 200]

Steps, each kept in the folder and skipped on a rerun:

  1. entries.jsonl    fresh entries with nothing returned, one seed each
  2. states.npz       every written token's state at the layers read and at the first
                      layer's two neighbours, from one clean pass over each entry
  3. the fit          does each dictionary give back the states of its own layer, and the
                      first one its own layer's better than a neighbour's? (Whether the
                      published files take the raw state is checked here, never assumed.)
  4. entries          for each entry, the features most active in it beyond the others
  5. directions       a source entry's direction (its mean state less the entries' mean,
                      at the first layer) as the features whose decoder rows point its way
  6. leans.jsonl      entries written with that direction added at the first layer, each
                      beside a twin written at the same seed with nothing added; both read
                      back clean; the features that rise, at each layer read

Everything is local: MLX on this machine, weights and dictionaries from the Hugging Face
cache. Needs NumPy and MLX (the venv the other MLX tools use). Laptop apparatus; never the
beings. A feature's description is where it fired in Google's corpus: evidence about the
feature, not a definition of it.
"""
import argparse
import glob
import json
import os
import sys
import time

try:
    import numpy as np
except ImportError:                                 # the module documents itself without it
    np = None

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inject_thought as it                         # CONTRACT, NOTE, TAPS, render, append, now: one copy
from feature_dictionary import Dictionary, line

FORMAT = "dictionary-look-v0"
MODEL = "mlx-community/gemma-3-12b-it-bf16"
SCOPE = "~/.cache/huggingface/hub/models--google--gemma-scope-2-12b-it/snapshots"
SITE = "resid_post/layer_{layer}_width_16k_l0_medium"
SEED = 20260909
TOP = 12                                            # features named for an entry or a direction
RISEN = 24                                          # features counted as having risen under a lean


def scope_folder(layer, root=SCOPE):
    hits = sorted(glob.glob(os.path.join(os.path.expanduser(root), "*", SITE.format(layer=layer))))
    if not hits:
        raise SystemExit(f"no dictionary for layer {layer} under {root}")
    return hits[-1]


def messages():
    return [{"role": "system", "content": it.CONTRACT}, {"role": "user", "content": it.NOTE}]


def entry_seed(k):
    return (SEED + 7919 * k) % 2**31


def lean_seed(j):
    return (SEED + 104729 + 7919 * j) % 2**31


def unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else v


# ---------------------------------------------------------------- the model

def tap_blocks(model):
    """Make every block of a Gemma 3 text model able to record or add to its output
    (inject_thought.TAPS, keyed by the block's index). A block's output is the site the
    Gemma Scope 2 `resid_post` dictionaries were fitted on (`model.layers.<n>.output` in
    their configuration)."""
    from mlx_lm.models.gemma3_text import TransformerBlock

    class Tapped(TransformerBlock):
        def __call__(self, x, mask=None, cache=None):
            out = TransformerBlock.__call__(self, x, mask, cache)
            tap = it.TAPS.get(self.tap_index)
            return tap(out) if tap is not None else out

    for index, block in enumerate(model.layers):
        if type(block) is not TransformerBlock:
            raise SystemExit(f"unexpected block class {type(block).__name__}; this tool knows gemma3_text.TransformerBlock")
        block.__class__ = Tapped
        block.tap_index = index
    return model


def load_model(name):
    import mlx.core as mx
    from mlx_lm import load
    model, tokenizer = load(name)
    tap_blocks(model).eval()
    stops = set(getattr(tokenizer, "eos_token_ids", None) or []) | {tokenizer.eos_token_id}
    return argparse.Namespace(mx=mx, model=model, tokenizer=tokenizer, name=name, stops=stops)


def write(env, ids, max_tokens, seed, temperature=0.7, add=None):
    """Sample a continuation of `ids` and return its token ids. add = (layer, vector): the
    vector is added to that block's output at every position the entry is written from
    (the last prompt token on); the prompt is read with nothing added."""
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler
    mx = env.mx
    sampler = make_sampler(temp=temperature, top_p=0.95, top_k=64) if temperature > 0 else make_sampler(temp=0.0)
    cache = make_prompt_cache(env.model)
    writing = {"on": False}
    it.TAPS.clear()
    if add is not None:
        layer, vector = add
        v = mx.array(np.asarray(vector, dtype=np.float32))
        it.TAPS[layer] = lambda h: h + v.astype(h.dtype) if writing["on"] else h
    mx.random.seed(int(seed))
    tokens = mx.array(ids)
    out = []
    try:
        if len(ids) > 1:
            env.model(tokens[None, :-1], cache=cache)
            mx.eval([c.state for c in cache])
        writing["on"] = True
        y = tokens[-1:]
        for _ in range(max_tokens):
            logits = env.model(y[None], cache=cache)[:, -1, :]
            y = sampler(logits - mx.logsumexp(logits, axis=-1, keepdims=True))
            token = int(y.item())
            if token in env.stops:
                break
            out.append(token)
    finally:
        it.TAPS.clear()
    return out


def read(env, ids, layers):
    """One clean pass over `ids` with nothing added: every position's state at each layer."""
    mx = env.mx
    got = {}
    it.TAPS.clear()
    for layer in layers:
        def tap(h, layer=layer):
            got[layer] = h
            return h
        it.TAPS[layer] = tap
    try:
        env.model(mx.array(ids)[None])
        mx.eval(list(got.values()))
    finally:
        it.TAPS.clear()
    return {layer: np.array(got[layer][0].astype(mx.float32)) for layer in layers}


# ---------------------------------------------------------------- reading in features

def entry_activity(dictionary, states, spans):
    """Mean activity of every feature over each entry's written tokens: (entries, features)."""
    return np.stack([dictionary.encode(states[a:b]).mean(axis=0) for a, b in spans])


def beyond_the_others(activity, k, top=TOP):
    """The features whose mean activity in entry k most exceeds their mean over the other entries."""
    diff = activity[k] - np.delete(activity, k, axis=0).mean(axis=0)
    return [(int(i), float(diff[i])) for i in np.argsort(-diff)[:top] if diff[i] > 0]


def points_toward(dictionary, direction, top=TOP):
    """The features whose decoder rows have the largest positive cosine with a direction."""
    named = dictionary.of_direction(direction, top=dictionary.features)
    return [(i, c) for i, c in named if c > 0][:top]


def risen(dictionary, leaned, twin, top=RISEN):
    """The features whose mean activity is most above the twin's when an entry is read back."""
    diff = dictionary.encode(leaned).mean(axis=0) - dictionary.encode(twin).mean(axis=0)
    return [(int(i), float(diff[i])) for i in np.argsort(-diff)[:top] if diff[i] > 0]


def shared(a, b):
    return sorted({i for i, _ in a} & {i for i, _ in b})


# ---------------------------------------------------------------- the look

def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def written_states(env, prompt, rows, layers):
    """States of every written token of every row at each layer, and each row's span."""
    parts, spans, at = {layer: [] for layer in layers}, [], 0
    for r in rows:
        got = read(env, prompt + r["ids"], layers)
        for layer in layers:
            parts[layer].append(got[layer][len(prompt):])
        spans.append((at, at + len(r["ids"])))
        at += len(r["ids"])
    return {layer: np.concatenate(parts[layer]) for layer in layers}, spans


def look(a):
    if np is None:
        raise SystemExit("NumPy is needed")
    os.makedirs(a.out, exist_ok=True)
    first = a.layers[0]
    near = [first - 1, first + 1]
    env = load_model(a.model)
    prompt = list(it.render(env.tokenizer, messages()))
    say = env.tokenizer.decode
    report = {"format": FORMAT, "model": a.model, "layers": a.layers, "seed": SEED, "max_tokens": a.max_tokens,
              "contract_sha256": it.sha(it.CONTRACT), "note": it.NOTE, "prompt_tokens": len(prompt), "written_at": it.now()}

    # 1. fresh entries
    path = os.path.join(a.out, "entries.jsonl")
    rows = read_rows(path)
    for k in range(len(rows), a.entries):
        t = time.time()
        ids = write(env, prompt, a.max_tokens, entry_seed(k))
        row = {"format": FORMAT, "entry": k, "seed": entry_seed(k), "model": a.model, "ids": ids, "tokens": len(ids),
               "text": say(ids), "seconds": round(time.time() - t, 1), "at": it.now()}
        it.append(path, row)
        rows.append(row)
        print(f"entry {k} · {len(ids)} tok · {row['seconds']}s · {' '.join(row['text'].split())[:90]}", flush=True)

    # 2. their states, read back clean
    path = os.path.join(a.out, "states.npz")
    every = sorted(set(a.layers) | set(near))
    if os.path.exists(path):
        with np.load(path) as z:
            states, spans = {layer: z[f"L{layer}"] for layer in every}, [tuple(s) for s in z["spans"]]
    else:
        states, spans = written_states(env, prompt, rows, every)
        np.savez(path, spans=np.array(spans), **{f"L{layer}": states[layer] for layer in every})
    nu = float(np.linalg.norm(states[first], axis=1).mean())
    report["tokens_read"], report["nu"] = int(len(states[first])), round(nu, 2)

    # 3. the fit
    dictionaries = {layer: Dictionary(scope_folder(layer, a.scope)) for layer in a.layers}
    report["fit"] = {}
    for layer, d in dictionaries.items():
        for at in ([layer] + near if layer == first else [layer]):
            e = d.explained(states[at])
            report["fit"][f"dictionary {layer} on layer {at}"] = {k: round(v, 4) if isinstance(v, float) else v for k, v in e.items()}
            print(f"fit: the layer-{layer} dictionary on layer-{at} states: variance explained {e['variance_explained']:.3f}, "
                  f"{e['active_per_state']:.1f} features active per token ({e['states']} tokens)", flush=True)

    # 4. the entries in features, and 5. the sources' directions
    activity = {layer: entry_activity(d, states[layer], spans) for layer, d in dictionaries.items()}
    means = np.stack([states[first][s:e].mean(axis=0) for s, e in spans])
    centre = means.mean(axis=0)
    described = {}

    def describe(layer, feature):
        key = (layer, feature)
        if key not in described:
            described[key] = line(dictionaries[layer].describe(feature, decode=say, places=2))
        return described[key]

    report["entries"], report["sources"] = [], []
    for k, r in enumerate(rows):
        own = {layer: beyond_the_others(activity[layer], k) for layer in a.layers}
        report["entries"].append({"entry": k, "tokens": r["tokens"], "text": r["text"],
                                  "beyond_the_others": {str(layer): own[layer] for layer in a.layers}})
        print(f"\nentry {k}: {' '.join(r['text'].split())[:200]}", flush=True)
        for i, x in own[first][:5]:
            print(f"  +{x:7.1f}  {describe(first, i)}", flush=True)
    directions = {}
    for k in a.sources:
        directions[k] = unit(means[k] - centre)
        toward = points_toward(dictionaries[first], directions[k])
        own = beyond_the_others(activity[first], k)
        both = shared(toward, own)
        report["sources"].append({"entry": k, "points_toward": toward, "beyond_the_others": own, "shared": both})
        print(f"\nthe direction of entry {k} points toward (cosine with the feature's decoder row); "
              f"{len(both)} of these {len(toward)} are also among the {len(own)} most active in it beyond the others: {both}", flush=True)
        for i, c in toward:
            print(f"  {c:+.3f}  {describe(first, i)}", flush=True)

    # 6. leans, each beside a twin
    path = os.path.join(a.out, "leans.jsonl")
    leans = read_rows(path)
    done = {(r["source"], r["strength"], r["seed"]) for r in leans}
    plan = [(None, 0.0, lean_seed(j)) for j in range(a.twins)]
    plan += [(k, s, lean_seed(j)) for k in a.sources for s in a.strengths for j in range(a.twins)]
    for k, strength, seed in plan:
        if (k, strength, seed) in done:
            continue
        t = time.time()
        add = None if k is None else (first, directions[k] * (strength * nu))
        ids = write(env, prompt, a.max_tokens, seed, add=add)
        row = {"format": FORMAT, "source": k, "strength": strength, "seed": seed, "added_at": None if k is None else first,
               "ids": ids, "tokens": len(ids), "text": say(ids), "seconds": round(time.time() - t, 1), "at": it.now()}
        it.append(path, row)
        leans.append(row)
        print(f"lean source {k} x{strength} seed {seed} · {len(ids)} tok · {row['seconds']}s · {' '.join(row['text'].split())[:90]}", flush=True)
    path = os.path.join(a.out, "lean-states.npz")
    if os.path.exists(path):
        with np.load(path) as z:
            lstates, lspans = {layer: z[f"L{layer}"] for layer in a.layers}, [tuple(s) for s in z["spans"]]
    else:
        lstates, lspans = written_states(env, prompt, leans, a.layers)
        np.savez(path, spans=np.array(lspans), **{f"L{layer}": lstates[layer] for layer in a.layers})
    twin = {r["seed"]: n for n, r in enumerate(leans) if r["source"] is None}
    own = {k: {layer: beyond_the_others(activity[layer], k) for layer in a.layers} for k in a.sources}
    report["leans"] = []
    for n, r in enumerate(leans):
        if r["source"] is None or r["seed"] not in twin or not r["tokens"]:
            continue
        s, e = lspans[n]
        ts, te = lspans[twin[r["seed"]]]
        out = {"source": r["source"], "strength": r["strength"], "seed": r["seed"], "tokens": r["tokens"], "text": r["text"], "risen": {}}
        for layer, d in dictionaries.items():
            up = risen(d, lstates[layer][s:e], lstates[layer][ts:te])
            out["risen"][str(layer)] = {"features": up, **{f"of_source_{k}": shared(up, own[k][layer]) for k in a.sources}}
        mean = lstates[first][s:e].mean(axis=0)
        out["cos_sources"] = {str(k): round(float(unit(mean - centre) @ directions[k]), 4) for k in a.sources}
        report["leans"].append(out)
        counts = ", ".join(f"layer {layer}: " + "; ".join(f"{len(out['risen'][str(layer)][f'of_source_{k}'])} of source {k}'s" for k in a.sources)
                           for layer in a.layers)
        print(f"\nlean source {r['source']} x{r['strength']} seed {r['seed']}: of the {RISEN} features that rose most over the twin, {counts}; "
              f"cosine with each source's direction {out['cos_sources']}\n  {' '.join(r['text'].split())[:300]}", flush=True)
        for i, x in out["risen"][str(first)]["features"][:5]:
            print(f"  +{x:7.1f}  {describe(first, i)}", flush=True)
    report["described"] = {f"{layer}:{feature}": text for (layer, feature), text in sorted(described.items())}
    with open(os.path.join(a.out, "look.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print(f"\nwritten: {os.path.join(a.out, 'look.json')}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="protocol", required=True)
    s = sub.add_parser("look")
    s.add_argument("--out", required=True)
    s.add_argument("--model", default=MODEL)
    s.add_argument("--scope", default=SCOPE, help="the snapshots folder of the dictionaries' repository in the Hugging Face cache")
    s.add_argument("--layers", type=int, nargs="+", default=[24, 31], help="layers with a dictionary; directions and leans use the first")
    s.add_argument("--entries", type=int, default=8)
    s.add_argument("--sources", type=int, nargs="+", default=[0, 1])
    s.add_argument("--strengths", type=float, nargs="+", default=[0.15, 0.3], help="of the first layer's mean state norm")
    s.add_argument("--twins", type=int, default=2, help="seeds per lean; each has a twin written with nothing added")
    s.add_argument("--max-tokens", type=int, default=200)
    a = p.parse_args()
    if max(a.sources) >= a.entries:
        raise SystemExit("a source is not among the entries")
    look(a)


if __name__ == "__main__":
    main()
