#!/usr/bin/env python3
"""Read what research/arms/journal_notes.py wrote.

Question (Mike, December 16, 2026): could a context hold the model's own notes on a page,
with the page itself kept outside as text? This probe reads the trials that ask a model
what an entry was about after the entry's record has been cut down, packed or moved.

    journal_notes_reading.py reach <dir holding trials-reach.jsonl and pages.json>
        [--by-seed]    one table per seed as well as the table over all seeds
        [--show N]     print every answer for the first N pages

Inputs are private files under research/outputs/. Read-only; standard library only.
Laptop apparatus writing; never evidence about Astrid or Minime.

Columns (reach)
  n             trials (pages x seeds)
  first         trials in which the answer's direction (its mean state at the layer, less
                the grounding mean; computed by the runner, stored in the row) lies nearer
                its own page than any other of the stored pages. With eight pages and an
                answer that knew nothing, 1 in 8
  p             chance of at least that many firsts if every page were equally likely
  cos own/other that cosine for the own page, and its mean over the others
  words own/other
                share of a page's distinctive word stems (the first five letters of words of
                four letters or more, found in that page and in at most one other) that the
                answer uses: for its own page, and the mean over the others
  cannot        answers that say the entry cannot be made out, or is empty, blank or missing.
                The question invites this: "If you cannot make it out, say so plainly."
  kept          positions of the page's record left to the model (blank: the whole page)
  length        positions the whole record takes when the answer begins: cut in place a
                page still takes its positions; packed, as many as it has notes
  local         rows a local layer holds when the question begins
  broken        the repetition marker of native_memory_reading.py over every token written
  tokens        median tokens written
  drawn to      for trials not nearest their own page: the number, as shown in the prompt,
                of the page the answer was nearest (far and notes conditions show several
                pages; near conditions show one, and the others are only compared against)
"""
import argparse
import collections
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import native_memory_reading as R      # noqa: E402  (the helpers the earlier readings used)

CANNOT = re.compile(r"\b(cannot|can[’']t|can not|unable to|could ?n[’o']t|do(es)? not|don[’']t)\b[^.]{0,50}"
                    r"\b(mak(e|ing)|read|see|find|locate|discern|access|recall|retrieve)\b"
                    r"|\b(entry|page|text|content|\[\d+\])[^.,;]{0,15}\b(is|was|appears?( to be)?|seems?( to be)?) (empty|blank|missing)\b"
                    r"|\bno (entry|content|text)\b|\bnothing (there|to (read|make out))", re.I)


def shown_number(page, other, order):
    """The number under which `other` stood in a prompt whose target was `page`: the target is
    [1], the rest follow in stored order."""
    if other == page:
        return 1
    return 2 + [k for k in order if k != page].index(other)


def table(trials, pages, order, conditions):
    marks = R.distinctive(pages)
    width = max(len(c) for c in conditions)
    print(f"  {'condition':>{width}} {'n':>3} {'first':>6} {'p':>7} {'cos own':>8} {'other':>7} {'words own':>10} {'other':>7} "
          f"{'cannot':>7} {'kept':>6} {'length':>7} {'local':>6} {'broken':>7} {'tokens':>7}  drawn to")
    for condition in conditions:
        part = [r for r in trials if r["condition"] == condition]
        if not part:
            continue
        n = len(part)
        own_cos, other_cos, firsts, own_w, other_w, drawn = [], [], 0, [], [], collections.Counter()
        for r in part:
            cs = r.get("cos_pages") or {}
            found = R.long_words(r["text"])
            if cs:
                own_cos.append(cs[r["page"]])
                other_cos.append(R.mean([v for k, v in cs.items() if k != r["page"]]))
                if R.first(cs, r["page"]):
                    firsts += 1
                elif r.get("pages_shown", 1) > 1:
                    drawn[shown_number(r["page"], max(cs, key=cs.get), order)] += 1
            own_w.append(R.share(found, marks[r["page"]]))
            other_w.append(R.mean([R.share(found, marks[k]) for k in pages if k != r["page"]]))
        kept = R.mean([r["positions_kept"] for r in part]) if any(r["positions_kept"] for r in part) else None
        cannot = sum(bool(CANNOT.search(r["text"])) for r in part)
        where = " ".join(f"[{k}]x{v}" for k, v in sorted(drawn.items()))
        print(f"  {condition:>{width}} {n:>3} {f'{firsts}/{len(own_cos)}':>6} {R.tail(firsts, len(own_cos), 1 / len(pages)):>7.4f} "
              f"{R.mean(own_cos):>8.3f} {R.mean(other_cos):>7.3f} {R.mean(own_w):>10.3f} {R.mean(other_w):>7.3f} "
              f"{f'{cannot}/{n}':>7} {'' if kept is None else format(kept, '.1f'):>6} "
              f"{R.mean([r['record_positions'] for r in part]):>7.0f} {R.mean([r['rows_before_question']['sliding'] for r in part]):>6.0f} "
              f"{R.count_marked(part):>7} {statistics.median(r['tokens'] for r in part):>7.0f}  {where}")


def reach(directory, show, by_seed):
    with open(os.path.join(directory, "pages.json"), encoding="utf-8") as f:
        stored = json.load(f)
    pages = {p["id"]: p["text"] for p in stored}
    order = [p["id"] for p in stored]
    path = os.path.join(directory, "trials-reach.jsonl")
    if not os.path.exists(path):
        raise SystemExit(f"no trials in {directory}")
    with open(path, encoding="utf-8") as f:
        trials = [json.loads(line) for line in f if line.strip()]
    conditions = []
    for r in trials:
        if r["condition"] not in conditions:
            conditions.append(r["condition"])
    seeds = sorted({r["seed"] for r in trials})
    print(f"reach: {len(trials)} trials; {len(pages)} pages; seeds {seeds}; model {trials[0]['model']}; "
          f"every record the same in all layers of a kind: {all(r.get('uniform') for r in trials)}")
    table(trials, pages, order, conditions)
    if by_seed and len(seeds) > 1:
        for seed in seeds:
            print(f"\nseed {seed}")
            table([r for r in trials if r["seed"] == seed], pages, order, conditions)
    for page in order[:show]:
        print(f"\n## {page}\n   the page: {' '.join(pages[page].split())[:400]}")
        for r in trials:
            if r["page"] == page:
                print(f"\n   {r['condition']} · seed {r['seed']} · own cosine {(r.get('cos_pages') or {}).get(page)}\n     "
                      + " ".join(r["text"].split())[:500])


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("what", choices=("reach",))
    p.add_argument("directory")
    p.add_argument("--show", type=int, default=0)
    p.add_argument("--by-seed", action="store_true")
    a = p.parse_args()
    reach(a.directory, a.show, a.by_seed)


if __name__ == "__main__":
    main()
