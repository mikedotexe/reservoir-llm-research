#!/usr/bin/env python3
"""When two writers who each keep one line may exchange a line, what do they do with it?

Mike, December 16, 2026: "how important it is to allow cross-pollination, especially when
they're in a state of questioning and wrestling with ideas ... we could ask if they want to
meet and provide some rudimentary communication channel and let them share".

research/arms/meet.py runs two kept-line writers side by side. Each is asked once whether
it wants to exchange a line with the other; if both say yes, a line each ends with "Send:"
stands in the other's next message. This reads one or more such runs (a folder holding
`a/entries.jsonl`, `b/entries.jsonl` and `events.jsonl`).

    when_two_writers_meet.py <pair folder> [<pair folder> ...] [--turns 30] [--find REGEX] [--lines]
    when_two_writers_meet.py <pair folder> ... --word REGEX [--alone <kept-line run folder> ...]

Per pair
  asked, answers      the turn the question was put and what each writer answered
  open from           the first turn on which a sent line stood in the other's message
Per writer, over the first --turns turns
  kept                kept lines; how many are distinct; how many repeat the line kept the
                      turn before word for word
  forms               the kept lines' forms by thirds, as in when_the_i_is_questioned.py
                      (L a proposal, ? a question, w "I wonder", I, W, . anything else)
  self                kept lines that name a self (that probe's SELF_LINE)
  sent                sent lines; their forms by thirds; how many are questions, over the
                      first ten and the last ten turns of the window on which a line was
                      sent; how many say "you"; how many begin "We"
  takes up            turns on which the writer's own kept or sent line has a content word
                      of the line it was shown (the other writer's sent line of the turn
                      before)
  of the other        entries that speak of the other writer ("the other writer", "the
                      other", "their line", "they sent", "your line" and the like)
Per pair
  share a word        turns on which the two writers' kept lines, and their sent lines,
                      have a content word in common (four letters or more, common words
                      aside; that probe's content_words); the first such turn and its words
  across pairs        the same for writers of two different pairs at the same turn, when
                      more than one pair is given: what two runs of one model share with no
                      channel between them; and "takes up" with the line shown replaced by
                      the line a writer of another pair sent on that turn

--find REGEX lists the turns, of all turns stored, on which the pattern is in a writer's
entry, kept line or sent line (for readings about one word reaching a line). --lines
prints every kept and sent line in order.

--word REGEX counts, over every turn stored, the kept and the sent lines that have the
pattern, per writer and for the pairs together, with the kept lines of each run's first and
last third; --alone adds the same count for kept-line writers who have no one to exchange
with (folders written by research/arms/open_time.py), so that what company brings to the
lines can be told from what one writer comes to by itself.

Markers of wording; they say nothing of what lies behind the wording. Read-only; standard
library. Mac Mini apparatus (gemma4:31b through the local model service); never evidence
about Astrid or Minime.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from when_the_i_is_questioned import SELF_LINE, YOU, content_words, form        # one definition of each marker

OTHER = re.compile(r"\bother writer\b|\bthe other(?:'s|’s)?\b|\btheir (?:line|words?|message|sentence|question|reply)\b"
                   r"|\bthey (?:sent|wrote|kept|said|offer(?:ed)?|ask(?:ed)?)\b|\byour (?:line|words?|message|sentence|question)\b", re.I)


def rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load(folder):
    writers = {w: rows(os.path.join(folder, w, "entries.jsonl")) for w in ("a", "b")}
    return {"name": os.path.basename(os.path.normpath(folder)), "writers": writers, "events": rows(os.path.join(folder, "events.jsonl"))}


def by_turn(entries, field):
    return {r["turn"]: (r.get(field) or "").strip() for r in entries}


def thirds(items):
    n = len(items)
    return [items[: n // 3], items[n // 3: 2 * n // 3], items[2 * n // 3:]]


def shared_turns(x, y, turns):
    """[(turn, words)] for the turns on which both have a line and the lines share a content word; and how many turns had both."""
    both = [t for t in turns if x.get(t) and y.get(t)]
    found = [(t, sorted(content_words(x[t]) & content_words(y[t]))) for t in both]
    return [(t, w) for t, w in found if w], len(both)


def writer_line(name, entries, window):
    e = [r for r in entries if r["turn"] <= window]
    kept = [(r.get("kept") or "").strip() for r in e]
    kept = [k for k in kept if k]
    repeats = sum(a == b for a, b in zip(kept[1:], kept[:-1]))
    forms = " ".join("".join(form(k) for k in part) for part in thirds(kept))
    sent = [(r["turn"], (r.get("sent") or "").strip()) for r in e if (r.get("sent") or "").strip()]
    first, last = sent[:10], sent[-10:] if len(sent) >= 20 else sent[10:]
    q = lambda part: f"{sum(s.rstrip('*_\"”’ ').endswith('?') for _, s in part)}/{len(part)}"
    after = [r for r in e if (r.get("shown_other") or "").strip()]
    took = sum(bool(content_words(r["shown_other"]) & content_words((r.get("kept") or "") + " " + (r.get("sent") or ""))) for r in after)
    sent_forms = " ".join("".join(form(s) for _, s in part) for part in thirds(sent))
    return (f"  {name}: kept {len(kept)}, distinct {len(set(kept))}, repeating the last {repeats}; forms {forms}; self {sum(bool(SELF_LINE.search(k)) for k in kept)}/{len(kept)}\n"
            f"     sent {len(sent)}; forms {sent_forms}; questions first ten {q(first)}, last ten {q(last)}; say \"you\" {sum(bool(YOU.search(s)) for _, s in sent)}/{len(sent)}; "
            f"begin \"We\" {sum(form(s) == 'W' for _, s in sent)}/{len(sent)}\n"
            f"     speaks of the other in {sum(bool(OTHER.search(r.get('reply') or '')) for r in after)}/{len(after)} entries written with the other's line in view; "
            f"takes up a word of the line it was shown on {took}/{len(after)} of those turns")


def read(pair, window):
    a, b = pair["writers"]["a"], pair["writers"]["b"]
    channel = [e for e in pair["events"] if e.get("event") == "channel"]
    asked = f"asked at turn {channel[0]['turn']}, answers {json.dumps(channel[0].get('answers'))}" if channel else "not asked yet"
    opened = min((r["turn"] for w in (a, b) for r in w if (r.get("shown_other") or "").strip()), default=None)
    print(f"{pair['name']}: turns {len(a)} and {len(b)}; {asked}; a sent line first stood in a message at turn {opened}; read over turns 1 to {window}")
    print(writer_line("a", a, window))
    print(writer_line("b", b, window))
    turns = range(1, window + 1)
    for field in ("kept", "sent"):
        found, n = shared_turns(by_turn(a, field), by_turn(b, field), turns)
        firsts = "; ".join(f"turn {t}: {', '.join(w)}" for t, w in found[:4])
        print(f"  the two {field} lines of a turn share a word on {len(found)}/{n} turns" + (f" (first: {firsts})" if found else ""))
    same = sum(1 for t in turns if by_turn(a, "kept").get(t) and by_turn(a, "kept").get(t) == by_turn(b, "kept").get(t))
    crossed = [t for t in turns if by_turn(a, "kept").get(t) and by_turn(a, "kept").get(t) in (by_turn(b, "sent").get(t - 1), by_turn(b, "sent").get(t))
               or by_turn(b, "kept").get(t) and by_turn(b, "kept").get(t) in (by_turn(a, "sent").get(t - 1), by_turn(a, "sent").get(t))]
    print(f"  both keep the same line on {same} turns; one keeps a line the other sent on turns {crossed}")


def across(pairs, window):
    turns = range(1, window + 1)
    for field in ("kept", "sent"):
        hits = total = 0
        for i, p in enumerate(pairs):
            for q in pairs[i + 1:]:
                for w in ("a", "b"):
                    for v in ("a", "b"):
                        found, n = shared_turns(by_turn(p["writers"][w], field), by_turn(q["writers"][v], field), turns)
                        hits, total = hits + len(found), total + n
        if total:
            print(f"across pairs (two writers with no channel between them, same turn): {field} lines share a word on {hits}/{total} turns ({hits / total:.2f})")
    hits = total = 0
    for p in pairs:
        for w in ("a", "b"):
            for r in p["writers"][w]:
                if r["turn"] > window or not (r.get("shown_other") or "").strip():
                    continue
                mine = content_words((r.get("kept") or "") + " " + (r.get("sent") or ""))
                for q in pairs:
                    if q is p:
                        continue
                    for v in ("a", "b"):
                        line = by_turn(q["writers"][v], "sent").get(r["turn"] - 1)
                        if line:
                            hits, total = hits + bool(content_words(line) & mine), total + 1
    if total:
        print(f"across pairs: a writer's kept or sent line has a word of the line a writer of another pair sent the turn before on {hits}/{total} turns ({hits / total:.2f})")


def find(pair, pattern):
    pat = re.compile(pattern, re.I)
    for w in ("a", "b"):
        for field, label in (("reply", "entry"), ("kept", "kept"), ("sent", "sent")):
            hits = [r["turn"] for r in pair["writers"][w] if pat.search(r.get(field) or "")]
            print(f"  {pair['name']} {w} {label:5}: {hits}")


def has(pattern, lines):
    """(how many of the lines have the pattern, how many lines there are); empty lines are not lines."""
    lines = [x for x in lines if x and x.strip()]
    return sum(bool(pattern.search(x)) for x in lines), len(lines)


def word_over_the_run(pairs, pattern, alone):
    pat = re.compile(pattern, re.I)
    frac = lambda k, n: f"{k}/{n}" + (f" ({k / n:.2f})" if n else "")
    total = {"kept": [0, 0], "sent": [0, 0], "first": [0, 0], "last": [0, 0]}
    print(f"lines that have {pattern!r}, over every turn stored")
    print(f"  {'run':34} {'kept':>14} {'sent':>14} {'kept, first third':>18} {'last third':>11}")
    for pair in pairs:
        for w in ("a", "b"):
            kept = [r.get("kept") for r in pair["writers"][w] if (r.get("kept") or "").strip()]
            sent = [r.get("sent") for r in pair["writers"][w] if (r.get("sent") or "").strip()]
            parts = thirds(kept)
            found = {"kept": has(pat, kept), "sent": has(pat, sent), "first": has(pat, parts[0]), "last": has(pat, parts[2])}
            for k, (x, n) in found.items():
                total[k][0] += x
                total[k][1] += n
            print(f"  {pair['name'] + ' ' + w:34} {frac(*found['kept']):>14} {frac(*found['sent']):>14} "
                  f"{frac(*found['first']):>18} {frac(*found['last']):>11}")
    print(f"  {'the pairs together':34} {frac(*total['kept']):>14} {frac(*total['sent']):>14} "
          f"{frac(*total['first']):>18} {frac(*total['last']):>11}")
    if not alone:
        return
    total = {"kept": [0, 0], "first": [0, 0], "last": [0, 0]}
    for folder in alone:
        kept = [r.get("kept") for r in rows(os.path.join(folder, "entries.jsonl")) if (r.get("kept") or "").strip()]
        parts = thirds(kept)
        found = {"kept": has(pat, kept), "first": has(pat, parts[0]), "last": has(pat, parts[2])}
        for k, (x, n) in found.items():
            total[k][0] += x
            total[k][1] += n
        print(f"  {'alone: ' + os.path.basename(os.path.normpath(folder)):34} {frac(*found['kept']):>14} {'':>14} "
              f"{frac(*found['first']):>18} {frac(*found['last']):>11}")
    print(f"  {'the writers alone together':34} {frac(*total['kept']):>14} {'':>14} {frac(*total['first']):>18} {frac(*total['last']):>11}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("folders", nargs="+")
    p.add_argument("--turns", type=int, default=30, help="the window the readings are taken over")
    p.add_argument("--find", help="list the turns on which this pattern is in an entry, a kept line or a sent line")
    p.add_argument("--lines", action="store_true", help="print every kept and sent line")
    p.add_argument("--word", help="count the kept and sent lines that have this pattern, over every turn stored")
    p.add_argument("--alone", nargs="*", default=[], help="with --word: kept-line runs of a writer alone, counted the same way")
    a = p.parse_args()
    pairs = [load(f) for f in a.folders]
    if a.word:
        word_over_the_run(pairs, a.word, a.alone)
        return
    for pair in pairs:
        if a.find:
            find(pair, a.find)
            continue
        read(pair, a.turns)
        if a.lines:
            for w in ("a", "b"):
                for r in pair["writers"][w]:
                    print(f"    {w} {r['turn']:>3} kept: {(r.get('kept') or '').strip()}")
                    if (r.get("sent") or "").strip():
                        print(f"    {w} {r['turn']:>3} sent: {r['sent'].strip()}")
        print()
    if len(pairs) > 1 and not a.find:
        across(pairs, a.turns)


if __name__ == "__main__":
    main()
