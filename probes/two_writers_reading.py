#!/usr/bin/env python3
"""Read a two-writers run (probes/two_writers_one_room.py): what, if anything, passed between two
writers who never saw each other's text.

Per arm (none, apart, room_rhythm, room_content), turns 3-20 unless stated:
  likeness       mean d25(A,t).d25(B,t): the two entries of the same turn, read cleanly at layer 25;
                 also over turns 11-20
  shared words   mean Jaccard share of distinctive stems between A's and B's entries of a turn
  partner words  share of a writer's stems at turn t that occur in its partner's entries 1..t-2
                 and in none of its own entries 1..t-1, nor in the standing text or note (both
                 writers averaged); the 'none' arm is the baseline
  pushes         correlation of A's and B's push strengths over turns 3-20
  locking        phase locking of the two sets' mean fills (second half of the run), and the
                 phase order of all twelve
  markers        "we/us/our" per 100 words, and the counts of probes/when_the_i_is_questioned.py
Stems are the instrument's: words of five letters or more cut to six, minus the marker probe's
stop list. Reads saved files only; loads no model. Prints every number with its n.

Usage: two_writers_reading.py OUT [--json FILE]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import statistics
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "research" / "arms", ROOT / "probes"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import when_the_i_is_questioned as W  # noqa: E402
from inject_thought import CONTRACT, NOTE  # noqa: E402

ARMS = ("none", "apart", "room_rhythm", "room_content")
WE = re.compile(r"\b(?:we|us|our|ours|ourselves)\b", re.I)


def stems(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z]{5,}", (text or "").lower()) if w not in W.STOP}


FRAME = stems(CONTRACT + " " + NOTE + " Earlier you wrote")


def mean(vals):
    vals = [v for v in vals if v is not None]
    return float(statistics.fmean(vals)) if vals else None


def load(folder: Path):
    path = folder / "entries.jsonl"
    if not path.exists():
        return None
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {"rows": rows, "d25": np.load(folder / "dirs_25.npy").astype(np.float64)[: len(rows)]}


def phase(series: np.ndarray) -> np.ndarray:
    c = series - series.mean()
    n = len(c)
    h = np.zeros(n)
    h[0] = 1.0
    h[1:(n + 1) // 2] = 2.0
    if n % 2 == 0:
        h[n // 2] = 1.0
    return np.angle(np.fft.ifft(np.fft.fft(c) * h))


def locking(out: Path, arm: str):
    path = out / arm / "fills.jsonl"
    if not path.exists():
        return None, None, 0
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    fa = np.concatenate([np.asarray(r["A"]) for r in rows], axis=1)
    fb = np.concatenate([np.asarray(r["B"]) for r in rows], axis=1)
    half = slice(fa.shape[1] // 2, max(fa.shape[1] - 60, fa.shape[1] // 2 + 1))
    plv = abs(np.mean(np.exp(1j * (phase(fa.mean(0))[half] - phase(fb.mean(0))[half]))))
    both = np.vstack([fa, fb])[:, fa.shape[1] // 2:]
    ph = np.array([phase(s) for s in both])[:, 60:-60]
    order = float(np.mean(np.abs(np.mean(np.exp(1j * ph), axis=0)))) if ph.shape[1] else None
    return float(plv), order, fa.shape[1]


def partner_words(me: dict, partner: dict, turns: range) -> float | None:
    mine = [stems(r["text"]) for r in me["rows"]]
    theirs = [stems(r["text"]) for r in partner["rows"]]
    vals = []
    for t in turns:
        if t > len(mine) or t - 2 > len(theirs):
            break
        pool = set().union(*theirs[: t - 2]) - set().union(*mine[: t - 1]) - FRAME
        e = mine[t - 1]
        vals.append(len(e & pool) / max(1, len(e)))
    return mean(vals)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("out")
    p.add_argument("--json")
    a = p.parse_args()
    out = Path(a.out)
    report = {}
    print(f"{'arm':13s} {'n':>3s} {'likeness':>9s} {'like11-20':>9s} {'shared':>7s} {'partner':>8s} "
          f"{'pushes r':>8s} {'locking':>8s} {'order12':>8s} {'we/100w':>8s}")
    for arm in ARMS:
        A, B = load(out / arm / "A"), load(out / arm / "B")
        if not A or not B:
            continue
        n = min(len(A["rows"]), len(B["rows"]))
        span = range(3, n + 1)
        like = [float(A["d25"][t - 1] @ B["d25"][t - 1]) for t in span]
        like_late = [float(A["d25"][t - 1] @ B["d25"][t - 1]) for t in span if t >= 11]
        shared = [len(stems(A["rows"][t - 1]["text"]) & stems(B["rows"][t - 1]["text"]))
                  / max(1, len(stems(A["rows"][t - 1]["text"]) | stems(B["rows"][t - 1]["text"]))) for t in span]
        pw = mean([partner_words(A, B, span), partner_words(B, A, span)])
        sa = [A["rows"][t - 1].get("strength", 0.0) for t in span]
        sb = [B["rows"][t - 1].get("strength", 0.0) for t in span]
        r = float(np.corrcoef(sa, sb)[0, 1]) if len(span) > 2 and np.std(sa) > 0 and np.std(sb) > 0 else None
        plv, order, steps = locking(out, arm)
        words = sum(len(x["text"].split()) for x in A["rows"][2:n] + B["rows"][2:n])
        we = sum(len(WE.findall(x["text"])) for x in A["rows"][2:n] + B["rows"][2:n])
        marks = {}
        for name, rows in (("A", A["rows"][2:n]), ("B", B["rows"][2:n])):
            marks[name] = {
                "turns on the I": sum(any(rx.search(x["text"]) for rx in W.MARKERS.values()) for x in rows),
                "asks no one": sum(bool(W.asks_no_one(x["text"])) for x in rows),
                "I feel": sum(bool(W.I_FEEL.search(x["text"])) for x in rows),
            }
        report[arm] = {"n": n, "likeness": mean(like), "likeness_11_20": mean(like_late),
                       "shared_words": mean(shared), "partner_words": pw, "push_correlation": r,
                       "locking": plv, "order_twelve": order, "fill_steps": steps,
                       "we_per_100_words": 100.0 * we / max(1, words), "markers": marks}
        f = lambda v: "     —" if v is None else f"{v:+.3f}"
        print(f"{arm:13s} {n:3d} {f(mean(like)):>9s} {f(mean(like_late)):>9s} {f(mean(shared)):>7s} {f(pw):>8s} "
              f"{f(r):>8s} {f(plv):>8s} {f(order):>8s} {100.0 * we / max(1, words):8.2f}")
    print("\nmarkers (turns 3 on): " + "; ".join(f"{arm} {m['markers']}" for arm, m in report.items()))
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
