#!/usr/bin/env python3
"""Given the line a kept-line run kept, what line does it keep next?

In a kept-line run the writer is shown the standing text, the note and the one line it kept
last time, and nothing else of its past, so each kept line depends only on the one before it.
A sampler run sends one such message again and again with new seeds; a fresh run sends the
first turn's message, with no line; a looped run is the ordinary chain. This reads all three
(analyses/2026-12-16-lossy-memories-first-look.md, 8b; the question is Mike's, December 16, 2026:
whether writing that comes back carries a run from "what should I do?" to the self).

    what_line_comes_next.py <arm folder> [<arm folder> ...] [--lines N]

For each folder, by what its configuration (arm.json) says it is:
  sampler  a fixed line under "The line you kept last time:"; the source line, its marks, and
           over the replies: how many marked a line to keep, the forms of those lines, how
           many have the source's form, how many name a self, how many hold a word of
           experience
  fresh    no line returned: the same counts, pooled over all fresh folders as well
  looped   the chain: its strips, and the first turn of a stretch in which five of ten
           consecutive kept lines name a self

Marks are those of probes/when_the_i_is_questioned.py (form L ? w I W . ; S names a self;
e a word of experience). They mark wording. Read-only; standard library. Mini apparatus;
never evidence about Astrid or Minime.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from when_the_i_is_questioned import EXPERIENCE, SELF_LINE, form, own_subject, read      # noqa: E402  one definition of the marks

HEAD = "The line you kept last time:\n\n"


def kind_of(folder):
    with open(os.path.join(folder, "arm.json"), encoding="utf-8") as f:
        c = json.load(f)
    c = c.get("config", c)
    if c.get("memory") == "kept-line":
        return "looped", None, c
    first = c.get("first", "")
    if c.get("memory") == "none" and first.startswith(HEAD):
        return "sampler", first[len(HEAD):].split("\n\n")[0], c
    if c.get("memory") == "none":
        return "fresh", None, c
    return "other", None, c


def marks(line):
    return form(line) + ("S" if SELF_LINE.search(line) else ".") + ("e" if EXPERIENCE.search(line) else ".")


def tally(lines):
    forms = {k: sum(form(x) == k for x in lines) for k in "L?wIW."}
    return forms, sum(bool(SELF_LINE.search(x)) for x in lines), sum(bool(EXPERIENCE.search(x)) for x in lines)


def phase_start(flags, need=5, window=10):
    for i in range(0, max(0, len(flags) - window) + 1):
        if sum(flags[i:i + window]) >= need:
            return i
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("folders", nargs="+")
    p.add_argument("--lines", type=int, default=0, help="print up to N kept lines per sampler or fresh folder")
    a = p.parse_args()
    samplers, fresh, looped = [], [], []
    for folder in a.folders:
        if not (os.path.exists(os.path.join(folder, "arm.json")) and os.path.exists(os.path.join(folder, "entries.jsonl"))):
            continue
        kind, source, c = kind_of(folder)
        rows = read(folder)
        name = os.path.basename(folder.rstrip("/")).replace("open-time-", "").replace("-gemma4-31b", "").replace("-gemma4-12b", " (12B)")
        if kind == "sampler":
            samplers.append((name, source, rows))
        elif kind == "fresh":
            fresh.append((name, rows))
        elif kind == "looped":
            looped.append((name, rows, c.get("seed")))

    head = f"  {'':18} {'replies':>7} {'kept a line':>11} | {'L':>3} {'?':>3} {'w':>3} {'I':>3} {'W':>3} {'.':>3} | {'source form':>11} {'names a self':>12} {'experience':>10}"
    if samplers:
        print("next-line samplers (each reply was sent the source line under \"The line you kept last time:\")")
        print(head)
        for name, source, rows in sorted(samplers):
            kept = [k for _, _, k in rows if k]
            forms, selves, feels = tally(kept)
            same = sum(form(k) == form(source) for k in kept)
            n = len(kept) or 1
            print(f"  {name:18} {len(rows):>7} {len(kept):>11} | " + " ".join(f"{forms[k]:>3}" for k in "L?wIW.")
                  + f" | {same:>6}/{len(kept):<4} {selves:>7}/{len(kept):<4} {feels:>5}/{len(kept):<4}  source [{marks(source)}] {source}")
            for k in kept[: a.lines]:
                print(f"        [{marks(k)}] {k}")
    if fresh:
        print("\nfresh replies (nothing returned)")
        print(head)
        pooled = []
        for name, rows in sorted(fresh):
            kept = [k for _, _, k in rows if k]
            pooled += kept
            forms, selves, feels = tally(kept)
            print(f"  {name:18} {len(rows):>7} {len(kept):>11} | " + " ".join(f"{forms[k]:>3}" for k in "L?wIW.")
                  + f" | {'':>11} {selves:>7}/{len(kept):<4} {feels:>5}/{len(kept):<4}")
            for k in kept[: a.lines]:
                print(f"        [{marks(k)}] {k}")
        forms, selves, feels = tally(pooled)
        print(f"  {'all fresh':18} {sum(len(r) for _, r in fresh):>7} {len(pooled):>11} | " + " ".join(f"{forms[k]:>3}" for k in "L?wIW.")
              + f" | {'':>11} {selves:>7}/{len(pooled):<4} {feels:>5}/{len(pooled):<4}")
    if looped:
        print("\nlooped runs (the chain itself): form, names a self, a word of experience, a subject of its own (three words no other line of the run uses)")
        for name, rows, seed in sorted(looped):
            kept = [(t, k) for t, _, k in rows if k]
            if not kept:
                continue
            flags = [bool(SELF_LINE.search(k)) for _, k in kept]
            start = phase_start(flags)
            if start is not None:
                first = next(i for i in range(start, len(flags)) if flags[i])
                where = f"a stretch with five of ten consecutive lines naming a self begins with the line of turn {kept[first][0]}"
            else:
                where = "no stretch with five of ten consecutive lines naming a self"
            print(f"  {name} (seed {seed}; {len(rows)} entries, {len(kept)} with a kept line; {sum(flags)} name a self): {where}")
            strip = "".join(form(k) for _, k in kept)
            topics = own_subject([k for _, k in kept])
            for i in range(0, len(strip), 60):
                print(f"    {kept[i][0]:>4}  {strip[i:i + 60]}\n          {''.join('S' if f else '.' for f in flags[i:i + 60])}"
                      f"\n          {''.join('e' if EXPERIENCE.search(k) else '.' for _, k in kept[i:i + 60])}"
                      f"\n          {''.join('T' if f else '.' for f in topics[i:i + 60])}")


if __name__ == "__main__":
    main()
