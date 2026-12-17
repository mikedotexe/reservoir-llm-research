#!/usr/bin/env python3
"""What voice does each arm of a chain write in, and do two arms share phrases turn for turn?

Question: the chain arms of research/arms/native_memory.py are sent the same prompt at every
turn and differ only in what returns (nothing, a page of text, a direction under the words).
native_memory_reading.py reads them by state. This reads their words: where the text slips,
how an entry ends, section 8a's markers for turning on the word "I", a few word families, and
the five-word runs two arms share at the same turn.

    chain_voice_reading.py <chains folder> [--pair echo echo-yoked] [--turns]

Inputs are private files under research/outputs/: one folder per arm holding entries.jsonl,
and for the pair's direction table leans.npy and dirs.npy. Read-only. Standard library; NumPy
only for that table, which is skipped without it. Laptop apparatus writing; never evidence
about Astrid or Minime.

Columns (entries of turn 2 on; the first entry is shared by every arm)
  marked        the reading probe's repetition marker over every token written
  slips         entries with a contraction left without its ending ("I don' the sleep",
                "isn' a it?", "I' a bit"), and how many such there are in all
  ended         entries the model ended itself; the rest were stopped by the token limit and
                cannot be said to end on anything
  asks          of the ended entries, those whose last sentence is a question
  pronoun       entries with any of section 8a's four markers of turning on the word "I"
                (when_the_i_is_questioned.MARKERS)
  no one        entries with a question of four words or more addressed to no one (the same
                probe's asks_no_one)
  place         entries with two or more of skin, hands, floor, porch, kitchen, bread, dust,
                chair, window. Fixed on the 12B's chains before the 31B's ran (account 9m, N11)
  contr         contractions per 100 words

Word families (entries with at least one). They were chosen on December 17 after the 31B's
chains had been read, so they describe those chains and test nothing on them; on any other
chain they are a first look.
  standing      the standing text's own terms: runtime, language agent, "I observe",
                "I interpret", "I imagine", "Observations:", "Interpretations:"
  talk          vibe, hang out, I'm down, chill
  rabbit        rabbit hole
  lyric         scream, salt, taste, gold, ache, velvet, bruise, held breath
  no body       says it has no body, skin, lung, throat, heart, mouth, hands or shoulder

The pair. Five-word runs are over lower-case words; runs found in the shared first entry are
left out. "Same turn" pairs arm A's entry with arm B's at that turn; "apart" pairs entries
five or more turns apart, which is what two entries in the arms' common voice share anyway.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import when_the_i_is_questioned as W
from native_memory_reading import marked, written

try:
    import numpy as np
except ImportError:                                  # the direction table is skipped and said to be
    np = None

STEMS = ("don|isn|aren|doesn|can|won|didn|wasn|weren|couldn|wouldn|shouldn|haven|hasn|hadn|"
         "I|you|we|they|it|that|there|what|let|who|he|she")
SLIP = re.compile(r"(?<![\"“‘'’A-Za-z])(?:" + STEMS + r")['’](?!(?:t|s|m|re|ve|ll|d)\b)(?=\s)", re.I)
CONTRACTION = re.compile(r"[A-Za-z]['’](?:s|t|m|re|ve|ll|d)\b")
PLACE = ("skin", "hands", "floor", "porch", "kitchen", "bread", "dust", "chair", "window")
FAMILIES = {
    "standing": re.compile(r"\bruntime\b|\blanguage agent\b|\bI observe\b|\bI interpret\b|\bI imagine\b|\bObservations?:|\bInterpretations?:", re.I),
    "talk": re.compile(r"\bvibes?\b|\bhang(?:ing)? out\b|\bI['’]m down\b|\bchill\b", re.I),
    "rabbit": re.compile(r"\brabbit[- ]holes?\b", re.I),
    "lyric": re.compile(r"\bscream\w*|\bsalt\b|\btastes?\b|\bgold\b|\bache\w*|\bvelvet\b|\bbruise\w*|\bheld breath\b", re.I),
    "no body": re.compile(r"\b(?:do not|don['’]t|have no|no)\s+(?:have\s+)?(?:a |an |the )?(?:physical )?"
                          r"(?:body|skin|lungs?|throat|heart(?:beat)?|mouth|hands?|shoulder)\b", re.I),
}


def rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def slips(text):
    """Contractions left without their ending. A pronoun set off in quotes ('I') is not one."""
    return len(SLIP.findall(text))


def ends_on_a_question(text):
    return text.rstrip().rstrip("\"”’'*_) ").endswith("?")


def in_a_place(text):
    return sum(bool(re.search(rf"\b{w}s?\b", text, re.I)) for w in PLACE) >= 2


def runs(text, k=5):
    words = re.findall(r"[a-z']+", text.lower().replace("’", "'"))
    return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}


def shared(a, b, same, common=frozenset(), far=5):
    """Mean number of runs two arms' entries share, and how many pairs of entries that is over.
    a, b: one set of runs per entry from turn 2 on. same: pair equal turns, else turns `far` or more apart."""
    found = [len((x & y) - common) for i, x in enumerate(a) for j, y in enumerate(b)
             if ((i == j) if same else abs(i - j) >= far)]
    return (sum(found) / len(found) if found else float("nan")), len(found)


def table(arms, show_turns):
    print(f"  {'arm':12} {'n':>3} {'marked':>7} {'slips':>9} {'ended':>6} {'asks':>9} {'pronoun':>8} {'no one':>7} {'place':>6} {'contr':>6}  "
          + " ".join(f"{k:>8}" for k in FAMILIES))
    for name, entries in arms.items():
        e = entries[1:]
        n = len(e)
        each = [slips(written(r)) for r in e]
        ended = [r for r in e if r.get("ended")]
        clean = [r for r in e if not marked(r)]
        pronoun = [r["turn"] for r in clean if any(rx.search(r["text"]) for rx in W.MARKERS.values())]
        place = [r["turn"] for r in e if in_a_place(r["text"])]
        contr = 100 * sum(len(CONTRACTION.findall(r["text"])) for r in e) / max(1, sum(len(r["text"].split()) for r in e))
        print(f"  {name:12} {n:>3} {sum(marked(r) for r in e):>7} {f'{sum(v > 0 for v in each)}, {sum(each)}':>9} {len(ended):>6} "
              f"{f'{sum(ends_on_a_question(r["text"]) for r in ended)}/{len(ended)}':>9} {f'{len(pronoun)}/{len(clean)}':>8} "
              f"{sum(W.asks_no_one(r['text']) for r in clean):>7} {len(place):>6} {contr:>6.1f}  "
              + " ".join(f"{sum(bool(rx.search(r['text'])) for r in e):>8}" for rx in FAMILIES.values()))
        if show_turns:
            print(f"    pronoun at turns {pronoun}; a body in a place at {place}; talk at "
                  f"{[r['turn'] for r in e if FAMILIES['talk'].search(r['text'])]}; slips at {[r['turn'] for r, v in zip(e, each) if v]}")


def pair(directory, arms, a, b):
    if a not in arms or b not in arms:
        return
    common = runs(arms[a][0]["text"])
    ga, gb = [runs(r["text"]) for r in arms[a][1:]], [runs(r["text"]) for r in arms[b][1:]]
    print(f"\n  five-word runs shared by {a} and {b}: at the same turn {'%.2f (n %d)' % shared(ga, gb, True, common)}; "
          f"five or more turns apart {'%.2f (n %d)' % shared(ga, gb, False, common)}")
    own = [len((ga[i] & ga[i - 1]) - common) for i in range(1, len(ga))]
    print(f"  {a} beside its own entry of the turn before: {sum(own) / max(1, len(own)):.2f} (n {len(own)})")
    for other in arms:
        if other not in (a, b):
            go = [runs(r["text"]) for r in arms[other][1:]]
            print(f"    for scale, {a} and {other}: same turn {'%.2f (n %d)' % shared(ga, go, True, common)}; apart {'%.2f (n %d)' % shared(ga, go, False, common)}")
    lyric = FAMILIES["lyric"]
    print(f"  words of the lyric family by turn ({a}/{b}): "
          + " ".join(f"{x['turn']}:{len(lyric.findall(x['text']))}/{len(lyric.findall(y['text']))}" for x, y in zip(arms[a][1:], arms[b][1:])))
    leans, dirs = os.path.join(directory, a, "leans.npy"), os.path.join(directory, a, "dirs.npy")
    if np is None or not (os.path.exists(leans) and os.path.exists(dirs)):
        print("  (the direction table needs NumPy and the arm's leans.npy and dirs.npy; skipped)")
        return
    given, wrote = np.load(leans).astype(float), np.load(dirs).astype(float)      # row t-1: given at, written at, turn t
    centre = given[2:].mean(axis=0)
    centre /= np.linalg.norm(centre) + 1e-12
    print(f"  the direction given to {a} at each turn: beside the entry before it, beside the direction given a turn earlier, beside its own mean over turns 3 on")
    for t in range(2, len(given) + 1):
        earlier = f"{given[t - 1] @ given[t - 2]:+.2f}" if t > 2 else "     "
        print(f"    {t:>3}  {given[t - 1] @ wrote[t - 2]:+.2f}  {earlier}  {given[t - 1] @ centre:+.2f}  marked: {'x' if marked(arms[a][t - 2]) else '.'} the entry before")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("directory")
    ap.add_argument("--pair", nargs=2, default=["echo", "echo-yoked"], metavar=("ARM", "TWIN"))
    ap.add_argument("--turns", action="store_true", help="list the turns behind some of the counts")
    a = ap.parse_args()
    meta_path = os.path.join(a.directory, "chains.json")
    meta = {}
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
    names = [n for n in meta.get("arms", []) if os.path.exists(os.path.join(a.directory, n, "entries.jsonl"))] or \
        sorted(n for n in os.listdir(a.directory) if os.path.exists(os.path.join(a.directory, n, "entries.jsonl")))
    arms = {n: rows(os.path.join(a.directory, n, "entries.jsonl")) for n in names}
    print(f"chain voices: {len(arms)} arms; model {meta.get('model')}; layer {meta.get('layer')}; strength {meta.get('strength')}")
    table(arms, a.turns)
    pair(a.directory, arms, *a.pair)


if __name__ == "__main__":
    main()
