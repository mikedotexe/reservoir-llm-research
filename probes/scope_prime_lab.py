"""Isolated Qwen3 pilot of reservoir-led and scheduled Learned memory.

Use a local MLX snapshot. H6 is absent in both arms. Each starts from the
same invitation. Match uniforms by model call and token offset, independent
of skipped windows. A changed draw compares two reads on the actual prefix.
After a cap the pilot halts instead of starting a new, unrelated reply.
"""
import argparse
import os
from pathlib import Path
import re

import numpy as np

from desktop.ReservoirScope.layer_writer.learned_memory import History, Readout
from desktop.ReservoirScope.layer_writer.memory_flow import TokenWindow
from probes.scope_listener import Guard, OPENING, Small, frame, identity, record
from probes.scope_page_replay import redistribute

OPEN = OPENING.format("Qwen")
START, USER, END, ASSISTANT, STOPS = frame("Qwen")


class Qwen:
    def __init__(self, reader, header):
        from desktop.ReservoirScope.layer_writer.fullrank_crystal_3d import FUNCTION_STOPWORDS

        self.reader = reader
        self.stops = STOPS
        check = "<|im_start|>user\n" + OPEN + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        if reader.decode(header) != check:
            raise ValueError("Unexpected Qwen template")
        ref = reader.begin(header)
        # Use the same prefill shape for both projections. A singleton
        # projection can select a different backend matmul kernel.
        mx = reader.mx
        h = reader.net.model(mx.array([header]), cache=reader.cache_fn(reader.net))
        projected = reader.net.model.embed_tokens.as_linear(h)[0, -1]
        if not np.array_equal(ref, np.array(projected.astype(mx.float32))):
            raise ValueError("Unexpected Qwen output projection")
        self.cache = None
        self.eligible = np.zeros(len(ref), dtype=bool)
        for piece, tid in reader.tok.get_vocab().items():
            word = piece.replace("Ġ", " ").replace("▁", " ").strip()
            if (tid < len(ref) and tid not in STOPS and re.fullmatch("[A-Za-z]{4,}", word)
                    and word.lower() not in FUNCTION_STOPWORDS):
                self.eligible[tid] = True
        self.decode = reader.decode

    def next(self, ids, *, first):
        reader = self.reader
        mx = reader.mx
        if first:
            self.cache = reader.cache_fn(reader.net)
        h = reader.net.model(mx.array([ids]), cache=self.cache)
        z = reader.net.model.embed_tokens.as_linear(h[:, -1:, :])
        mx.eval(h, z)
        return np.array(h[0, -1].astype(mx.float32)), np.array(z[0, -1].astype(mx.float32))


def distribution(z, hidden, head, eligible):
    if head is not None:
        delta = np.asarray(head.delta(np, hidden), np.float64)
        z = redistribute(z[None, :], delta[None, :], eligible)[0]
    p = np.exp(z - z.max())
    total = p.sum()
    if not np.isfinite(total) or total <= 0:
        raise ValueError("Invalid probability mass")
    return p / total


def draw(p, u):
    cdf = np.cumsum(p)
    return min(len(cdf)-1, int(np.searchsorted(cdf, u*cdf[-1], side="right")))


def complete(driver, prefix, cap, stream, active, ordinary, guard):
    tokens, rows, changes = [], [], []
    stop, largest = None, 0.
    checked = 0
    for offset, u in enumerate(np.random.default_rng(stream).random(cap)):
        guard()
        h, z = driver.next(prefix if not tokens else tokens[-1:], first=not tokens)
        z = np.asarray(z, np.float64)
        p = distribution(z, h, active, driver.eligible)
        t = draw(p, u)
        if active is not ordinary:
            q = distribution(z, h, ordinary, driver.eligible)
            largest = max(largest, float(np.abs(p[list(driver.stops)]-q[list(driver.stops)]).max()))
            if largest > 1e-10:
                raise AssertionError("Stop mass changed on a fixed prefix")
            alt = draw(q, u)
            checked += 1
            if t != alt:
                changes.append(dict(offset=offset, u=float(u), sampled=t, learned_only=alt))
        if t in driver.stops:
            stop = t
            break
        tokens.append(t)
        if driver.eligible[t]:
            rows.append((h, t))
    return dict(prefix=prefix, tokens=tokens, text=driver.decode(tokens), stop=stop,
                capped=stop is None, silent=not tokens, stream=stream, checks=checked,
                changes=changes, max_stop_error=largest), rows


def chain(driver, header, mover, *, seed, windows, calls, cap, guard, save):
    window = TokenWindow(tuple(header))
    history = History()
    called = 0
    arm = "prime" if mover is not None else "learned"
    for index in range(1, windows+1):
        if called >= calls:
            break
        guard()
        event = mover.request(opening=not called) if mover is not None else {}
        item = dict(window=index, **event)
        if event.get("prime_event") == 0:
            save(arm, dict(item, call=None))
            continue
        window.keep_latest_reply()
        prefix, rolled = window.begin(END + ASSISTANT if called else [],
                                      note=False, limit=8192, reserve=cap)
        if rolled:
            raise ValueError("Cannot retain the latest page in full")
        retained = sum(len(body) for _, _, body in window.blocks)
        pages, rows = history.examples(retained_tokens=retained)
        ordinary = Readout.fit(np, rows, driver.eligible)
        active = (mover.fit(np, history, driver.eligible, retained_tokens=retained)
                  if mover is not None else ordinary)
        called += 1
        receipt, new = complete(driver, prefix, cap, [seed, called], active, ordinary, guard)
        save(arm, dict(item, call=called, pages=pages, examples=len(rows), **receipt))
        if receipt["capped"]:
            break
        window.accept(receipt["tokens"])
        if receipt["tokens"]:
            history = history.accept(new, ended=True)
            if mover is not None:
                mover.observe(history.completed[-1])
    return called


def main():
    from desktop.ReservoirScope.layer_writer.prime_mover import PrimeMover
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--seed", type=int, default=6125811)
    ap.add_argument("--windows", type=int, default=12)
    ap.add_argument("--calls", type=int, default=6)
    ap.add_argument("--cap", type=int, default=768)
    ap.add_argument("--prime-only", action="store_true")
    args = ap.parse_args()
    if not (args.seed >= 0 and args.windows >= 1 and args.calls >= 1 and 1 <= args.cap <= 1024):
        ap.error("Use a nonnegative seed, positive windows and calls, and cap 1 through 1024")
    os.umask(0o077)
    os.environ["HF_HUB_OFFLINE"] = "1"
    if args.output.exists() or args.output.with_suffix(".partial").exists():
        raise FileExistsError(args.output)
    guard = Guard(args.output.parent)
    guard(9)
    settings = dict(seed=args.seed, windows=args.windows, cap=args.cap)
    result = dict(model=identity(args.model), opening=OPEN, **settings, h6=False,
                  temperature=1., call_limit=args.calls, prime_only=args.prime_only,
                  complete=False, prime=[], learned=[])

    def save(arm, row):
        result[arm].append(row)
        record(args.output, result)
        print(arm, row["window"], row["call"], len(row.get("tokens", ())),
              row.get("stop"), len(row.get("changes", ())), flush=True)

    reader = Small(args.model)
    try:
        header = START + USER + reader.encode(OPEN) + END + ASSISTANT
        driver = Qwen(reader, header)
        called = chain(driver, header, PrimeMover(args.seed), **settings, calls=args.calls,
                       guard=guard, save=save)
        if not args.prime_only:
            chain(driver, header, None, **settings, calls=called, guard=guard, save=save)
        result["complete"] = True
        record(args.output, result)
    finally:
        reader.close()


if __name__ == "__main__":
    main()
