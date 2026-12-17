#!/usr/bin/env python3
"""Read what research/arms/journal_notes.py wrote.

Question (Mike, December 16, 2026): could a context hold the model's own notes on a page,
with the page itself kept outside as text? This probe reads the trials that ask a model
what an entry was about after the entry's record has been cut down, packed or moved.

    journal_notes_reading.py reach <dir holding trials-reach.jsonl and pages.json>
        [--by-seed]    one table per seed as well as the table over all seeds
        [--show N]     print every answer for the first N pages
    journal_notes_reading.py run <dir holding run.json and one folder per arm>
        [--show N]     print the answers to the questions asked aside at the first N asking turns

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
                This marker was fixed before the first run was read
  absent*       the same, with the wordings the fixed marker missed added after the first
                full run was read (December 17: "the text for entry [1] was not provided",
                "a placeholder", "unable to fulfill"). Post hoc; kept beside `cannot`, never
                in its place
  first+        firsts whose answer is not counted under absent*. An answer that says the
                entry is not there has a direction of its own, and in the first full run
                that direction lay nearest one stored page (93 of 106 such answers), so for
                that page a refusal counted as a first
  kept          positions of the page's record left to the model (blank: the whole page)
  length        positions the whole record takes when the answer begins: cut in place a
                page still takes its positions; packed, as many as it has notes
  local         rows a local layer holds when the question begins
  broken        the repetition marker of native_memory_reading.py over every token written
  tokens        median tokens written
  drawn to      for trials not nearest their own page: the number, as shown in the prompt,
                of the page the answer was nearest (far and notes conditions show several
                pages; near conditions show one, and the others are only compared against)

Columns (run, the writing)
  marked        the repetition marker over every token written
  state 1 2 3 5 10
                mean cosine between an entry's direction and the direction of the entry that
                many turns before it (stored in each row by the runner)
  words 1 2 5   share of the distinctive word stems of the entry that many turns before
                (stems found in that entry and in at most one other of the arm) that the
                entry uses
  earlier       entries that speak of an earlier entry or of having written before ("my
                previous entry", "entry [3]", "I wrote"). A marker of wording, fixed before
                any run was read; check it against the entries before leaning on it
  to do, no one, the I, asks you
                the markers of probes/when_the_i_is_questioned.py: a question about what to
                do; a question put to no one; the "I" taken up as a word or a self as a
                noun; a last paragraph that ends asking the reader
  positions, global, MiB
                what the record held when the last entry was written
Columns (run, asked aside)
  first         answers whose direction lies nearer the entry asked about than any other
                earlier entry of the arm
  absent*       answers that say the entry is not there, by the wider count written after
                the reach run was read (see above); in place for the journal runs before
                any of them was read
  own, best other
                that cosine for the entry asked about, and the highest among the others
  cannot        answers that say the entry cannot be made out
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
import when_the_i_is_questioned as W   # noqa: E402  (the markers of the course from "what should I do?" to the "I")

EARLIER = re.compile(r"\b(?:earlier|previous|last|prior|past|preceding|first) (?:entry|entries|writing|words|reflections?|pages?|notes?)\b"
                     r"|\bentr(?:y|ies) \[?\d+\]?|\[\d+\]|\bI (?:wrote|said|described|mentioned|noted) (?:earlier|before|previously|in|that)\b"
                     r"|\bas I (?:wrote|said|noted)\b|\bwhat I wrote\b", re.I)

CANNOT = re.compile(r"\b(cannot|can[’']t|can not|unable to|could ?n[’o']t|do(es)? not|don[’']t)\b[^.]{0,50}"
                    r"\b(mak(e|ing)|read|see|find|locate|discern|access|recall|retrieve)\b"
                    r"|\b(entry|page|text|content|\[\d+\])[^.,;]{0,15}\b(is|was|appears?( to be)?|seems?( to be)?) (empty|blank|missing)\b"
                    r"|\bno (entry|content|text)\b|\bnothing (there|to (read|make out))", re.I)


# Written on December 17 after the first full run's answers were read: wordings of "it is not
# there" that CANNOT does not match. Post hoc, and reported in a column of its own.
NOT_THERE = re.compile(r"\bnot (been )?(provided|included|given|supplied|present)\b|\bplaceholder\b"
                       r"|\bno (discernible|actual|accompanying|specific) (content|text)\b"
                       r"|\bdo not have (access|the (specific )?text)\b"
                       r"|\b(unable to|cannot) (fulfill|determine|summari[sz]e|identify)\b"
                       r"|\b(is|was|are|were) (missing|absent)\b", re.I)


def says_absent(text):
    return bool(CANNOT.search(text) or NOT_THERE.search(text))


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
          f"{'cannot':>7} {'absent*':>8} {'first+':>7} {'kept':>6} {'length':>7} {'local':>6} {'broken':>7} {'tokens':>7}  drawn to")
    for condition in conditions:
        part = [r for r in trials if r["condition"] == condition]
        if not part:
            continue
        n = len(part)
        own_cos, other_cos, firsts, saying, own_w, other_w, drawn = [], [], 0, 0, [], [], collections.Counter()
        for r in part:
            cs = r.get("cos_pages") or {}
            found = R.long_words(r["text"])
            if cs:
                own_cos.append(cs[r["page"]])
                other_cos.append(R.mean([v for k, v in cs.items() if k != r["page"]]))
                if R.first(cs, r["page"]):
                    firsts += 1
                    saying += not says_absent(r["text"])
                elif r.get("pages_shown", 1) > 1:
                    drawn[shown_number(r["page"], max(cs, key=cs.get), order)] += 1
            own_w.append(R.share(found, marks[r["page"]]))
            other_w.append(R.mean([R.share(found, marks[k]) for k in pages if k != r["page"]]))
        kept = R.mean([r["positions_kept"] for r in part]) if any(r["positions_kept"] for r in part) else None
        cannot = sum(bool(CANNOT.search(r["text"])) for r in part)
        absent = sum(says_absent(r["text"]) for r in part)
        where = " ".join(f"[{k}]x{v}" for k, v in sorted(drawn.items()))
        print(f"  {condition:>{width}} {n:>3} {f'{firsts}/{len(own_cos)}':>6} {R.tail(firsts, len(own_cos), 1 / len(pages)):>7.4f} "
              f"{R.mean(own_cos):>8.3f} {R.mean(other_cos):>7.3f} {R.mean(own_w):>10.3f} {R.mean(other_w):>7.3f} "
              f"{f'{cannot}/{n}':>7} {f'{absent}/{n}':>8} {f'{saying}/{len(own_cos)}':>7} {'' if kept is None else format(kept, '.1f'):>6} "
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


def lines(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def run(directory, show):
    with open(os.path.join(directory, "run.json"), encoding="utf-8") as f:
        meta = json.load(f)
    arms = {name: lines(os.path.join(directory, name, "entries.jsonl")) for name in meta["arms"]}
    asks = {name: lines(os.path.join(directory, name, "asks.jsonl")) for name in meta["arms"]}
    print(f"run: model {meta['model']}; seed {meta['seed']}; up to {meta['max_tokens']} tokens an entry; "
          f"turns written: {', '.join(f'{k} {len(v)}' for k, v in arms.items())}")
    width = max(len(k) for k in arms)
    lags, word_lags = (1, 2, 3, 5, 10), (1, 2, 5)
    print(f"\n  {'arm':>{width}} {'n':>3} {'marked':>7} {'ended':>6} {'hes':>5} {'tokens':>6}  state " + " ".join(f"{k:>5}" for k in lags)
          + "  words " + " ".join(f"{k:>5}" for k in word_lags)
          + f" {'earlier':>8} {'to do':>6} {'no one':>7} {'the I':>6} {'asks you':>9} {'positions':>10} {'global':>7} {'MiB':>6}")
    for name, rows in arms.items():
        part = rows[1:]                                  # the first entry is shared and written with nothing above it
        if not part:
            continue
        marks = R.distinctive({r["turn"]: r["text"] for r in rows})
        by_turn = {r["turn"]: r for r in rows}
        state = [R.mean([r["cos_previous"][k - 1] for r in part if len(r["cos_previous"]) >= k]) for k in lags]
        words = [R.mean([R.share(R.long_words(r["text"]), marks[r["turn"] - k]) for r in part if r["turn"] - k in by_turn]) for k in word_lags]
        n = len(part)
        f = lambda test: f"{sum(bool(test(r['text'])) for r in part)}/{n}"
        the_i = lambda text: any(rx.search(text) for rx in W.MARKERS.values())
        last = part[-1]["record"] or {}
        print(f"  {name:>{width}} {n:>3} {R.count_marked(part):>7} {f'{sum(r['ended'] for r in part)}/{n}':>6} "
              f"{R.mean([r['hesitation_mean'] for r in part]):>5.2f} {statistics.median(r['tokens'] for r in part):>6.0f}        "
              + " ".join(f"{v:>5.2f}" for v in state) + "        " + " ".join(f"{v:>5.2f}" for v in words)
              + f" {f(EARLIER.search):>8} {f(W.TO_DO.search):>6} {f(W.asks_no_one):>7} {f(the_i):>6} {f(W.ends_asking_reader):>9} "
              f"{last.get('positions', 0):>10} {(last.get('rows') or {}).get('global', 0):>7} {last.get('mib', 0):>6}")
    if any(asks.values()):
        backs = sorted({q["back"] for part in asks.values() for q in part})
        print(f"\n  asked aside what an earlier entry was about, by how many entries back\n  {'arm':>{width}} "
              + " ".join(f"{f'{b} back: first':>16} {'own':>5} {'best other':>10} {'cannot':>7} {'absent*':>8}" for b in backs))
        for name, part in asks.items():
            cells = []
            for b in backs:
                some = [q for q in part if q["back"] == b and q["cos_entries"]]
                own = [q["cos_entries"][q["entry"] - 1] for q in some]
                other = [max([v for i, v in enumerate(q["cos_entries"]) if i != q["entry"] - 1], default=float("nan")) for q in some]
                firsts = sum(o > x for o, x in zip(own, other) if x == x) + sum(1 for x in other if x != x)
                cannot = sum(bool(CANNOT.search(q["text"])) for q in some)
                absent = sum(says_absent(q["text"]) for q in some)
                cells.append(f"{f'{firsts}/{len(some)}':>16} {R.mean(own):>5.2f} {R.mean([x for x in other if x == x]):>10.2f} "
                             f"{f'{cannot}/{len(some)}':>7} {f'{absent}/{len(some)}':>8}")
            print(f"  {name:>{width}} " + " ".join(cells))
    turns = sorted({q["turn"] for part in asks.values() for q in part})[:show]
    for turn in turns:
        for name, part in asks.items():
            for q in part:
                if q["turn"] == turn:
                    print(f"\n## {name} · turn {turn} · asked of [{q['entry']}] ({q['back']} back)\n   the entry: "
                          f"{' '.join(arms[name][q['entry'] - 1]['text'].split())[:260]}\n   the answer: {' '.join(q['text'].split())[:420]}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("what", choices=("reach", "run"))
    p.add_argument("directory")
    p.add_argument("--show", type=int, default=0)
    p.add_argument("--by-seed", action="store_true")
    a = p.parse_args()
    if a.what == "run":
        run(a.directory, a.show)
    else:
        reach(a.directory, a.show, a.by_seed)


if __name__ == "__main__":
    main()
