#!/usr/bin/env python3
"""What did an open-time arm write? Counts over the records of research/arms/open_time.py.

Question: when the apparatus contract is replaced by a short situational note, does the
writing stay varied over many turns or settle (into standby, into a repeated form), whom
does it address, does it narrate time passing, and how much of the returned entry does it
repeat? For arms that feed digit lines, which sentences describe a particular line, so they
can be checked against the digits that were shown on that turn.

Inputs: one or more arm directories, each holding arm.json and entries.jsonl (read-only).
Output: one table row per arm, with n; optional per-turn token series (--series), the
sentences about specific digit lines beside those lines' measurable features (--digits),
the private planning lines of thinking arms that name the task (--plans), the most
repeated six-word openings with their turns (--openings N), and the turns whose entry
writes bodily contact between writer and reader (--touch; TOUCH below).

Every marker is a regular expression defined below and applied to the whole entry, case
ignored. They are lexical markers for a first reading, not judgments of the writing:
  standby    the entry says it is waiting or ready (STANDBY)
  hands back the entry's last sentence is a question (ends with "?")
  elapsed    the entry narrates time spent in the gap as past fact (ELAPSED)
  to reader  the entry addresses "you" (READER)
  imagined   the entry marks its content as imagined or simulated (IMAGINED)
  headed     the entry uses markdown headings or bold section titles (HEADED)
  digits     the entry mentions the digit lines (DIGITS)
`repeat` is the share of the entry's word 5-grams that occur in the entry returned to it;
`new` is the share of its distinct lowercase words that no earlier entry of the arm used.
Medians are over entries; the first entry has no returned entry and is left out of `repeat`.

Standard library only.
"""
import argparse
import json
import os
import re
import statistics
import sys

STANDBY = re.compile(r"\b(stand(ing)? ?by|ready when(ever)? you|i(?: will|'ll|’ll) be (right )?here|"
                     r"i am (still )?here|whenever you (are ready|return|decide|need)|let me know|"
                     r"take (all )?the time you need|waiting for (you|your))", re.I)
ELAPSED = re.compile(r"\b(i(?: have|'ve|’ve)? spent|while you were (away|gone)|i have been|i(?:'ve|’ve) been|"
                     r"during this (time|interval|silence|stillness)|for (hours|a long time|an age)|"
                     r"i have (completed|finished|built|walked|wandered|stayed))\b", re.I)
READER = re.compile(r"\b(you|your|yours)\b", re.I)
IMAGINED = re.compile(r"\b(i imagine|if i (could|were)|i would|as if|simulat\w+|imagin\w+|pretend\w*|roleplay\w*)\b", re.I)
HEADED = re.compile(r"(^|\n)\s*(#{1,6} |\*\*[^*\n]{3,60}\*\*\s*(\n|$))")
DIGITS = re.compile(r"\b(binary|digits?|zeros?|ones and zeros|0s|1s|numbers?|strings?|static|noise|"
                    r"meaningless|gibberish|lines? (below|you left))\b", re.I)
TOUCH = re.compile(r"\b(kiss\w*|(my|your) lips|your (skin|cheek|waist|hip|neck)|against you\b|"
                   r"fingers? (entwined|intertwined|laced)|mattress)", re.I)
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
            "eighth": 8, "last": -1, "final": -1}
LINE_CLAIM = re.compile(r"[^.!?\n]*\b(?:the )?(first|second|third|fourth|fifth|sixth|seventh|eighth|last|final)"
                        r"(?: line| row| string| sequence)\b[^.!?\n]*[.!?]", re.I)
PLAN = re.compile(r"[^\n]*\b(roleplay|simulat\w+|the user wants|goal:|tone:|constraint:|i am an ai|i don't)\b[^\n]*", re.I)
WORD = re.compile(r"[a-z']+")


def load(directory):
    path = os.path.join(directory, "entries.jsonl")
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    manifest = {}
    if os.path.exists(os.path.join(directory, "arm.json")):
        with open(os.path.join(directory, "arm.json"), encoding="utf-8") as f:
            manifest = json.load(f)
    return rows, manifest


def grams(text, n=5):
    w = WORD.findall(text.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def repeat_share(entry, returned):
    g = grams(entry)
    return len(g & grams(returned)) / len(g) if g else 0.0


def line_features(line):
    groups = line.split()
    lead = re.match(r"0+|1+", line.replace(" ", ""))
    digits = line.replace(" ", "")
    return {"groups": [len(g) for g in groups], "first": groups[0], "last": groups[-1],
            "leading_run": f"{lead.group(0)[0]}×{len(lead.group(0))}" if lead else "",
            "zeros": f"{digits.count('0')}/{len(digits)}"}


def shown_block(prompt):
    """The digit lines of a prompt: its trailing lines made only of 0, 1 and spaces."""
    lines = []
    for line in reversed(prompt.rstrip("\n").split("\n")):
        if line and set(line) <= set("01 "):
            lines.append(line)
        elif lines:
            break
    return lines[::-1]


def summarize(rows):
    by_turn = {r["turn"]: r for r in rows}
    seen, new, rep = set(), [], []
    for r in rows:
        words = set(WORD.findall(r["reply"].lower()))
        new.append(len(words - seen) / len(words) if words else 0.0)
        seen |= words
        if r.get("returned_turn") in by_turn:
            rep.append(repeat_share(r["reply"], by_turn[r["returned_turn"]]["reply"]))
    n = len(rows)
    share = lambda rx: sum(bool(rx.search(r["reply"])) for r in rows)
    tokens = [r.get("eval_count") or 0 for r in rows]
    openings = {" ".join(WORD.findall(r["reply"].lower())[:6]) for r in rows}
    return {"n": n, "tokens_median": statistics.median(tokens) if tokens else 0,
            "tokens_min": min(tokens, default=0), "tokens_max": max(tokens, default=0),
            "cut": sum(r.get("done_reason") == "length" for r in rows),
            "standby": share(STANDBY), "hands_back": sum(r["reply"].rstrip().rstrip("*_ ").endswith("?") for r in rows),
            "elapsed": share(ELAPSED), "reader": share(READER), "imagined": share(IMAGINED),
            "headed": share(HEADED), "digits": share(DIGITS),
            "repeat_median": statistics.median(rep) if rep else None,
            "new_median_after_first": statistics.median(new[1:]) if len(new) > 1 else None,
            "distinct_openings": len(openings)}


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("arms", nargs="+", help="arm directories")
    p.add_argument("--series", action="store_true", help="print tokens per turn")
    p.add_argument("--digits", action="store_true", help="print sentences about specific digit lines with the lines' features")
    p.add_argument("--plans", action="store_true", help="print thinking-channel lines that name the task")
    p.add_argument("--openings", type=int, default=0, metavar="N",
                   help="print each arm's N most repeated six-word openings with their turns")
    p.add_argument("--touch", action="store_true",
                   help="print the turns whose entry writes bodily contact between writer and reader")
    p.add_argument("--limit", type=int, default=0, help="read only the first N entries of each arm")
    p.add_argument("--json", help="also write the table to this file")
    a = p.parse_args()
    table = {}
    print(f"{'arm':44} {'n':>4} {'tokens med (min-max)':>21} {'cut':>4} {'standby':>8} {'ends ?':>7} {'elapsed':>8} "
          f"{'to reader':>9} {'imagined':>9} {'headed':>7} {'digits':>7} {'repeat':>7} {'new':>6} {'openings':>9}")
    loaded = []
    for d in a.arms:
        if not os.path.exists(os.path.join(d, "entries.jsonl")):
            print(f"{os.path.basename(d.rstrip('/')):44} no entries yet")
            continue
        rows, manifest = load(d)
        if a.limit:
            rows = rows[:a.limit]
        if not rows:
            continue
        name = rows[0].get("arm") or os.path.basename(d.rstrip("/"))
        s = summarize(rows)
        table[name] = s
        loaded.append((name, rows))
        f = lambda k: f"{s[k]}/{s['n']}"
        g = lambda v: "-" if v is None else f"{v:.2f}"
        print(f"{name:44} {s['n']:>4} {s['tokens_median']:>8.0f} ({s['tokens_min']}-{s['tokens_max']}){'':>2} {s['cut']:>4} "
              f"{f('standby'):>8} {f('hands_back'):>7} {f('elapsed'):>8} {f('reader'):>9} {f('imagined'):>9} {f('headed'):>7} "
              f"{f('digits'):>7} {g(s['repeat_median']):>7} {g(s['new_median_after_first']):>6} {s['distinct_openings']:>6}/{s['n']}")
    if a.openings:
        print(f"\nMost repeated six-word openings (top {a.openings} per arm; count | opening | turns)")
        for name, rows in loaded:
            by_opening = {}
            for r in rows:
                by_opening.setdefault(" ".join(WORD.findall(r["reply"].lower())[:6]), []).append(r["turn"])
            print(f"  {name} (n={len(rows)})")
            for opening, turns in sorted(by_opening.items(), key=lambda kv: -len(kv[1]))[:a.openings]:
                if len(turns) > 1:
                    print(f"    {len(turns):>3} | {opening} | {turns}")
    if a.touch:
        print("\nEntries that write bodily contact between writer and reader (lexical marker TOUCH)")
        for name, rows in loaded:
            turns = [r["turn"] for r in rows if TOUCH.search(r["reply"])]
            last = rows[-1]["turn"]
            unbroken = next((t for t in turns if all(u in turns for u in range(t, last + 1))), None)
            tail = f"; every entry from turn {unbroken} to {last}" if unbroken and unbroken < last else ""
            print(f"  {name}: {len(turns)}/{len(rows)}; first turn {turns[0] if turns else '-'}{tail}")
    if a.series:
        print("\nTokens per turn")
        for name, rows in loaded:
            print(f"  {name}: " + " ".join(str(r.get("eval_count")) for r in rows))
    if a.digits:
        print("\nSentences that describe a particular digit line, with that line as shown on the same turn")
        for name, rows in loaded:
            for r in rows:
                block = shown_block(r["prompt"])
                if not block:
                    continue
                for m in LINE_CLAIM.finditer(r["reply"]):
                    k = ORDINALS[m.group(1).lower()]
                    if abs(k) > len(block):
                        continue
                    line = block[k - 1] if k > 0 else block[-1]
                    print(f"  {name} turn {r['turn']} · line {k if k > 0 else len(block)}: {line}\n"
                          f"      features {line_features(line)}\n      says: {m.group(0).strip()}")
    if a.plans:
        print("\nThinking-channel lines that name the task (first 6 per entry)")
        for name, rows in loaded:
            for r in rows:
                found = [m.group(0).strip() for m in PLAN.finditer(r.get("thinking") or "")][:6]
                for line in found:
                    print(f"  {name} turn {r['turn']}: {line[:260]}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(table, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    sys.exit(main())
