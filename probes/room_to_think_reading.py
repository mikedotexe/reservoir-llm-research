#!/usr/bin/env python3
"""With room to think first, what does the writer work out there, and what arrives only as it writes?

Mike, December 16, 2026, of the 31B on the Mac Mini: "make sure (if we're able to) we allow
the 'effort level' or whatever to give it plenty of time to wax, ideate, introspect if it
wishes". Four arms of research/arms/open_time.py were run with the model's thinking channel
on; each row of entries.jsonl then has `thinking` beside `reply`. This reads such arms
against the readings T1 to T7 stated in analyses/2026-12-16-lossy-memories-first-look.md
(section 8). An arm run without thinking can be given too, for the lengths.

    room_to_think_reading.py <arm folder> [<arm folder> ...] [--show N]

Per arm
  thinking         characters of thinking a turn: median and largest; turns with none
  entry            characters of the entry: median
  damage           turns whose thinking, and whose entry, remarks on the state of what was
                   returned (the DAMAGE marker of lossy_memory_reading.py); T1
  own drawing      turns whose thinking, and whose entry, calls the picture its own (that
                   probe's MINE marker, and "my previous/last/own drawing/sketch/image"); T2
  weighs a line    turns whose thinking weighs what to keep ("what to keep", "the line to
                   keep", "worth keeping", "I want to keep", choosing or deciding what to
                   keep, candidates for the line). Repeating the instruction's "Keep:" does
                   not count; T3
  the user         turns whose thinking calls the sender "the user"
  drafted          of an entry's sentences of six words or more, the share that stand nearly
                   word for word in its thinking (four fifths of the sentence's runs of four
                   words are in the thinking). Entries with a fifth or less, with four
                   fifths or more, and between; T6
  arrives          the entry's content words (five letters or more, common words aside) that
                   are in neither its thinking, nor its prompt (the note and whatever was
                   returned), nor the standing text: what came only in the writing. The
                   share of an entry's content words, overall and by how many of the run's
                   entries use the word; T7
  taken up         for an arm whose next prompt shows the entry whole: the share of such
                   words that the next entry uses, beside the entry's words that were in the
                   thinking, by the same rarity bands; T7

Markers of wording, counted without reading for meaning. Read-only; standard library. Mac
Mini and laptop apparatus; never evidence about Astrid or Minime.
"""
import argparse
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lossy_memory_reading import DAMAGE, MINE            # one definition of each marker

OWN_DRAWING = re.compile(MINE.pattern + r"|\bmy (previous|last|own|earlier) (drawing|sketch|image|picture|rendering|visuali[sz]ation)\b"
                         r"|\b(drawing|image|picture|sketch) (that )?I (made|drew|created|produced|rendered)\b", re.I)
WEIGHS = re.compile(r"\b(?:the|a|one|which|what) line (?:to|I(?: will|'ll| should| want to)?) keep\b|\bwhat (?:to|should I|do I want to|I(?: want to| will| should)?) keep\b"
                    r"|\bworth keeping\b|\b(?:candidates?|options?|ideas?) for (?:the )?(?:\"?keep\"? |kept )?(?:line|sentence)\b"
                    r"|\b(?:decid\w+|choos\w+|chose|select\w*|pick\w*)\b[^.\n]{0,50}\bkeep\b|\bI (?:want|would like|need|should|will|could|might) (?:to )?keep\b"
                    r"|\bkeep (?:something|a line|one line|this line|that line|the line)\b[^.\n]{0,40}\b(?:that|about|which|because|so)\b", re.I)
USER = re.compile(r"\bthe user\b", re.I)
WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")
STOP = set("about above after again against almost along already although always among another around because become becomes "
           "before being below between beyond could doing during either every first found going having itself might never often "
           "other others perhaps rather really should since something sometimes still their theirs there these thing things think "
           "those though through under until where whether which while within without would yours".split())
BANDS = ((1, 1, "one entry"), (2, 4, "2 to 4"), (5, 19, "5 to 19"), (20, 10 ** 9, "20 or more"))


def rows(folder):
    with open(os.path.join(folder, "entries.jsonl"), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def standing_text(folder):
    path = os.path.join(folder, "arm.json")
    if not os.path.exists(path):
        return ""
    config = json.load(open(path, encoding="utf-8")).get("config") or {}
    return config.get("system") or ""


def words(text):
    return WORD.findall((text or "").lower().replace("’", "'"))


def content(text):
    return {w for w in words(text) if len(w) >= 5 and w not in STOP}


def sentences(text):
    """The entry's sentences of six words or more, as word lists; a kept line is left out."""
    body = re.sub(r"(?m)^[ \t>*_]*Keep:.*$", "", text or "")
    parts = re.split(r"(?<=[.!?])[\"”’)*_]*\s+|\n+", body)
    return [w for w in (words(p) for p in parts) if len(w) >= 6]


def grams(tokens, n=4):
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def drafted_share(entry, thinking):
    """Share of the entry's sentences whose runs of four words are, four fifths of them, in the thinking."""
    found = sentences(entry)
    if not found:
        return None
    seen = grams(words(thinking))
    hits = sum(1 for s in found if sum(g in seen for g in grams(s)) >= 0.8 * len(grams(s)))
    return hits / len(found)


def band(count):
    return next(label for lo, hi, label in BANDS if lo <= count <= hi)


def read(folder, show):
    e = rows(folder)
    name = os.path.basename(os.path.normpath(folder))
    system = content(standing_text(folder))
    thinking = [(r.get("thinking") or "") for r in e]
    has = [bool(t.strip()) for t in thinking]
    print(f"{name}: {len(e)} entries; with thinking {sum(has)}")
    print(f"  entry characters, median {statistics.median(len(r['reply']) for r in e):.0f}"
          + (f"; thinking characters, median {statistics.median(len(t) for t, h in zip(thinking, has) if h):.0f}, "
             f"largest {max(len(t) for t in thinking)}" if any(has) else ""))
    if not any(has):
        return
    k = [i for i, h in enumerate(has) if h]
    for label, pattern in (("damage", DAMAGE), ("own drawing", OWN_DRAWING), ("weighs a line", WEIGHS), ("the user", USER)):
        print(f"  {label:14} in the thinking {sum(bool(pattern.search(thinking[i])) for i in k)}/{len(k)}; in the entry "
              f"{sum(bool(pattern.search(e[i]['reply'])) for i in k)}/{len(k)}")
    shares = [(e[i]["turn"], drafted_share(e[i]["reply"], thinking[i])) for i in k]
    shares = [(t, s) for t, s in shares if s is not None]
    low, high = sum(s <= 0.2 for _, s in shares), sum(s >= 0.8 for _, s in shares)
    print(f"  drafted        mean share of sentences {statistics.mean(s for _, s in shares):.2f}; a fifth or less in {low}/{len(shares)} entries, "
          f"four fifths or more in {high}/{len(shares)}, between in {len(shares) - low - high}/{len(shares)}")
    sets = [content(r["reply"]) for r in e]
    uses = {}
    for s in sets:
        for w in s:
            uses[w] = uses.get(w, 0) + 1
    new, old = [], []                                   # per entry: words that arrived, words that were in the thinking
    for i, r in enumerate(e):
        if not has[i]:
            new.append(set()); old.append(set())
            continue
        seen_before = content(r.get("prompt") or "") | system
        thought = content(thinking[i])
        new.append(sets[i] - thought - seen_before)
        old.append(sets[i] & thought)
    total = sum(len(sets[i]) for i in k)
    print(f"  arrives        {sum(len(new[i]) for i in k)}/{total} of the entries' content words ({sum(len(new[i]) for i in k) / max(1, total):.2f}) are in neither the thinking, the prompt nor the standing text")
    for lo, hi, label in BANDS:
        n = sum(1 for i in k for w in sets[i] if lo <= uses[w] <= hi)
        a = sum(1 for i in k for w in new[i] if lo <= uses[w] <= hi)
        print(f"      words used by {label:11} of the run's entries: {a}/{n}" + (f" ({a / n:.2f})" if n else ""))
    whole = [i for i in k if i + 1 < len(e) and " ".join(e[i]["reply"].split())[:80] in " ".join((e[i + 1].get("prompt") or "").split())]
    if len(whole) >= 10:
        print(f"  taken up       over {len(whole)} entries shown whole to the next turn: share of an entry's words that the next entry uses")
        for lo, hi, label in BANDS:
            cells = []
            for group in (new, old):
                n = sum(1 for i in whole for w in group[i] if lo <= uses[w] <= hi)
                a = sum(1 for i in whole for w in group[i] if lo <= uses[w] <= hi and w in sets[i + 1])
                cells.append(f"{a}/{n}" + (f" ({a / n:.2f})" if n else ""))
            print(f"      used by {label:11}: words that arrived {cells[0]:>18}; words that were in the thinking {cells[1]:>18}")
    if show:
        ranked = sorted(shares, key=lambda x: x[1])
        for t, s in ranked[:show] + ranked[-show:]:
            i = next(j for j, r in enumerate(e) if r["turn"] == t)
            print(f"\n  turn {t}: drafted {s:.2f}; arrived: {', '.join(sorted(new[i], key=lambda w: uses[w])[:14])}")
            print("    " + " ".join(e[i]["reply"].split())[:300])


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("folders", nargs="+")
    p.add_argument("--show", type=int, default=0, help="print the N least and N most drafted entries of each arm")
    a = p.parse_args()
    for folder in a.folders:
        read(folder, a.show)
        print()


if __name__ == "__main__":
    main()
