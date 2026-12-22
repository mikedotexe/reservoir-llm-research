"""Paired source diagnostic on synthetic exchanges, isolated from Studio.

Swap nouns between a writer turn and a note. The echo is teacher-forced.
Measure discrimination between paired histories, not free source recognition.
"""
import argparse
import hashlib
import os
from pathlib import Path

import numpy as np

from desktop.ReservoirScope.layer_writer.memory_flow import TokenWindow
from desktop.ReservoirScope.layer_writer.learned_memory import SourceLedger
from probes.scope_listener import Guard, Small, frame, identity, record, OPENING

PAIRS = ("shadow train", "bottle station", "circle clock", "garden ladder",
         "candle bridge", "mirror star", "silver island", "orange glass",
         "river paper", "room stone", "apple pocket", "table wheel")


def scenario(encode, words, writer_first, swap):
    """The writer can precede or follow the note. The note always occupies the middle slot."""
    start, user, end, model, _ = frame("Qwen")
    header = start + user + encode(OPENING.format("Qwen")) + end + model
    window = TokenWindow(tuple(header))
    ledger = SourceLedger()
    ledger.observe("opening", 0, header)
    nouns = [encode(" " + word) for word in words]
    if any(len(seq) != 1 for seq in nouns):
        raise ValueError("This test requires one token per noun")
    ids = [n[0] for n in nouns]
    def label(word):
        return encode(f"Here is the {word}.")
    filler = encode("A pause.")
    writer = label(words[int(swap)])
    note = label(words[1-int(swap)])
    first, second = (writer, filler) if writer_first else (filler, writer)
    echo = encode(f"There is the {words[0]} and the {words[1]}.")
    for i, (bridge, body) in enumerate([
        ([], first), (end + user + note + end + model, second), (end + model, echo)
    ], 1):
        if i == 2:
            ledger.observe("note", i, note)
        prefix, rolled = window.begin(bridge, note=i == 2, limit=1024, reserve=64)
        if rolled:
            raise AssertionError("Early eviction")
        ledger.observe("writer", i, body)
        window.accept(body)
    positions = [len(prefix) + echo.index(t) for t in ids]
    if any(echo.count(t) != 1 for t in ids):
        raise ValueError("Expected each noun exactly once in the echo")
    observed = [ledger.first[t][0] for t in ids]
    if observed != (["note", "writer"] if swap else ["writer", "note"]):
        raise AssertionError("Lost the first speaker")
    window.keep_latest_reply()
    reset, _ = window.begin(end + model, note=False, limit=1024, reserve=64)
    if reset != header + echo + end + model:
        raise AssertionError("Original attribution retained")
    return prefix + echo, positions, reset, observed


def discriminations(differences):
    """Fit direction on all other noun pairs and one relative order at a time.

    Input axes are pair, writer timing, noun slot, pre/post, hidden dimension.
    A pairwise win scores the writer-first-use state above the note-first-use state.
    """
    n, orders, slots, points, _ = differences.shape
    rows = []
    for i in range(n):
        train = np.delete(differences, i, 0)
        for order in range(orders):
            for slot in range(slots):
                for point in range(points):
                    x = differences[i, order, slot, point]
                    for how, subset in (("balanced", train), ("reverse_order", train[:, [1-order]])):
                        direction = subset[:, :, :, point].mean((0, 1, 2))
                        margin = float(direction @ x)
                        rows.append(dict(pair=i, timing=order, slot=slot, point=point,
                                         training=how, margin=margin,
                                         credit=.5 if margin == 0 else float(margin > 0)))
    return rows


def experiment(reader, guard):
    def hidden(ids):
        guard()
        h = reader.net.model(reader.mx.array([ids]), cache=reader.cache_fn(reader.net))
        return np.array(h[0].astype(reader.mx.float32))

    diffs, evidence = [], []
    for pair in PAIRS:
        orderings = []
        for earlier in (True, False):
            both = []
            for swap in (False, True):
                seq, pos, reset, roles = scenario(reader.encode, pair.split(), earlier, swap)
                h = hidden(seq)
                last = hidden(reset)[-1]
                both.append((reset, last, h[np.array(pos)[:, None] + np.array([-1, 0])]))
                evidence.append(dict(pair=pair, writer_precedes_note=earlier, swapped=swap,
                                     sources=roles, prefix=seq, positions=pos,
                                     reset=reset, after_eviction=hashlib.sha256(last.tobytes()).hexdigest()))
            if both[0][0] != both[1][0] or not np.array_equal(both[0][1], both[1][1]):
                raise AssertionError("Prefixes or hidden states differ after eviction")
            difference = both[0][2] - both[1][2]
            difference[1] *= -1
            orderings.append(difference)
        diffs.append(orderings)
    return dict(histories=evidence, tests=discriminations(np.array(diffs)))


def fixed_words(encode, words, reverse, note_first, equal_length):
    """Hold the *words* fixed and switch only their frames. Diagnostic sequences
    can include adjacent turns of the same role. No content is generated.
    """
    start, user, end, assistant, _ = frame("Qwen")
    writer = assistant[:len(user)] if equal_length else assistant
    ids = start + user + encode(OPENING.format("Qwen")) + end + assistant + encode("A pause.") + end
    roles = [user, writer] if note_first else [writer, user]
    for marker, word in zip(roles, words[::-1] if reverse else words, strict=True):
        ids += marker + encode(f"Here is the {word}.") + end
    ids += assistant
    echo = encode(f"There is the {words[0]} and the {words[1]}.")
    positions = [len(ids) + echo.index(encode(" " + word)[0]) for word in words]
    return ids + echo, positions


def role_swap(reader, guard):
    """Contrast writer vs note for the same noun in the same historical slot."""
    report = {}
    for equal in (False, True):
        diffs, evidence = [], []
        for pair in PAIRS:
            conditions = []
            for reverse in (False, True):
                states = []
                inputs = []
                for note_first in (False, True):
                    seq, pos = fixed_words(reader.encode, pair.split(), reverse, note_first, equal)
                    guard()
                    h = reader.net.model(reader.mx.array([seq]), cache=reader.cache_fn(reader.net))
                    h = np.array(h[0].astype(reader.mx.float32))
                    states.append(h[np.array(pos)[:, None] + np.array([-1, 0])])
                    inputs.append(seq)
                if equal and sum(a != b for a, b in zip(*inputs, strict=True)) != 2:
                    raise AssertionError("More than the two role IDs changed")
                contrast = states[0] - states[1]
                contrast[int(not reverse)] *= -1
                conditions.append(contrast)
                evidence.append(dict(pair=pair, reverse=reverse, ids=inputs, positions=pos))
            diffs.append(conditions)
        report["two_ids" if equal else "full_frames"] = dict(
            histories=evidence, tests=discriminations(np.array(diffs)))
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--role-swap", action="store_true", help="Change frames with noun positions fixed")
    args = ap.parse_args()
    os.umask(0o077)
    if args.output.exists():
        raise FileExistsError(args.output)
    guard = Guard(args.output.parent)
    guard(9)
    reader = Small(args.model)
    try:
        result = role_swap(reader, guard) if args.role_swap else experiment(reader, guard)
        record(args.output, dict(model=identity(args.model), **result))
    finally:
        reader.close()


if __name__ == "__main__":
    main()
