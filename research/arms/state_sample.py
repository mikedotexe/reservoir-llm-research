#!/usr/bin/env python3
"""Read a large sample of a model's stored entries through native_memory.py, and keep each entry's mean state.

Question (Mike, December 17, 2026): "i'd really like to see us find a solid, larger dimension
for gemma4:31b, we can do this on volya". native_memory.py fits the reservoir's directions on
a grounding set of about fifty entries, and a fit cannot have more directions than entries.
To see how many directions a model needs, its state is read for many more entries, from many
arms, and each entry's mean state is kept; probes/reservoir_dimension_reading.py then fits
directions on all arms but one and tests them on the one left out.

    state_sample.py --model M --layer L --roots <dir of arm folders> [...] --out <dir>
                    [--per-arm 20] [--min-words 90] [--max-tokens 300] [--skip noise zeros digits]

Each arm folder holds `entries.jsonl` rows with `turn` and `reply` (the open-time runners'
format). From each arm, up to `--per-arm` entries of at least `--min-words` words, spread
evenly over its turns; arms whose name holds a `--skip` word are left out. Each entry is read
exactly as native_memory.py's `ground` reads one (`prepared`, then `read_entry`: its first
`--max-tokens` tokens after the no-page prompt). One file per arm in `<out>/arms/`
(`<arm>.npz`: means, turns, tokens, hesitation means, the entries' SHA-256), so a stopped run
goes on from the arms it has not finished; `<out>/sample.json` says what was read. A file
named STOP in `<out>` stops it at the next arm.

The MLX environment named in native_memory.py's header. Laptop or Mini apparatus writing,
read again; never evidence about Astrid or Minime.
"""
import argparse
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import native_memory as N                       # noqa: E402  (the model, the reading, the rows)

np = N.np


def spread(rows, n):
    """Up to n rows spread evenly over the list."""
    if len(rows) <= n:
        return rows
    step = len(rows) / n
    return [rows[int(i * step)] for i in range(n)]


def arm_folders(roots, skip):
    out = []
    for root in roots:
        for name in sorted(os.listdir(root)):
            path = os.path.join(root, name, "entries.jsonl")
            if os.path.exists(path) and not any(word in name for word in skip):
                out.append((name, path))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--model", default=N.MODEL)
    p.add_argument("--layer", type=int, default=N.LAYER)
    p.add_argument("--roots", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--per-arm", type=int, default=20)
    p.add_argument("--min-words", type=int, default=90)
    p.add_argument("--max-tokens", type=int, default=300)
    p.add_argument("--skip", nargs="*", default=["noise", "zeros", "digits"])
    a = p.parse_args(argv)
    os.makedirs(os.path.join(a.out, "arms"), exist_ok=True)
    arms = arm_folders(a.roots, a.skip)
    names = [n for n, _ in arms]
    if len(set(names)) != len(names):
        raise SystemExit("two roots hold an arm of the same name; give one root at a time")
    env = N.load_model(a.model, a.layer)
    width, started = None, time.time()
    for k, (name, path) in enumerate(arms, 1):
        if os.path.exists(os.path.join(a.out, "STOP")):
            print("stopping: STOP file", flush=True)
            break
        target = os.path.join(a.out, "arms", f"{name}.npz")
        if os.path.exists(target):
            continue
        rows = [r for r in N.read_rows(path) if isinstance(r.get("reply"), str) and len(r["reply"].split()) >= a.min_words]
        rows = spread(sorted(rows, key=lambda r: r.get("turn", 0)), a.per_arm)
        if not rows:
            continue
        means, turns, tokens, hes, shas = [], [], [], [], []
        t = time.time()
        for r in rows:
            text = N.prepared(env, r["reply"].strip(), a.max_tokens)
            read = N.read_entry(env, text)
            means.append(read["states"].mean(axis=0).astype(np.float32))
            turns.append(int(r.get("turn", 0)))
            tokens.append(read["tokens"])
            hes.append(float(np.mean(read["hesitation"])))
            shas.append(hashlib.sha256(text.encode("utf-8")).hexdigest())
        width = int(means[0].shape[0])
        np.savez(target, means=np.stack(means), turns=np.array(turns), tokens=np.array(tokens),
                 hesitation=np.array(hes), sha256=np.array(shas))
        print(f"{k:>3}/{len(arms)} {name}: {len(rows)} entries, {sum(tokens)} tokens, {time.time() - t:.0f}s", flush=True)
    done = sorted(f[:-4] for f in os.listdir(os.path.join(a.out, "arms")) if f.endswith(".npz"))
    with open(os.path.join(a.out, "sample.json"), "w", encoding="utf-8") as f:
        json.dump({"format": "state-sample-v0", "model": a.model, "layer": a.layer, "width": width,
                   "roots": a.roots, "per_arm": a.per_arm, "min_words": a.min_words, "max_tokens": a.max_tokens,
                   "skip": a.skip, "arms": done, "seconds": round(time.time() - started), "written_at": N.now()}, f, indent=1)
    print(f"{len(done)} arms read; {round(time.time() - started)}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
