"""Teacher-force a Studio conversation. Only the preceding reply is visible.

The model can differ from the original writer. No earlier text is inserted as
recall. Human notes are never fit as targets. The ledger records first observed
token IDs, not semantic provenance. Use scope_page_sources for phrase evidence.
"""
import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re

import numpy as np

from desktop.ReservoirScope.layer_writer.learned_memory import History, PageReadout, Readout, SourceLedger
from desktop.ReservoirScope.layer_writer.memory_flow import TokenWindow
from probes.scope_listener import Guard, Small, frame, identity, record


@dataclass(frozen=True)
class Example:
    state: np.ndarray
    target: int
    turn: int
    position: int
    first: tuple


class Ledger(SourceLedger):
    def accept(self, turn, tokens, positions, states):
        self.observe("writer", turn, tokens)
        return tuple(Example(x, int(tokens[i]), turn, int(i), self.first[int(tokens[i])])
                     for i, x in zip(positions, states, strict=True))


def columns(groups):
    return tuple(tuple((e.state, e.target) for e in g) for g in groups)


def inputs(history, encode, name):
    """Rebuild each prefix at a genuine turn boundary, including the prior note if any."""
    start, user, end, model, _ = frame(name)
    opening = encode(history["opening"])
    header = start + user + opening + end + model
    window = TokenWindow(tuple(header))
    for i, page in enumerate(history["pages"], 1):
        if (i != page["writer"] or not page["text"]
                or hashlib.sha256(page["text"].encode()).hexdigest() != page["sha"]):
            raise ValueError("Expected intact consecutive nonempty replies")
        note = encode(page["note"]) if page["note"] else []
        if i == 1 and note:
            raise ValueError("Opening must be a separate field")
        bridge = [] if i == 1 else end + (user + note + end if note else []) + model
        tokens = encode(page["text"])
        window.keep_latest_reply()
        prefix, rolled = window.begin(bridge, note=bool(note), limit=8192, reserve=1024)
        if rolled or len(prefix) + len(tokens) > 8192:
            raise ValueError("Study requires one complete previous reply in view")
        if i > 1 and (len(window.blocks) != 1 or window.blocks[0][2] != tuple(previous)):
            raise ValueError("Unexpected retained history")
        yield i, prefix, note, tokens
        previous = tokens
        window.accept(tokens)


def redistribute(base, values, mask):
    """Match Studio's content mass correction at unit temperature in float64."""
    keep = np.where(mask, base, -np.inf)
    m = keep.max(axis=1, keepdims=True)
    old = np.exp(keep - m)
    shift = values - values.max(axis=1, keepdims=True)
    new = old * np.exp(shift)
    norm = np.log(new.sum(1, keepdims=True) / old.sum(1, keepdims=True))
    return np.where(mask, base + shift - norm, base)


def metrics(base, values, mask, ids, stops):
    """One conditional comparison per teacher-forced target."""
    adjusted = redistribute(base, values, mask)

    def probs(scores):
        p = np.exp(scores - scores.max(axis=1, keepdims=True))
        return p / p.sum(axis=1, keepdims=True)

    raw, changed = probs(base), probs(adjusted)
    k = np.arange(len(ids))
    gap = np.abs(raw - changed)
    return np.stack([adjusted[k, ids] - base[k, ids], gap.sum(1) * .5,
                     gap[:, list(stops)].max(1)], axis=1)


def states(reader, prefix, tokens, eligible, guard):
    # State at offset -1 predicts that offset's token. Never include the target itself.
    mx = reader.mx
    cache = reader.cache_fn(reader.net)
    seq = prefix + tokens[:-1]
    positions = np.flatnonzero(eligible[tokens])
    indices = positions + len(prefix) - 1
    for first in range(0, len(seq), 96):
        guard()
        chunk = seq[first:first+96]
        h = reader.net.model(mx.array([chunk]), cache=cache)
        mx.eval(h)
        chosen = (indices >= first) & (indices < first + len(chunk))
        if not chosen.any():
            continue
        selection = h[0, mx.array((indices[chosen]-first).astype(np.int32))]
        logits = reader.net.model.embed_tokens.as_linear(selection)
        mx.eval(selection, logits)
        yield positions[chosen], np.array(selection.astype(mx.float32)), np.array(logits.astype(mx.float32))


def replay(reader, history, output, guard, model, forks=None):
    from desktop.ReservoirScope.layer_writer.fullrank_crystal_3d import FUNCTION_STOPWORDS
    encode = reader.encode
    mx = reader.mx
    header = next(inputs(history, encode, "Qwen"))[1]
    ref = reader.begin(header)
    check = reader.net.model(mx.array([header]), cache=reader.cache_fn(reader.net))
    check = reader.net.model.embed_tokens.as_linear(check)[0, -1].astype(mx.float32)
    if not np.array_equal(ref, np.array(check)):
        raise ValueError("Backend output projection mismatch")
    stops = frame("Qwen")[-1]
    eligible = np.zeros(len(ref), dtype=bool)
    for piece, tid in reader.tok.get_vocab().items():
        s = piece.replace("Ġ", " ").replace("▁", " ").strip()
        if (tid < len(ref) and tid not in stops and re.fullmatch("[A-Za-z]{4,}", s)
                and s.lower() not in FUNCTION_STOPWORDS):
            eligible[tid] = True
    bank, ledger = History(), Ledger()
    ledger.observe("opening", 0, encode(history["opening"]))
    report = []
    for turn, prefix, note, tokens in inputs(history, encode, "Qwen"):
        groups = bank.groups()
        fitted = columns(groups)
        head = PageReadout.fit(np, fitted, eligible)
        page_ids = [g[0].turn for g in groups]
        if any(n >= turn - 1 for n in page_ids):
            raise AssertionError("Visible or future page in memory")
        if forks and turn in (5, 8):
            from probes.scope_page_forks import generate
            generate(reader, turn-1, prefix, note, page_ids, head, eligible, forks, guard, model)
        ledger.observe("note", turn, note)
        data = dict(writer=turn, pages=page_ids, prefix_size=len(prefix),
                    prefix_hash=hashlib.sha256(np.array(prefix, "<u4").tobytes()).hexdigest(),
                    targets=[], checks=[])
        older = [e for g in groups for e in g]
        data["sources"] = {role: sum(e.first[0] == role for e in older)
                           for role in ("note", "opening", "writer")}
        stored, positions = [], []
        for pos, x, z in states(reader, prefix, tokens, eligible, guard):
            stored.extend(x)
            positions.extend(pos)
            if head is None:
                continue
            pooled, routed, rotated, weights = head.read(np, x)
            if not data["checks"]:
                ref_head = Readout.fit(np, [a for group in fitted for a in group], eligible)
                if not np.allclose(pooled[0], ref_head.delta(np, x[0])[head.columns], atol=2e-5):
                    raise AssertionError("Pooled scores differ")
            ids = np.array(tokens)[pos]
            comparisons = []
            for variant in (pooled, routed, rotated):
                delta = np.zeros_like(z)
                delta[:, head.columns] = variant
                comparisons.append(metrics(z.astype(np.float64), delta.astype(np.float64),
                                           eligible, ids, stops))
            if max(v[:, 2].max() for v in comparisons) > 1e-10:
                raise AssertionError("Changed stop probability")
            for i, (index, target) in enumerate(zip(pos, ids)):
                data["checks"].append(dict(position=int(index), target=int(target),
                    visible=int(target) in prefix or int(target) in tokens[:index],
                    trained=bool(head.lookup[target]), weights=weights[i].tolist(),
                    log_gain=[float(v[i, 0]) for v in comparisons],
                    tv=[float(v[i, 1]) for v in comparisons],
                    stop_error=max(float(v[i, 2]) for v in comparisons)))
        rows = ledger.accept(turn, tokens, positions, stored)
        for c in data["checks"]:
            role, source, start = ledger.first[c["target"]]
            c["first"] = (None if (role, source, start) == ("writer", turn, c["position"])
                          else (role, source, start))
        data["targets"] = [dict(position=e.position, target=e.target, first=e.first) for e in rows]
        bank = bank.accept(rows, ended=True)
        report.append(data)
        record(output, dict(arms=["pooled", "routed", "rotated"], model=model,
                            basis="teacher-forced Gemma transcript, no H6", turns=report))
        print(turn, page_ids, len(rows), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", type=Path)
    ap.add_argument("history", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--forks", type=Path, help="Also generate held-out continuations after pages 4 and 7")
    args = ap.parse_args()
    os.umask(0o077)
    if args.output.exists():
        raise FileExistsError(args.output)
    if args.forks:
        args.forks.mkdir()
    guard = Guard(args.output.parent)
    guard(9)
    reader = Small(args.model)
    try:
        replay(reader, json.loads(args.history.read_text()), args.output, guard, identity(args.model), args.forks)
    finally:
        reader.close()


if __name__ == "__main__":
    main()
