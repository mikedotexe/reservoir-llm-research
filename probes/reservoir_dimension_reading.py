#!/usr/bin/env python3
"""How many directions of a model's state does a reservoir need to hear, to hold what tells one entry from another?

Question (Mike, December 17, 2026): "i'd really like to see us find a solid, larger dimension
for gemma4:31b". In research/arms/native_memory.py the reservoir hears each token's state at one
layer through 16 directions, fitted on a grounding set of entries. On the 12B, of a fresh
reply's own part (what tells it from the other fresh replies) 0.55 lies inside them, as a
cosine; on the 31B, 0.41 (each model's `chains/fresh.json`). This asks how that share grows as
the directions grow, from entries already written, with no model run.

    reservoir_dimension_reading.py <chains dir> [<chains dir> ...] [--ks 8 16 32 64 128]
                                   [--arms none page ...] [--last-turn 30]

`--arms` and `--last-turn` take the same arms and turns from every folder, so that two models
are compared on fits of the same size (the 12B's night ran sixty turns in thirteen arms, the
31B's thirty in seven).

Each chains folder holds one folder per arm with `means.npy` (each entry's mean state at the
layer); entries from turn 2 on (the first is shared by every arm). A folder written by
research/arms/state_sample.py (`sample.json`, and `arms/<arm>.npz`) is read the same way, every
entry kept: there each arm is one run of stored entries, read again through the model. For each arm in turn, the
directions are fitted on every other arm's entries (centred on their mean) and tested on this
arm's entries, two ways:

  own      each entry less its arm's mean: what tells one entry of an arm from another
  apart    each entry less the fitted entries' mean: where it stands among all the others

and two measures for each:

  inside   the mean, over entries, of the length of a unit vector's part in the first k
           directions (the measure of fresh.json, as a cosine)
  share    the share of the summed squared lengths inside the first k directions

The fit cannot have more directions than it has entries less one; a k above that is left out.
Arms' entries are averaged over arms with their counts (n). Chains are not fresh replies: each
arm writes in a voice of its own, so `own` here is within a voice. Read-only; NumPy. Laptop
apparatus writing; never evidence about Astrid or Minime.
"""
import argparse
import json
import os
import sys

import numpy as np


def arms_of(chains, only=None, last_turn=None):
    if os.path.exists(os.path.join(chains, "sample.json")):
        with open(os.path.join(chains, "sample.json"), encoding="utf-8") as f:
            meta = json.load(f)
        out = {}
        for name in meta["arms"]:
            if only and name not in only:
                continue
            with np.load(os.path.join(chains, "arms", f"{name}.npz")) as z:
                m = z["means"].astype(np.float64)[:last_turn]
            if len(m) >= 3:
                out[name] = m
        return meta, out
    with open(os.path.join(chains, "chains.json"), encoding="utf-8") as f:
        meta = json.load(f)
    out = {}
    for name in meta["arms"]:
        if only and name not in only:
            continue
        path = os.path.join(chains, name, "means.npy")
        if os.path.exists(path):
            m = np.load(path).astype(np.float64)[1:last_turn]
            if len(m) >= 3:
                out[name] = m
    return meta, out


def directions(x, k):
    centre = x.mean(axis=0)
    _, s, vt = np.linalg.svd(x - centre, full_matrices=False)
    return centre, vt[:k], s


def measure(vectors, basis):
    lengths = np.linalg.norm(vectors, axis=1)
    keep = lengths > 1e-9
    v, l = vectors[keep], lengths[keep]
    inside = np.linalg.norm((v / l[:, None]) @ basis.T, axis=1)
    share = float(((v @ basis.T) ** 2).sum() / (l ** 2).sum())
    return float(inside.mean()), share, int(keep.sum())


def sweep(chains, ks, only=None, last_turn=None):
    meta, arms = arms_of(chains, only, last_turn)
    rows = {k: {"own": [], "apart": []} for k in ks}
    fitted = {}
    for held, test in arms.items():
        fit = np.concatenate([m for name, m in arms.items() if name != held])
        centre, vt, s = directions(fit, max(ks))
        fitted[held] = len(fit)
        for k in ks:
            if k > len(fit) - 1:
                continue
            basis = vt[:k]
            for kind, vectors in (("own", test - test.mean(axis=0)), ("apart", test - centre)):
                inside, share, n = measure(vectors, basis)
                rows[k][kind].append((inside, share, n))
    return meta, arms, fitted, rows


def pick(rows, ks, threshold):
    """The rule stated in analyses/2026-12-17-reservoir-dimension-31b.md: the smallest k whose
    held-out `own: inside` reaches the threshold, or the largest k given if none does."""
    for k in ks:
        part = rows[k]["own"]
        if part and np.average([p[0] for p in part], weights=[p[2] for p in part]) >= threshold:
            return k
    return max(k for k in ks if rows[k]["own"])


def report(chains, ks, only=None, last_turn=None, threshold=None):
    meta, arms, fitted, rows = sweep(chains, ks, only, last_turn)
    n = sum(len(m) for m in arms.values())
    width = next(iter(arms.values())).shape[1]
    print(f"{chains}\n  model {meta['model']}, layer {meta['layer']}, state width {width}; {len(arms)} arms, {n} entries "
          f"(fitted on {min(fitted.values())} to {max(fitted.values())} entries of the other arms)")
    print(f"  {'k':>5}  {'own: inside':>12} {'share':>6}  {'apart: inside':>14} {'share':>6}")
    for k in ks:
        cells = []
        for kind in ("own", "apart"):
            part = rows[k][kind]
            if not part:
                cells.append(f"{'':>12} {'':>6}" if kind == "own" else f"{'':>14} {'':>6}")
                continue
            w = np.array([p[2] for p in part], dtype=float)
            inside = float(np.average([p[0] for p in part], weights=w))
            share = float(np.average([p[1] for p in part], weights=w))
            cells.append(f"{inside:>12.2f} {share:>6.2f}" if kind == "own" else f"{inside:>14.2f} {share:>6.2f}")
        print(f"  {k:>5}  " + "  ".join(cells))
    if threshold is not None:
        print(f"pick {pick(rows, ks, threshold)} (the smallest k with own: inside of at least {threshold})")
    print()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("chains", nargs="+")
    p.add_argument("--ks", type=int, nargs="+", default=[8, 16, 24, 32, 48, 64, 96, 128, 192, 256])
    p.add_argument("--arms", nargs="+", help="only these arms")
    p.add_argument("--last-turn", type=int, help="only entries up to this turn")
    p.add_argument("--pick", type=float, help="print the smallest k whose own: inside reaches this")
    a = p.parse_args(argv)
    for chains in a.chains:
        report(chains, sorted(set(a.ks)), set(a.arms) if a.arms else None, a.last_turn, a.pick)
    return 0


if __name__ == "__main__":
    sys.exit(main())
