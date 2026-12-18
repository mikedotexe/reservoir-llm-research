#!/usr/bin/env python3
"""Fork a saved chain of native_memory.py at one turn, so that the runner goes on from there.

Question (Mike, December 17, 2026): "If every entry gets imbued with a partial memory of the
thing before, it might/does have some effect on the next response, and then that's fed in..
so informationally, there is this hazy lineage of memory in there", and: "even if one entry
doesn't 'survive' the whole thing it shaped it along the way and led to its end result".
To see what one turn's passing does to the turns after it, a chain is cut at turn N and
written on from there with that one passing changed. The runner is not changed: it resumes
an arm from its saved files ("arrays first, the row last"), so a fork is a copy of the arm's
folder cut back to N entries, with at most one row of `dirs.npy` replaced.

    fork_chain.py --chains <chains dir> --arm lean-soft --at 20 --out <new chains dir>
                  [--swap ARM:ENTRY | --gap]

  (nothing)    the copy alone: the runner should write turn N+1 on exactly as it did
  --swap A:E   the direction passed at turn N+1 is entry E of arm A of the same chains folder
               (same centre), in place of entry N's own
  --gap        nothing is passed at turn N+1: the row is zeros, and a lean of zeros adds
               nothing (`lean_vector` scales the row, it does not normalise it)

Only the lean at turn N+1 reads the replaced row; from N+2 on each turn leans on the entry
the fork itself wrote. The replaced row is also what later rows' `cos_previous` were taken
against, so a reading of a fork takes directions from `means.npy`, which is untouched. The
fresh centre (`fresh.npz` and its two companions) is copied, so no fresh replies are
written again. `fork.json` in the new folder says what was done.

Then, with the MLX environment named in native_memory.py's header:

    native_memory.py chains --out <new chains dir> --arms <arm> --turns M --strength S
        --max-tokens 300 --ground <ground.npz>

Standard library and NumPy. Laptop apparatus writing; never evidence about Astrid or Minime.
"""
import argparse
import json
import os
import shutil
import sys

import numpy as np

ARRAYS = ("dirs", "leans", "reservoir", "means")


def lines(path):
    with open(path, encoding="utf-8") as f:
        return [line for line in f if line.strip()]


def fork(chains, arm, at, out, swap=None, gap=False):
    source = os.path.join(chains, arm)
    rows = lines(os.path.join(source, "entries.jsonl"))
    if not 1 <= at < len(rows):
        raise SystemExit(f"--at must be from 1 to {len(rows) - 1}: the chain holds {len(rows)} entries")
    if os.path.exists(out):
        raise SystemExit(f"{out} exists; a fork starts in a new folder")
    target = os.path.join(out, arm)
    os.makedirs(target)
    for name in ("fresh.npz", "fresh.json", "fresh.jsonl"):
        if os.path.exists(os.path.join(chains, name)):
            shutil.copy2(os.path.join(chains, name), os.path.join(out, name))
    with open(os.path.join(target, "entries.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(rows[:at])
    arrays = {name: np.load(os.path.join(source, f"{name}.npy"))[:at] for name in ARRAYS}
    ends = np.load(os.path.join(source, "heard_ends.npy"))[:at]
    heard = np.load(os.path.join(source, "heard.npy"))[:int(ends[-1])]
    record = {"from": os.path.abspath(source), "arm": arm, "at": at, "entries_kept": at, "change": "none"}
    if swap:
        other, entry = swap.split(":")
        entry = int(entry)
        foreign = np.load(os.path.join(chains, other, "dirs.npy"))
        if not 1 <= entry <= len(foreign):
            raise SystemExit(f"{other} holds {len(foreign)} entries")
        arrays["dirs"][at - 1] = foreign[entry - 1]
        record.update(change="swap", swap_arm=other, swap_entry=entry,
                      cos_replaced_with_own=float(foreign[entry - 1] @ np.load(os.path.join(source, "dirs.npy"))[at - 1]))
    elif gap:
        arrays["dirs"][at - 1] = 0.0
        record.update(change="gap")
    for name, values in arrays.items():
        np.save(os.path.join(target, f"{name}.npy"), values)
    np.save(os.path.join(target, "heard_ends.npy"), ends)
    np.save(os.path.join(target, "heard.npy"), heard)
    with open(os.path.join(out, "fork.json"), "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1)
    return record


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--chains", required=True)
    p.add_argument("--arm", required=True)
    p.add_argument("--at", type=int, required=True, help="entries kept; the runner writes turn AT+1 next")
    p.add_argument("--out", required=True)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--swap", help="ARM:ENTRY whose direction is passed at turn AT+1 instead")
    g.add_argument("--gap", action="store_true", help="pass nothing at turn AT+1")
    a = p.parse_args(argv)
    print(json.dumps(fork(a.chains, a.arm, a.at, a.out, a.swap, a.gap), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
