"""Replay only the Reservoir-led controller on saved Studio writer text.

These are reconstructed content IDs, not inference. Each page gets an
independent test, then a second test in continuous writer order. Never
supply an event, timestamp, expected topic, reader note or earlier text to
a model. No Python model runtime is required.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

import numpy as np

from desktop.ReservoirScope.layer_writer.learned_memory import PER_PAGE, spaced
from desktop.ReservoirScope.layer_writer.prime_mover import PrimeMover, WINDOW
from probes.scope_listener import record


def wait(mover, limit):
    result = []
    for _ in range(limit):
        e = mover.request()
        result.append(e)
        if e["prime_event"]:
            break
    hit = result[-1]["prime_event"] == 2
    return dict(elapsed=sum(r["prime_ticks"] for r in result), hit=hit,
                peak=max(r["prime_peak"] for r in result), windows=len(result))


def fresh(rows, seed, arm, other=None):
    mover = PrimeMover(seed)
    mover.observe(() if arm == "no_writing" else rows)
    if arm == "no_matrix":
        mover.g.fill(0.)
    if arm == "no_trace":
        mover.trace.fill(0.)
    if arm == "rotate":
        # Preserve each unit's mean and energy, displace the sectors.
        mover.trace[:] = np.roll(mover.trace, 1, axis=1)
    if arm == "other_page":
        # Use the next recorded page as a direction control only. Match
        # each unit's energy and leave the original matrix untouched.
        if not other:
            raise ValueError("A nonempty reference page is required")
        field = mover._pattern(other)
        unit = field / np.maximum(np.linalg.norm(field, axis=1, keepdims=True), 1e-12)
        mover.trace[:] = unit * np.linalg.norm(mover.trace, axis=1, keepdims=True)
    if arm == "reverse":
        # The fresh state is zero. A sign inversion gives the same
        # magnitudes for this odd recurrence and a sign-blind gate.
        mover.trace *= -1
    cut = arm in ("cut", "cut_and_clear")
    if cut:
        # Remove the remaining input after 12 updates, strictly before
        # any of the comparison pages has crossed. Keep state and adaptation.
        for _ in range(12):
            mover._step()
        mover.trace.fill(0.)
        if arm == "cut_and_clear":
            mover.g.fill(0.)
    result = wait(mover, 6)
    if cut:
        result["elapsed"] += 12
    return result


def continuous(pages, order, seed):
    # Stop at the first unanswered interval. Do not admit another page
    # unless this trajectory actually opened a turn for it.
    m = PrimeMover(seed)
    outputs = []
    for i in order:
        m.observe(pages[i])
        event = wait(m, 12)
        outputs.append(dict(writer=int(i)+1, **event))
        if not event["hit"]:
            break
    return outputs


def study(pages, seed):
    tests = {}
    for arm in ("intact", "no_writing", "no_matrix", "no_trace", "cut", "cut_and_clear",
                "rotate", "reverse"):
        tests[arm] = [fresh(page, seed, arm) for page in pages]
    if len(pages) > 1 and all(pages):
        tests["other_page"] = [fresh(page, seed, "other_page", pages[(i + 1) % len(pages)])
                               for i, page in enumerate(pages)]
    if any(r["hit"] and r["elapsed"] <= 12 for r in tests["intact"]):
        raise ValueError("A crossing preceded the trace cut")
    order = np.arange(len(pages))
    return dict(fresh=tests, window_size=WINDOW, seed=seed,
                ordered=continuous(pages, order, seed),
                shuffled=continuous(pages, np.random.default_rng(seed).permutation(order), seed))


def main():
    from tokenizers import Tokenizer
    from desktop.ReservoirScope.layer_writer.fullrank_crystal_3d import FUNCTION_STOPWORDS
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("history", type=Path)
    ap.add_argument("tokenizer", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--seed", type=int, default=6125811)
    args = ap.parse_args()
    os.umask(0o077)
    if args.output.exists():
        raise FileExistsError(args.output)
    tok = Tokenizer.from_file(str(args.tokenizer))
    eligible = set()
    for piece, tid in tok.get_vocab().items():
        word = piece.replace("▁", " ").replace("Ġ", " ").strip()
        if re.fullmatch("[A-Za-z]{4,}", word) and word.lower() not in FUNCTION_STOPWORDS:
            eligible.add(tid)
    pages = []
    for i, r in enumerate(json.loads(args.history.read_text())["pages"], 1):
        if i != r["writer"] or hashlib.sha256(r["text"].encode()).hexdigest() != r["sha"]:
            raise ValueError("Expected consecutive, verified writer text")
        ids = tok.encode(r["text"], add_special_tokens=False).ids
        pages.append(spaced([(None, t) for t in ids if t in eligible], PER_PAGE))
    outcome = study(pages, args.seed)
    record(args.output, outcome)
    for arm, cases in outcome["fresh"].items():
        print(arm, sum(r["hit"] for r in cases), [r["elapsed"] for r in cases if r["hit"]])
    for order in ("ordered", "shuffled"):
        print(order, [(r["writer"], r["elapsed"] if r["hit"] else None) for r in outcome[order]])


if __name__ == "__main__":
    main()
