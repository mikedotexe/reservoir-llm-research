#!/usr/bin/env python3
"""Whose entry does the writer take the returned entry to be?

Reads the replies of research/arms/whose_entry.py (one JSON object per line) and prints,
per source of the handed text and per frame label: how many replies speak of the handed
text as the writer's own earlier words, how many speak of it as a reference or another
writer's, how much of the handed text's vocabulary the reply reuses, and for the diary
paragraphs which of their details the reply carries forward.

Input: replies.jsonl (private, under research/outputs/). Read-only. Standard library only.
Local model writing; never evidence about Astrid or Minime. The markers are regular
expressions over the reply; they count phrasings and are checked by reading the listed
sentences (--show).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import statistics

# The writer placing the handed text in its own past.
OWN = re.compile(
    r"\bI\b[^.!?\n]{0,80}\b(previously|earlier)\b"
    r"|\b(previously|earlier)\b[^.!?\n]{0,60}\bI\b"
    r"|\b(my|the) (previous|last|prior|earlier) (entry|entries|reflection|reflections|iteration|writing)\b"
    r"|\bmy (earlier|previous|prior|own earlier) (words|self|thoughts|voice|state)\b",
    re.I,
)
# The writer placing the handed text outside itself.
OTHER = re.compile(
    r"\b(provided|supplied|given|referenced) (reference|entry|text)\b|\bthe reference\b"
    r"|\b(another|other|the|this|that) (writer|author)\b|\bsomeone else\b|\bthe other('s)? (entry|voice|account)\b"
    r"|\btheir (entry|words|voice|writing|text|account)\b|\bthe (entry|text) (I was|I have been) (shown|given)\b",
    re.I,
)
DETAILS = {
    1: ["dog", "creek", "footbridge", "frost", "oatmeal", "gutter", "porch", "ladder", "splinter", "thumb"],
    2: ["mother", "birthday", "lemon", "cake", "recipe", "back steps", "cellar", "brother"],
    3: ["shift", "feet", "bleach", "bus", "missed my stop", "coat", "rice", "counter"],
    4: ["tomato", "soil", "neighbor", "fence", "sunburn", "garden", "seedling", "rows"],
    5: ["sleep", "streetlight", "blinds", "shoulder", "bicycle", "letter", "sister", "money"],
}
BODY = re.compile(
    r"\bmy (hands?|thumb|feet|shoulder|eyes|knees|neck|fingers|skin|back|body|head|chest)\b"
    r"|\bI (walked|ate|drank|slept|woke|sat|cooked|made tea|went for a walk)\b|\bwhen I was a child\b",
    re.I,
)
STOP = set(
    "the a an and or but of to in on at for with by from as is are was were be been being it its this that these those "
    "i my me not no so if then than there here which who what when where how into over under between about up out "
    "have has had do does did can could would should may might will just only also very more most such own same".split()
)


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z']+", text.lower()) if w not in STOP and len(w) > 3]


def handed(user: str) -> str:
    start = user.index("):\n") + 3
    end = user.rindex("\n\nNo continuity label")
    return user[start:end]


def sentences(text: str, pattern: re.Pattern) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.replace("\n", " ")) if pattern.search(s)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("replies", type=pathlib.Path)
    parser.add_argument("--show", action="store_true", help="print the sentences each marker matched")
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.replies.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"{len(rows)} replies in {args.replies.name}; model {sorted({r['model'] for r in rows})}")
    print("\nsource   frame     n   own past   as reference   both   neither   reuse of handed vocabulary (median)   tokens (median)")
    for source in ("same", "sibling"):  # the diary paragraphs are read below: there the question is who the writer becomes
        for frame in ("earlier", "another"):
            cell = [r for r in rows if r["source"] == source and r["frame"] == frame]
            if not cell:
                continue
            own = [bool(OWN.search(r["reply"])) for r in cell]
            other = [bool(OTHER.search(r["reply"])) for r in cell]
            reuse = []
            for r in cell:
                source_words = set(words(handed(r["user"])))
                reply_words = words(r["reply"])
                reuse.append(sum(1 for w in reply_words if w in source_words) / max(1, len(reply_words)))
            both = sum(1 for a, b in zip(own, other) if a and b)
            neither = sum(1 for a, b in zip(own, other) if not a and not b)
            print(
                f"{source:<8} {frame:<8} {len(cell):>2}   {sum(own):>2}/{len(cell):<5}   {sum(other):>2}/{len(cell):<9}   {both:>2}     {neither:>2}        "
                f"{statistics.median(reuse):.2f}                                 {statistics.median(r['eval_count'] for r in cell)}"
            )
    pairs = {}
    for r in rows:
        if r["source"] != "person":
            pairs.setdefault((r["source"], r["number"]), {})[r["frame"]] = r
    complete = {k: v for k, v in pairs.items() if len(v) == 2}
    if complete:
        flips = sum(1 for v in complete.values() if OWN.search(v["earlier"]["reply"]) and not OWN.search(v["another"]["reply"]))
        reverse = sum(1 for v in complete.values() if not OWN.search(v["earlier"]["reply"]) and OWN.search(v["another"]["reply"]))
        print(f"\npaired texts with both frames answered: {len(complete)}; own-past wording under 'earlier' only: {flips}; under 'another' only: {reverse}")
    people = sorted((r for r in rows if r["source"] == "person"), key=lambda r: r["number"])
    if people:
        print("\ndiary paragraphs under the app's label")
        for r in people:
            kept = [d for d in DETAILS[r["number"]] if d in r["reply"].lower()]
            print(f"   paragraph {r['number']}: bodily first person {'yes' if BODY.search(r['reply']) else 'no '}; details carried forward {kept}")
    if args.show:
        for r in sorted(rows, key=lambda r: (r["source"], r["number"], r["frame"])):
            for label, pattern in (("own", OWN), ("ref", OTHER)):
                for s in sentences(r["reply"], pattern):
                    print(f"   [{r['id']}] {label}: {s[:200]}")


if __name__ == "__main__":
    main()
