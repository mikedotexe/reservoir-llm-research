#!/usr/bin/env python3
"""When a journal writer is asked about an earlier entry, does it describe that entry, or its newest one?

Question (December 17, 2026, post hoc): reading the third tranche's first seed by eye, the arm
whose older pages were deleted (`gone-late`) answered "what was entry [n] about?" for entries
it no longer held, and the answers read like its newest page. This counts that, for every arm,
from what the runner already stored. It was written after the answers were read, so it is a
description of one run, not a test of a stated reading.

    journal_notes_substitution.py <run dir holding run.json and one folder per arm> [...]

For each arm and each distance back (3, 10, 30; one back is left out, since there the entry
asked about is the newest), every answer is put in one of four rows:

  absent     the answer says the entry is not there (the reading probe's `absent*` marker)
  asked      otherwise, the answer's direction lies nearest the entry asked about
  newest     otherwise, nearest the newest entry, the one written just before the question
  other      otherwise, nearest some other entry

"Direction" is the runner's: the answer's mean state at the layer less the grounding mean,
against each entry's (`cos_entries` in asks.jsonl). Beside the rows: the mean share of the
asked entry's distinctive word stems, and of the newest entry's, that the answers use
(distinctive as in journal_notes_reading.py: found in that entry and at most one other).

Read-only; standard library. Laptop apparatus writing; never evidence about Astrid or Minime.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import journal_notes_reading as J        # noqa: E402  (absent*, and the readers it uses)
import native_memory_reading as R        # noqa: E402


def lines(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def classify(q):
    """absent, asked, newest or other, for one stored question."""
    if J.says_absent(q["text"]):
        return "absent"
    cos = q["cos_entries"]
    if not cos:
        return "other"
    nearest = max(range(len(cos)), key=lambda i: cos[i]) + 1
    if nearest == q["entry"]:
        return "asked"
    if nearest == q["turn"] - 1:
        return "newest"
    return "other"


def read(directory):
    with open(os.path.join(directory, "run.json"), encoding="utf-8") as f:
        meta = json.load(f)
    out = {}
    for arm in meta["arms"]:
        entries = lines(os.path.join(directory, arm, "entries.jsonl"))
        asks = lines(os.path.join(directory, arm, "asks.jsonl"))
        marks = R.distinctive({r["turn"]: r["text"] for r in entries})
        rows = []
        for q in asks:
            if q["back"] == 1:
                continue
            words = R.long_words(q["text"])
            rows.append({"back": q["back"], "turn": q["turn"], "kind": classify(q),
                         "asked_words": R.share(words, marks.get(q["entry"], set())),
                         "newest_words": R.share(words, marks.get(q["turn"] - 1, set()))})
        out[arm] = rows
    return meta, out


def report(directory):
    meta, arms = read(directory)
    print(f"run {directory}: seed {meta['seed']}; model {meta['model']}")
    backs = sorted({r["back"] for rows in arms.values() for r in rows})
    width = max(len(a) for a in arms)
    head = " ".join(f"{f'{b} back: absent':>15} {'asked':>6} {'newest':>7} {'other':>6} {'words asked/newest':>19}" for b in backs)
    print(f"  {'arm':>{width}} {head}")
    totals = {}
    for arm, rows in arms.items():
        cells = []
        for b in backs:
            part = [r for r in rows if r["back"] == b]
            n = len(part)
            count = {k: sum(r["kind"] == k for r in part) for k in ("absent", "asked", "newest", "other")}
            for k, v in count.items():
                totals.setdefault(arm, {}).setdefault(k, 0)
                totals[arm][k] += v
            totals[arm]["n"] = totals[arm].get("n", 0) + n
            words = f"{R.mean([r['asked_words'] for r in part]):.2f}/{R.mean([r['newest_words'] for r in part]):.2f}"
            cells.append(f"{f'{count['absent']}/{n}':>15} {f'{count['asked']}/{n}':>6} {f'{count['newest']}/{n}':>7} "
                         f"{f'{count['other']}/{n}':>6} {words:>19}")
        print(f"  {arm:>{width}} " + " ".join(cells))
    print("\n  all distances together (3, 10 and 30 back)")
    for arm, t in totals.items():
        print(f"  {arm:>{width}}  n {t['n']:>2} · absent {t['absent']:>2} · asked {t['asked']:>2} · newest {t['newest']:>2} · other {t['other']:>2}")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    for directory in argv[1:]:
        report(directory)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
