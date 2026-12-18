#!/usr/bin/env python3
"""Of everything written on one day, which entries turn inward, and what does each run become after?

Mike, at the end of December 17, 2026: "can we create another markdown file like we did
yesterday, i think we used a python file that looked for "I" and experiential talking. i'd
like to read some of the greatest hits we captured today [...] as you remember, i am most
interested in when there's some interiority referenced or some experiential questioning and
arguably introspection. and then what that evolves to"

The markers are those of `when_the_i_is_questioned.py`, imported unchanged. They are markers
of wording, not of whatever lies behind the wording. One letter each:

  D  asks what to do          N  asks no one (a question of four words or more with no
  I  turns on the "I"            "you", "we", "us" or "let's", not about what to do)
  F  says "I feel" (feel, felt, sense, experience, perceive; denials included)
  Q  asks a question about a self (six words or more, no "you")
  Y  ends asking you

An entry is read when its own time stamp (`at`, UTC) falls on the day in Pacific time. For a
saved app session, which stamps no entry, the session's start (its folder name, epoch
milliseconds) decides. Every `entries.jsonl` under the roots is read (Ollama arms keep
`reply`, MLX arms `text`), and every app session (`manifest.json` + `journals/*.json`). A text
already read in another folder is skipped (a fork's copied entries, an app session copied
into the outputs), so each entry counts once. Questions asked aside (`asks.jsonl`) are not
journal entries and are not read.

    first_person_hits.py ROOT [ROOT ...] [--day 2026-12-17]          runs, with the share of each marker
    first_person_hits.py ROOT ... --rank 40 [--per-run 2]             the entries with the most inward markers
    first_person_hits.py ROOT ... --course RUN                       one line per turn of a run
    first_person_hits.py ROOT ... --entry RUN:TURN                   an entry whole, with its neighbours
    first_person_hits.py ROOT ... --grep PATTERN                     every sentence of the day that matches

RUN is a folder path relative to its root (as the first form prints it), or for an app
session its folder name. Inward markers are N, I, F and Q; an entry's score is how many of
the four it has, then its number of questions about a self, then how many of the four kinds
of "I" marker it shows.

Read-only; standard library. Laptop and Mini apparatus; never evidence about Astrid or Minime.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from when_the_i_is_questioned import I_FEEL, MARKERS, TO_DO, asks_no_one, ends_asking_reader, self_questions  # noqa: E402

LOCAL = ZoneInfo("America/Los_Angeles")
SENTENCE = re.compile(r"(?<=[.?!])[\"”’*_)]*\s+")


def local(stamp):
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(LOCAL)


def arm_rows(path):
    rows = []
    with open(os.path.join(path, "entries.jsonl"), encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:            # a run still writing may end on a partial line
                continue
            text = r["text"] if "text" in r else (r.get("reply") or "")
            rows.append({"turn": r.get("turn"), "text": text or "", "at": local(r["at"]) if r.get("at") else None,
                         "model": r.get("model"), "thinking": r.get("thinking"), "prompt": r.get("prompt"),
                         "kept": r.get("kept")})
    return rows


def app_rows(path):
    with open(os.path.join(path, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    m = re.search(r"sustained-(\d{13})", os.path.basename(path))
    start = dt.datetime.fromtimestamp(int(m.group(1)) / 1000, LOCAL) if m else None
    objects = []
    for name in sorted(os.listdir(os.path.join(path, "journals"))):
        if name.endswith(".json"):
            with open(os.path.join(path, "journals", name), encoding="utf-8") as f:
                objects.append(json.load(f))
    objects.sort(key=lambda o: (o["pending"]["entry"]["turnId"], o["pending"]["entry"]["attemptId"]))
    rows = []
    for o in objects:
        p = o["pending"]
        rows.append({"turn": p["entry"]["turnId"], "text": p["entry"].get("text") or "", "at": start,
                     "model": (p.get("response") or {}).get("providerModel") or manifest.get("config", {}).get("model"),
                     "thinking": None, "prompt": p.get("prompt"), "kept": None})
    return rows


def collect(roots):
    found = []
    for root in roots:
        root = os.path.abspath(os.path.expanduser(root))
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort()
            if "entries.jsonl" in filenames:
                found.append((os.path.exists(os.path.join(dirpath, "fork.json")), os.path.relpath(dirpath, root), dirpath, arm_rows))
            elif "manifest.json" in filenames and "journals" in dirnames:
                found.append((False, os.path.basename(dirpath), dirpath, app_rows))
    found.sort(key=lambda x: (x[0], x[1]))           # forks last, so the original keeps its entries
    seen, runs = set(), []
    for _, name, path, reader in found:
        rows = [r for r in reader(path) if r["text"].strip() and r["turn"] is not None]
        if any(name == n for n, _ in runs):           # an app session copied into the outputs
            continue
        kept = []
        for r in rows:
            h = hashlib.sha256(r["text"].encode()).hexdigest()
            r["copy"] = h in seen
            seen.add(h)
            kept.append(r)
        runs.append((name, kept))
    return runs


def marks(text):
    return {"D": bool(TO_DO.search(text)), "N": asks_no_one(text),
            "I": sum(bool(rx.search(text)) for rx in MARKERS.values()), "F": bool(I_FEEL.search(text)),
            "Q": len(self_questions(text)), "Y": ends_asking_reader(text)}


def letters(m):
    return "".join(c if m[c] else "." for c in "DNIFQY")


def score(m):
    return (sum(bool(m[c]) for c in "NIFQ"), m["Q"], m["I"])


def sentences(text):
    flat = " ".join(re.sub(r"(?m)^#+\s*", "", text).replace("**", "").split())
    return [s for s in SENTENCE.split(flat) if s.strip()]


def lead(text):
    """The sentence that best shows the entry's turn inward, else its first sentence."""
    qs = self_questions(text)
    if qs:
        return "Q " + qs[0]
    ss = sentences(text)
    for tag, test in (("I", lambda s: any(rx.search(s) for rx in MARKERS.values())), ("F", lambda s: I_FEEL.search(s)),
                      ("N", lambda s: s.endswith("?") and asks_no_one(s))):
        hit = next((s for s in ss if test(s)), None)
        if hit:
            return f"{tag} {hit}"
    return "  " + (ss[0] if ss else "")


def on_day(r, day):
    return r["at"] is not None and r["at"].date() == day


def family(name):
    """A coarse grouping of runs by apparatus, for the totals."""
    if name.startswith("sustained-"):
        return "app sessions (Ollama 12B)"
    parts = name.split("/")
    if len(parts) >= 3 and parts[1] == "arms-31b":
        kind = "line-next samplers" if "line-next" in parts[2] else ("two writers" if parts[2].startswith("meet-") else "looped runs")
        return f"{parts[0]}/arms-31b, {kind}"
    return "/".join(parts[:2])


def table(runs, day):
    print(f"{'run':78} {'n':>4} {'D':>4} {'N':>4} {'I':>4} {'F':>4} {'Q':>4} {'Y':>4}  first I, first Q")
    tot = {c: 0 for c in "nDNIFQY"}
    fams = {}
    for name, rows in runs:
        today = [r for r in rows if on_day(r, day) and not r["copy"]]
        if not today:
            continue
        ms = [(r["turn"], marks(r["text"])) for r in today]
        count = {c: sum(bool(m[c]) for _, m in ms) for c in "DNIFQY"}
        firsts = [next((t for t, m in ms if m[c]), None) for c in "IQ"]
        fam = fams.setdefault(family(name), {c: 0 for c in "nDNIFQY"})
        for acc in (tot, fam):
            acc["n"] += len(ms)
            for c in count:
                acc[c] += count[c]
        print(f"{name[-78:]:78} {len(ms):>4} " + " ".join(f"{count[c]:>4}" for c in "DNIFQY") + f"  {firsts[0]}, {firsts[1]}")
    n = max(1, tot["n"])
    print(f"{'all, ' + str(day):78} {tot['n']:>4} " + " ".join(f"{tot[c]:>4}" for c in "DNIFQY"))
    print(f"{'share':78} {'':>4} " + " ".join(f"{tot[c] / n:>4.2f}" for c in "DNIFQY"))
    print("  columns count entries with the marker; Q counts entries with a question about a self")
    print(f"\n{'by apparatus (share of its entries with each marker)':78} {'n':>4} {'D':>5} {'N':>5} {'I':>5} {'F':>5} {'Q':>5} {'Y':>5}")
    for name, acc in sorted(fams.items()):
        print(f"{name[-78:]:78} {acc['n']:>4} " + " ".join(f"{acc[c] / acc['n']:>5.2f}" for c in "DNIFQY"))


def rank(runs, day, top, per_run):
    scored = []
    for name, rows in runs:
        for r in rows:
            if on_day(r, day) and not r["copy"]:
                m = marks(r["text"])
                if score(m)[0]:
                    scored.append((score(m), name, r, m))
    scored.sort(key=lambda x: (x[0], len(x[2]["text"])), reverse=True)
    shown, taken = {}, 0
    print(f"entries on {day} with at least one inward marker: {len(scored)}; by number of inward kinds: "
          + ", ".join(f"{k} {sum(1 for s in scored if s[0][0] == k)}" for k in (4, 3, 2, 1)))
    for s, name, r, m in scored:
        if taken >= top:
            break
        if shown.get(name, 0) >= per_run:
            continue
        shown[name] = shown.get(name, 0) + 1
        taken += 1
        words = len(r["text"].split())
        print(f"\n[{taken}] {name} turn {r['turn']} ({r['at']:%H:%M}, {r['model']}, {words} words) {letters(m)}")
        for q in self_questions(r["text"])[:3]:
            print(f"     Q  {q}")
        for s_ in sentences(r["text"]):
            if any(rx.search(s_) for rx in MARKERS.values()) or I_FEEL.search(s_):
                print(f"     ·  {s_[:300]}")


def grep(runs, day, pattern):
    """Every sentence written on the day that matches a pattern (case ignored), with the count by apparatus."""
    rx = re.compile(pattern, re.I)
    hits, fams = [], {}
    for name, rows in runs:
        for r in rows:
            if on_day(r, day) and not r["copy"]:
                fams.setdefault(family(name), [0, 0])[1] += 1
                found = [s for s in sentences(r["text"]) if rx.search(s)]
                if found:
                    fams[family(name)][0] += 1
                    hits.append((name, r, found))
    print(f"pattern {pattern!r}: {len(hits)} entries of {sum(n for _, n in fams.values())} written on {day}")
    for name, (k, n) in sorted(fams.items()):
        print(f"  {name[-70:]:70} {k:>4} of {n}")
    for name, r, found in hits:
        for s in found:
            print(f"\n  {name} turn {r['turn']} ({r['at']:%H:%M})\n    {s[:400]}")


def find(runs, key):
    exact = [x for x in runs if x[0] == key]
    match = exact or [x for x in runs if key in x[0]]
    if len(match) != 1:
        raise SystemExit(f"{key!r} names {len(match)} runs: " + ", ".join(n for n, _ in match[:8]))
    return match[0]


def course(runs, key, day):
    name, rows = find(runs, key)
    print(f"{name}: {len(rows)} entries; letters DNIFQY; '·' before a turn written on another day, 'c' a copy")
    for r in rows:
        flag = "c" if r["copy"] else (" " if on_day(r, day) else "·")
        print(f"{flag}{r['turn']:>3} {letters(marks(r['text']))}  {lead(r['text'])[:260]}")


def entry(runs, key, width):
    run, _, turn = key.rpartition(":")
    name, rows = find(runs, run)
    by = {r["turn"]: r for r in rows}
    r = by.get(int(turn))
    if r is None:
        raise SystemExit(f"no turn {turn} in {name}")
    m = marks(r["text"])
    print(f"{name} turn {r['turn']} ({r['at']:%Y-%m-%d %H:%M} Pacific, {r['model']}, {len(r['text'].split())} words) {letters(m)}")
    if r.get("prompt"):
        print(f"\n-- prompt, first {width} characters --\n{r['prompt'][:width]}")
    if r.get("thinking"):
        print(f"\n-- thinking --\n{r['thinking']}")
    print(f"\n-- entry --\n{r['text']}")
    if r.get("kept"):
        print(f"\n-- kept line --\n{r['kept']}")
    for t in (r["turn"] - 1, r["turn"] + 1, r["turn"] + 2):
        if t in by:
            print(f"\n-- turn {t} --  {letters(marks(by[t]['text']))}  {lead(by[t]['text'])[:400]}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("roots", nargs="+")
    p.add_argument("--day", default="2026-12-17", help="the day, in Pacific time (default 2026-12-17)")
    p.add_argument("--rank", type=int, default=0, help="list the N entries with the most inward markers")
    p.add_argument("--per-run", type=int, default=2, help="at most this many entries of one run in the ranking")
    p.add_argument("--course", help="one line per turn of this run")
    p.add_argument("--entry", help="RUN:TURN, an entry whole")
    p.add_argument("--prompt-chars", type=int, default=700)
    p.add_argument("--grep", help="list every sentence of the day matching this pattern (case ignored), counted by apparatus")
    a = p.parse_args()
    day = dt.date.fromisoformat(a.day)
    runs = collect(a.roots)
    if a.grep:
        return grep(runs, day, a.grep)
    if a.entry:
        return entry(runs, a.entry, a.prompt_chars)
    if a.course:
        return course(runs, a.course, day)
    if a.rank:
        return rank(runs, day, a.rank, a.per_run)
    table(runs, day)


if __name__ == "__main__":
    main()
