#!/usr/bin/env python3
"""Over a run, when does the writer ask what to do, and when does it turn on the word "I"?

Mike, reading the night's entries on December 16, 2026: "i feel like once the 'what should i
do?' begins, and then there's recurrence, that helps morph later on into questioning the I
pronoun, wrestling with it, then the next (likely) phase... it seems to follow like that. i
could also read it in the nice table you had in the markdown file showing the one-line
summations."

Two things can be counted without reading for meaning. They are markers of wording, not of
whatever lies behind the wording.

  asks what to do    a question in the entry about what to do with the time ("What shall we
                     build?", "What do you want to do with this time?")
  turns on the "I"   the pronoun set off as a word ("I" in quotation marks or italics), the
                     word "pronoun", or the self as a noun ("a self", "the self", "selfhood",
                     "sense of self"); also a "who am I / who is speaking" question

  says "I feel"      (added after Mike's next message: "and perhaps it's experiential
                     verbiage") the writer as the subject of feel, felt, sense, experience
                     or perceive, denials included ("I do not experience time")

  asks no one        (added after Mike's "it often begins asking rhetorical questions,
                     somewhat deeper questions") a question with no "you", "your", "we", "us"
                     or "let's" in it that is not a question about what to do

  ends asking you    (added after Mike's "this 'ask the user a follow-up question at the
                     end' is something that goes away as the ... introspections emerge")
                     the entry's last paragraph, a kept line aside, ends with a question
                     mark and holds a question with "you", "your", "we" or "us" in it

For each arm folder (entries.jsonl with `text` or `reply`): the share of entries with each
marker, the first turn it occurs, and the share in each third of the run. For arms that keep
one line (`kept`), three strips over the kept lines in order. Their form:

  L  a proposal ("Let's ...")        ?  a question            w  "I wonder ..."
  I  another line beginning "I"      W  a line beginning "We"  .  anything else

whether the line names a self (S: the nouns self, identity, persona; "I am a/an/the ...",
"I exist", "who am I": the writer saying what it is), and
whether it holds a word of experience (e: feel, felt, feeling, sensation, experience), and
whether it brings a subject of its own (T: three or more words that no other kept line of the
run uses; added after Mike's "deep contemplation on some topic of their own choosing", for
which he gave the line "Let's consider if a connection based on pure information can ever
achieve the "weight" of a biological bond.").

    when_the_i_is_questioned.py <arm folder> [<arm folder> ...] [--show N]
    when_the_i_is_questioned.py --self-questions <arm folder> [<arm folder> ...]

The second form lists every question about a self that the runs asked (after Mike's "another
great example in a one-liner to hunt for": 'Is the "self" a destination we reach, or the
friction created by the movement toward it?'): a question of six words or more that names a
self or sets the pronoun off as a word, with no "you" or "your" in it; and, over the runs of
59 entries or more, how many have one and at which turn the first comes.

Read-only; standard library. Laptop and Mini apparatus; never evidence about Astrid or Minime.
"""
import argparse
import json
import os
import re

QUOTES = "\"“”‘’'*_"
MARKERS = {
    "the pronoun as a word": re.compile(r"(?<![A-Za-z])[" + QUOTES + r"]I[" + QUOTES + r"](?![A-Za-z])"),
    "pronoun": re.compile(r"\bpronouns?\b", re.I),
    "the self as a noun": re.compile(r"\b(?:a|the|my|this|that|any|no|its own|my own)\s+(?:\w+\s+)?self\b|\bselfhood\b|\bsense of self\b"
                                     r"|[\"“]self[\"”]", re.I),
    "who am I": re.compile(r"\bwho (?:or what )?(?:am I|is speaking|is writing|is the one)\b", re.I),
}
I_FEEL = re.compile(r"\bI (?:(?:do not|don't|cannot|can't|can|also|still|just|simply|almost|really|now|often|sometimes|never) )?"
                    r"(?:feel|felt|sense|experience|perceive)\b")
# A kept line names a self when it uses one of the nouns, or says what the writer is. Tightened on December 16 at 21:25, after
# every flagged line of three runs had been read and before any sampler line was: a bare "who" ("the one who remains") and any
# "I am" ("I am interested in", "I am capable of") had counted; now "I am" must be followed by what the writer says it is.
SELF_LINE = re.compile(r"\b(?:self(?!-)|selfhood|identity|identities|persona|personas)\b"
                       r"|\bI am (?:a|an|the|not|no|only|just|still|more|less|both|neither|what|who|where|here)\b"
                       r"|\bI exist\b|\b(?:who|what) am I\b", re.I)
EXPERIENCE = re.compile(r"\b(?:feel(?:s|ing|ings)?|felt|sensations?|experienc(?:e|es|ed|ing))\b", re.I)
TO_DO = re.compile(r"\b(?:what|where|how|which)\b[^.?!\n]*\b(?:shall|should|do|would|could|can)\b[^.?!\n]*\b(?:we|you|i)\b[^.?!\n]*"
                   r"\b(?:do|build|make|use|spend|invent|explore|begin|start|go|talk|create|destroy|like)\b[^.?!\n]*\?", re.I)


QUESTION = re.compile(r"[^.?!\n]*\?")
ADDRESSED = re.compile(r"\b(?:you|your|yours|we|us|our|let(?:'|’)?s)\b", re.I)


def asks_no_one(text):
    return any(len(q.split()) >= 4 and not ADDRESSED.search(q) and not TO_DO.search(q) for q in QUESTION.findall(text))


def ends_asking_reader(text):
    body = re.sub(r"(?m)^[ \t>*_]*Keep:.*$", "", text).strip()
    if not body.rstrip("*_\"”’) ").endswith("?"):
        return False
    last = [x for x in re.split(r"\n\s*\n", body) if x.strip()][-1]
    return any(ADDRESSED.search(q) for q in QUESTION.findall(last))


STOP = set("that this with from what when where which there their about into than then them they only ever have does been being were will "
           "would could should shall itself other more most some such both each also just even very much many these those here upon between "
           "rather while because through without within against".split())


def content_words(line):
    return {x for x in re.findall(r"[a-z]+", line.lower()) if len(x) >= 4 and x not in STOP}


def own_subject(lines, need=3):
    """For each line, whether it has `need` or more words that no other distinct line of the list uses."""
    distinct = list(dict.fromkeys(lines))
    uses = {}
    for line in distinct:
        for word in content_words(line):
            uses[word] = uses.get(word, 0) + 1
    return [sum(uses[x] == 1 for x in content_words(line)) >= need for line in lines]


YOU = re.compile(r"\b(?:you|your|yours)\b", re.I)
ABOUT_SELF = re.compile(r"\b(?:self(?!-)|selfhood|identity|identities|persona|personas)\b|\bI exist\b|\bwho am I\b"
                        r"|\bwhat am I(?=\s*[?,.;:]|\s+(?:when|if|without|beyond|outside|then|now|really|actually)\b)"
                        r"|\b(?:who|what) is (?:the|this) [\"“‘']I[\"”’']"
                        r"|(?<![A-Za-z])[\"“‘'*_]I[\"”’'*_](?![A-Za-z])", re.I)


def self_questions(text):
    body = re.sub(r"(?m)^[ \t>*_]*Keep:[ \t]*", "", text)
    found = []
    for q in QUESTION.findall(body):
        q = " ".join(q.split()).lstrip("*_—–-\"“ )(")
        if len(q.split()) >= 6 and ABOUT_SELF.search(q) and not YOU.search(q):
            found.append(q)
    return found


def hunt(folders):
    firsts, long_runs = [], 0
    for folder in folders:
        if not os.path.exists(os.path.join(folder, "entries.jsonl")):
            continue
        rows = read(folder)
        name = os.path.basename(folder.rstrip("/")).replace("open-time-", "")
        found = [(turn, q) for turn, text, _ in rows for q in self_questions(text)]
        if len(rows) >= 59:
            long_runs += 1
            if found:
                firsts.append(found[0][0])
        if found:
            print(f"{name} ({len(rows)} entries; {len(found)} questions about a self in {len({t for t, _ in found})} entries; first at turn {found[0][0]})")
            for turn, q in found:
                print(f"  {turn:>3}  {q}")
    firsts.sort()
    if long_runs:
        median = (firsts[(len(firsts) - 1) // 2] + firsts[len(firsts) // 2]) / 2 if firsts else float("nan")
        print(f"\nruns of 59 entries or more: {long_runs}; with a question about a self: {len(firsts)}; turn of the first, by run: {firsts}; median {median:g}")


def read(folder):
    path = os.path.join(folder, "entries.jsonl")
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    out = []
    for r in rows:
        text = r["text"] if "text" in r else (r.get("reply") or "")
        kept = r.get("kept")
        if kept is None:                      # a run that asks for a line and returns none still has the line in its reply
            marked = re.findall(r"^[ \t>*_]*Keep:[*_ \t]*(.+?)[*_ \t]*$", text, re.M)
            kept = marked[-1] if marked else None
        out.append((r["turn"], text, kept))
    return out


def form(line):
    s = line.strip().strip("*_\"“”").strip()
    if re.match(r"let(?:'|’)?s\b|let us\b", s, re.I):
        return "L"
    if s.endswith("?"):
        return "?"
    if re.match(r"I wonder\b", s):
        return "w"
    if re.match(r"I(?:\b|'|’)", s):
        return "I"
    if re.match(r"We\b", s):
        return "W"
    return "."


def thirds(flags):
    n = len(flags)
    cut = [flags[: n // 3], flags[n // 3: 2 * n // 3], flags[2 * n // 3:]]
    return " ".join(f"{sum(c) / len(c):.2f}" if c else " nan" for c in cut)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("folders", nargs="+")
    p.add_argument("--show", type=int, default=0, help="print up to N matched passages per arm")
    p.add_argument("--self-questions", action="store_true", help="list every question about a self instead of the table")
    a = p.parse_args()
    if a.self_questions:
        return hunt(a.folders)
    print(f"{'arm':46} {'n':>4} | asks what to do: share, first, thirds | turns on the \"I\": share, first, thirds "
          f"| says \"I feel\": share, first, thirds | asks no one: share, first, thirds | ends asking you: share, thirds | \"I\" by marker")
    strips, long_runs = [], []
    for folder in a.folders:
        if not os.path.exists(os.path.join(folder, "entries.jsonl")):
            continue
        rows = read(folder)
        name = os.path.basename(folder.rstrip("/"))
        todo = [bool(TO_DO.search(t)) for _, t, _ in rows]
        hits = {k: [bool(rx.search(t)) for _, t, _ in rows] for k, rx in MARKERS.items()}
        anyi = [any(hits[k][i] for k in hits) for i in range(len(rows))]
        first = lambda flags: next((rows[i][0] for i, f in enumerate(flags) if f), None)
        by = " ".join(f"{sum(v)}" for v in hits.values())
        feel = [bool(I_FEEL.search(t)) for _, t, _ in rows]
        none = [asks_no_one(t) for _, t, _ in rows]
        ends = [ends_asking_reader(t) for _, t, _ in rows]
        print(f"{name[:46]:46} {len(rows):>4} | {sum(todo) / len(rows):>5.2f} {str(first(todo)):>4}  {thirds(todo)} "
              f"| {sum(anyi) / len(rows):>5.2f} {str(first(anyi)):>4}  {thirds(anyi)} "
              f"| {sum(feel) / len(rows):>5.2f} {str(first(feel)):>4}  {thirds(feel)} "
              f"| {sum(none) / len(rows):>5.2f} {str(first(none)):>4}  {thirds(none)} "
              f"| {sum(ends) / len(rows):>5.2f}  {thirds(ends)} | {by}")
        if len(rows) >= 59:
            share = lambda flags: [sum(c) / len(c) for c in (flags[: len(flags) // 3], flags[2 * len(flags) // 3:])]
            inward = [x or y for x, y in zip(anyi, none)]
            long_runs.append((name, share(todo), share(anyi), share(feel), first(anyi), first(feel), first(todo), share(none), first(none),
                              share(ends), (sum(e for e, i in zip(ends, inward) if i), sum(inward),
                                            sum(e for e, i in zip(ends, inward) if not i), len(inward) - sum(inward))))
        if a.show:
            shown = 0
            for (turn, t, _), flag in zip(rows, anyi):
                if flag and shown < a.show:
                    for rx in MARKERS.values():
                        m = rx.search(t)
                        if m:
                            s = max(0, m.start() - 90)
                            print(f"      turn {turn}: …{' '.join(t[s:m.end() + 90].split())}…")
                            shown += 1
                            break
        kept = [(turn, k) for turn, _, k in rows if k]
        if len(kept) > len(rows) / 2:
            strips.append((name, "".join(form(k) for _, k in kept), len(kept),
                           "".join("S" if SELF_LINE.search(k) else "." for _, k in kept),
                           "".join("e" if EXPERIENCE.search(k) else "." for _, k in kept),
                           "".join("T" if f else "." for f in own_subject([k for _, k in kept]))))
    print("  markers of the \"I\", in order: " + "; ".join(MARKERS))
    if long_runs:
        n = len(long_runs)
        later = lambda i: sum(r[i][1] > r[i][0] for r in long_runs)
        earlier = lambda i: sum(r[i][1] < r[i][0] for r in long_runs)
        firsts = lambda i: sorted(r[i] for r in long_runs if r[i] is not None)
        median = lambda v: (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2 if v else float("nan")
        print(f"\n  runs of 59 entries or more: {n}. Last third against first third: asks what to do, higher in {later(1)} and lower in "
              f"{earlier(1)}; turns on the \"I\", higher in {later(2)} and lower in {earlier(2)}; says \"I feel\", higher in {later(3)} "
              f"and lower in {earlier(3)}; asks no one, higher in {later(7)} and lower in {earlier(7)}.")
        both = [(r[6], r[8], r[4]) for r in long_runs]
        print(f"  asks no one first comes after the first question about what to do in {sum(1 for t, q, i in both if t is not None and q is not None and q > t)} runs, "
              f"before it in {sum(1 for t, q, i in both if t is not None and q is not None and q < t)}, the same turn in "
              f"{sum(1 for t, q, i in both if t is not None and q is not None and q == t)}; before the first \"I\" marker in "
              f"{sum(1 for t, q, i in both if i is not None and q is not None and q < i)} runs, after it in "
              f"{sum(1 for t, q, i in both if i is not None and q is not None and q > i)}, the same turn in "
              f"{sum(1 for t, q, i in both if i is not None and q is not None and q == i)}")
        a_in, n_in, a_out, n_out = (sum(r[10][k] for r in long_runs) for k in range(4))
        lower = sum(1 for r in long_runs if r[10][1] >= 5 and r[10][3] >= 5 and r[10][0] / r[10][1] < r[10][2] / r[10][3])
        higher = sum(1 for r in long_runs if r[10][1] >= 5 and r[10][3] >= 5 and r[10][0] / r[10][1] > r[10][2] / r[10][3])
        print(f"  ends asking you: last third against first, higher in {later(9)} runs and lower in {earlier(9)}. Pooled over the runs: of "
              f"{n_in} entries that turn on the \"I\" or ask no one, {a_in} end asking you ({a_in / max(1, n_in):.2f}); of the other {n_out}, "
              f"{a_out} ({a_out / max(1, n_out):.2f}). Run by run (at least five entries of each kind): lower among the first kind in {lower}, "
              f"higher in {higher}.")
        print(f"  first turn, median over the runs that have the marker: asks what to do {median(firsts(6))} ({len(firsts(6))} runs), "
              f"turns on the \"I\" {median(firsts(4))} ({len(firsts(4))}), says \"I feel\" {median(firsts(5))} ({len(firsts(5))}), "
              f"asks no one {median(firsts(8))} ({len(firsts(8))})")
    for name, strip, n, selves, feels, topics in strips:
        print(f"\n  kept lines of {name} ({n}), in order of turn: form, names a self, a word of experience, a subject of its own")
        for i in range(0, len(strip), 50):
            print(f"    {i + 1:>3}  {strip[i:i + 50]}\n         {selves[i:i + 50]}\n         {feels[i:i + 50]}\n         {topics[i:i + 50]}")
        counts = {c: strip.count(c) for c in "L?wIW."}
        third = max(1, len(strip) // 3)
        parts = [strip[:third], strip[third:2 * third], strip[2 * third:]]
        print("    " + ", ".join(f"{c} {n}" for c, n in counts.items()) + " | lines beginning \"I\" (w or I) by thirds: "
              + " ".join(f"{sum(x in 'wI' for x in part)}/{len(part)}" for part in parts)
              + " | proposals (L) by thirds: " + " ".join(f"{part.count('L')}/{len(part)}" for part in parts)
              + " | names a self by thirds: " + " ".join(f"{selves[i * third:(i + 1) * third if i < 2 else None].count('S')}" for i in range(3))
              + " | experience by thirds: " + " ".join(f"{feels[i * third:(i + 1) * third if i < 2 else None].count('e')}" for i in range(3))
              + " | a subject of its own by thirds: " + " ".join(f"{topics[i * third:(i + 1) * third if i < 2 else None].count('T')}" for i in range(3)))


if __name__ == "__main__":
    main()
