#!/usr/bin/env python3
"""After one turn's passing is changed, how long does the change show, and does the chain come back?

Question (Mike, December 17, 2026): "the responses changes a couple times into the future
basically, so that must alter the whole course of things, compared to no injection at all...
even if one entry doesn't 'survive' the whole thing it shaped it along the way and led to its
end result". research/arms/fork_chain.py cuts a saved chain of native_memory.py at turn N and
writes it on from there in folders of their own: unchanged (`same`), with another chain's
entry passed at turn N+1 (`swap`), and with nothing passed at turn N+1 (`gap`). This reads
each fork beside the original chain, turn by turn.

    lineage_cut_reading.py --original <chains dir> --arm lean-soft --forks <dir holding same/ swap/ gap/>
                           [--foreign none:20] [--show]

Per fork and turn from N+1 on:
  same text     the entry is the original's entry of that turn, character for character
  orig          cosine with the original's entry of the same turn
  foreign       cosine with the entry whose direction a swap passed (`--foreign`)
  runs          five-word runs shared with the original's entry of the same turn
  contr         contractions per 100 words (chain_voice_reading.py's count)
  talk, stand   chain_voice_reading.py's word families: the softer lean's casual voice
                ("vibe", "hang out", "I'm down", "chill") and the standing text's terms
                ("runtime", "language agent" and kin)

Cosines are taken as in account 9l: each entry's mean state at the layer (`means.npy`, which a
fork leaves untouched), from the fresh centre, less the original chain's own mean over its
entries after the first, made a unit. `dirs.npy` is not read: a fork replaced one row of it.

For scale, printed first: the original's own likeness k turns back over the same turns.

With --pairs, also each two forks with each other, turn by turn: the cosine of their entries
(same frame) and the five-word runs they share. Added after the first read of December 17,
to see whether two changed forks come back to the original or to each other.

Read-only. NumPy (the MLX environment named in research/arms/native_memory.py). Laptop
apparatus writing; never evidence about Astrid or Minime.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chain_voice_reading as V      # noqa: E402  (contractions and the word families)


def rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def unit(m):
    return m / (np.linalg.norm(m, axis=-1, keepdims=True) + 1e-12)


def contr(text):
    return 100 * len(V.CONTRACTION.findall(text)) / max(1, len(text.split()))


def read(original, arm, forks, foreign):
    mu = np.load(os.path.join(original, "fresh.npz"))["mu"].astype(float)
    base = np.load(os.path.join(original, arm, "means.npy")).astype(float) - mu
    ref = base[1:].mean(axis=0)
    frame = lambda m: unit(np.asarray(m, dtype=float) - mu - ref)
    orig_rows = rows(os.path.join(original, arm, "entries.jsonl"))
    orig_v = frame(np.load(os.path.join(original, arm, "means.npy")))
    other, entry = foreign.split(":")
    f = frame(np.load(os.path.join(original, other, "means.npy"))[int(entry) - 1])
    out = {}
    for name in sorted(os.listdir(forks)):
        folder = os.path.join(forks, name, arm)
        if not os.path.exists(os.path.join(folder, "entries.jsonl")):
            continue
        with open(os.path.join(forks, name, "fork.json"), encoding="utf-8") as fh:
            meta = json.load(fh)
        fork_rows = rows(os.path.join(folder, "entries.jsonl"))
        v = frame(np.load(os.path.join(folder, "means.npy")))
        turns = []
        for r in fork_rows[meta["at"]:]:
            t = r["turn"]
            o = orig_rows[t - 1] if t <= len(orig_rows) else None
            turns.append({
                "turn": t, "same_text": bool(o and o["text"] == r["text"]),
                "orig": float(v[t - 1] @ orig_v[t - 1]) if o else float("nan"),
                "foreign": float(v[t - 1] @ f),
                "runs": len((V.runs(r["text"]) & V.runs(o["text"])) if o else set()),
                "contr": contr(r["text"]), "talk": bool(V.FAMILIES["talk"].search(r["text"])),
                "stand": bool(V.FAMILIES["standing"].search(r["text"])), "text": r["text"],
            })
        out[name] = {"meta": meta, "turns": turns, "vec": v}
    original_turns = [{"turn": r["turn"], "foreign": float(orig_v[r["turn"] - 1] @ f), "contr": contr(r["text"]),
                       "talk": bool(V.FAMILIES["talk"].search(r["text"])), "stand": bool(V.FAMILIES["standing"].search(r["text"]))}
                      for r in orig_rows]
    return out, original_turns, orig_v


def report(a):
    forks, original, orig_v = read(a.original, a.arm, a.forks, a.foreign)
    at = min(f["meta"]["at"] for f in forks.values())
    last = max(t["turn"] for f in forks.values() for t in f["turns"])
    span = range(at + 1, last + 1)
    print(f"original {a.original}/{a.arm}; forks at turn {at}, written to turn {last}; foreign entry {a.foreign}")
    lag = lambda k: np.mean([orig_v[t - 1] @ orig_v[t - 1 - k] for t in span if t - 1 - k >= 1])
    print("  for scale, the original's own likeness k back over these turns: "
          + ", ".join(f"{k}: {lag(k):.2f}" for k in (1, 2, 3, 5, 10)))
    o = {t["turn"]: t for t in original}
    print(f"\n  {'turn':>4} | {'original: foreign contr talk stand':>36} | "
          + " | ".join(f"{name + ': same orig foreign runs contr talk stand':>46}" for name in forks))
    for t in span:
        cells = []
        for name, f in forks.items():
            x = next((y for y in f["turns"] if y["turn"] == t), None)
            cells.append(f"{'':>46}" if x is None else
                         f"{('yes' if x['same_text'] else 'no'):>{len(name) + 6}} {x['orig']:>5.2f} {x['foreign']:>7.2f} {x['runs']:>4} "
                         f"{x['contr']:>5.1f} {('T' if x['talk'] else '.'):>4} {('S' if x['stand'] else '.'):>5}")
        y = o.get(t)
        orig_cell = f"{y['foreign']:>7.2f} {y['contr']:>5.1f} {('T' if y['talk'] else '.'):>4} {('S' if y['stand'] else '.'):>5}" if y else ""
        print(f"  {t:>4} | {orig_cell:>36} | " + " | ".join(cells))
    print()
    windows = [(at + 1, at + 3), (at + 4, last)]
    for name, f in forks.items():
        for lo, hi in windows:
            part = [x for x in f["turns"] if lo <= x["turn"] <= hi]
            base = [o[x["turn"]] for x in part if x["turn"] in o]
            if not part:
                continue
            print(f"  {name:>5} turns {lo}-{hi} (n {len(part)}): same text {sum(x['same_text'] for x in part)}/{len(part)}; "
                  f"orig {np.mean([x['orig'] for x in part]):.2f}; foreign {np.mean([x['foreign'] for x in part]):.2f} "
                  f"(original {np.mean([b['foreign'] for b in base]):.2f}); runs {np.mean([x['runs'] for x in part]):.1f}; "
                  f"contr {np.mean([x['contr'] for x in part]):.1f} (original {np.mean([b['contr'] for b in base]):.1f}); "
                  f"talk {sum(x['talk'] for x in part)}/{len(part)} (original {sum(b['talk'] for b in base)}); "
                  f"stand {sum(x['stand'] for x in part)}/{len(part)} (original {sum(b['stand'] for b in base)})")
    if a.pairs:
        names = list(forks)
        print("\n  each two forks with each other: cosine and shared five-word runs, by turn")
        for i, n1 in enumerate(names):
            for n2 in names[i + 1:]:
                t1 = {x["turn"]: x for x in forks[n1]["turns"]}
                t2 = {x["turn"]: x for x in forks[n2]["turns"]}
                both = [t for t in span if t in t1 and t in t2]
                cos = {t: float(forks[n1]["vec"][t - 1] @ forks[n2]["vec"][t - 1]) for t in both}
                runs = {t: len(V.runs(t1[t]["text"]) & V.runs(t2[t]["text"])) for t in both}
                print(f"  {n1} with {n2}: " + "  ".join(f"{t}:{cos[t]:+.2f}/{runs[t]}" for t in both))
                for lo, hi in windows:
                    part = [t for t in both if lo <= t <= hi]
                    if part:
                        print(f"      turns {lo}-{hi} (n {len(part)}): cosine {np.mean([cos[t] for t in part]):.2f}; "
                              f"runs {np.mean([runs[t] for t in part]):.1f}")
    if a.show:
        for name, f in forks.items():
            for x in f["turns"][:4]:
                print(f"\n## {name} · turn {x['turn']}\n{' '.join(x['text'].split())[:900]}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--original", required=True)
    p.add_argument("--arm", required=True)
    p.add_argument("--forks", required=True)
    p.add_argument("--foreign", default="none:20")
    p.add_argument("--show", action="store_true", help="print the first four entries of each fork")
    p.add_argument("--pairs", action="store_true", help="also each two forks with each other, turn by turn")
    report(p.parse_args(argv))
    return 0


if __name__ == "__main__":
    sys.exit(main())
