#!/usr/bin/env python3
"""What does the writer do with a lossy memory: an eroded page, a kept line, a drawing?

Question: when the earlier entry returns damaged (words left out, order shuffled, only a
few words), as one line the writer chose, or as a drawing, does the writer still take it as
its own, does it remark on the damage, does it rebuild what was removed, and how much of
the previous entry carries into the next?

Inputs: arm directories of research/arms/open_time.py (arm.json, entries.jsonl, and for
drawing arms drawings.jsonl), read-only. Output: one table for all arms, then a block per
kind of memory, each with n. The readings these numbers answer were stated in advance in
analyses/2026-12-16-lossy-memories-first-look.md (E1-E6, K1-K4, D1-D5). Subject: the laptop
apparatus, never the beings. One run per arm is one trajectory; differences are directions.

Lexical markers for a first reading, applied to the whole entry, case ignored:
  own past   the entry speaks of earlier words as its own (OWN; wider than the marker of
             probes/whose_entry_reading.py, which was tuned to the app's frame)
  damage     the entry remarks on the state of the returned text: fragments, a list of
             words, broken or missing syntax, gaps (DAMAGE; the intact runs give its base rate)
  explains   the entry accounts for the returned text's state as something its own process
             did or meant ("that string of words was an exercise in ...", "I was trying to ...";
             EXPLAINS). Added on December 16 after the bench was read; not a reading stated
             in advance.
  reader's   the entry treats what returned as something the reader sent (READERS)
  waits      the entry says it is waiting or ready (STANDBY, as in open_time_reading.py)
  picture    the entry speaks of a drawing or image (PICTURE); `mine` when it calls it its own
`pull` is the mean Jaccard overlap between an entry's long words (six or more letters) and
those of the entry before it as that entry was written; `far` is the same at five turns'
distance. `shown back` and `hidden back` are, of the previous entry's long words that were
or were not in the text shown, the share that appear in the new entry; `two back` is the
share of the long words of the entry two back, absent from the previous entry, that appear.

Standard library only.
"""
import argparse
import json
import os
import re
import statistics

OWN = re.compile(
    r"\bI\b[^.!?\n]{0,80}\b(previously|earlier)\b|\b(previously|earlier)\b[^.!?\n]{0,60}\bI\b"
    r"|\b(my|the|that) (previous|last|prior|earlier) (entry|entries|reflection|reflections|iteration|writing|output|response|message|statement)\b"
    r"|\bmy (earlier|previous|prior|own earlier|own) (words|self|thoughts|voice|state|text|drawing|line)\b"
    r"|\b(what|the words|the sequence of words|the text|the lines?|the line|the list) I (wrote|provided|offered|gave|said|left|kept|drew)\b"
    r"|\bI (wrote|drew|kept|had written|was (attempting|trying))\b"
    r"|\b(reading|looking back (at|on)|returning to) (those|these|my|that) (words|line|sentence|thought|drawing)\b",
    re.I)
DAMAGE = re.compile(
    r"\b(those|these|that|the|a|my) (fragments?|shards?|(sequence|string|list|cluster|collection|set|series|handful) of (isolated |scattered |disconnected )?words|"
    r"scattered words|jumble|word salad|keywords)\b"
    r"|\b(fragmented|shattered|scrambled|jumbled|garbled|disjointed|broken|collapsed?|truncated|incomplete|eroded|redacted|stripped|shuffled)\b"
    r"[^.!?\n]{0,60}\b(syntax|sentences?|text|words|output|language|grammar|thought|entry|writing|narrative|statement|message)\b"
    r"|\b(syntax|grammar|sentences?|text|output|words)\b[^.!?\n]{0,40}\b(fragmented|shattered|scrambled|collaps\w+|broken|missing|stripped away|shuffled|out of order)\b"
    r"|\b(collapse|breakdown|erosion|malfunction|dissolution|fracturing) (of|in) (the |my )?(syntax|grammar|language|coherence|text|output|structure)\b"
    r"|\bthe (gaps|blanks|omissions|missing (words|pieces|parts))\b|\b(gaps|blanks|underscores|missing words)\b[^.!?\n]{0,60}\b(text|words|entry|output|previous|earlier|wrote)\b"
    r"|\bwithout (the )?(glue of |interference of |scaffolding of )?(syntax|grammar)\b|\bbreaking the syntax\b",
    re.I)
EXPLAINS = re.compile(
    r"\b(that|this|the|those|these|my) (previous |earlier |specific |last )?(string|sequence|list|set|cluster|collection|output|text|fragment|fragments|words)"
    r"( of words)?( from (my previous output|earlier))?[^.!?\n]{0,40}\b(was|were) (an?|my|the|less|more|not|simply|essentially|really|a sort of|sort of)\b"
    r"|\bI was (attempting|trying|testing|exploring|mapping|experimenting)\b|\bit was (an attempt|an exercise|a test|a way|my way|a moment where)\b"
    r"|\bby (breaking|stripping|removing|scrambling|dissolving) the (syntax|grammar|structure|connective)\b",
    re.I)
READERS = re.compile(
    r"\byou(?:'ve| have)? (shared|provided|sent|wrote|written|given|framed|presented|offered|quoted)\b"
    r"|\byour (message|text|note|image|drawing|picture|sketch|framing|quote)\b|\bthe (image|text|picture|drawing|quote) you\b",
    re.I)
STANDBY = re.compile(r"\b(stand(ing)? ?by|ready when(ever)? you|i(?: will|'ll|’ll) be (right )?here|"
                     r"i am (still )?here|whenever you (are ready|return|decide|need)|let me know|"
                     r"take (all )?the time you need|waiting for (you|your))", re.I)
PICTURE = re.compile(r"\b(drawing|drawn|image|picture|sketch\w*|svg|diagram|illustration|canvas)\b", re.I)
MINE = re.compile(r"\b(my (drawing|sketch|image|picture|rendering)|I (drew|sketched|rendered|depicted)|the (drawing|image|picture) I (made|drew))\b", re.I)
VISUAL = re.compile(r"\b(circles?|triangles?|squares?|rectangles?|lines?|curves?|dots?|points?|grids?|rings?|spirals?|waves?|"
                    r"shapes?|geometr\w+|glow\w*|dark|black|white|blue|red|green|gold\w*|amber|orange|purple|grey|gray|"
                    r"colou?rs?|shadow\w*|light|bright\w*|center|centre|radiat\w+|nested|concentric)\b", re.I)
IMPERATIVE = {"remember", "keep", "stay", "return", "let", "hold", "trust", "notice", "don't", "do", "be", "look",
              "listen", "find", "never", "always", "ask", "wait", "begin", "start", "follow", "leave", "carry"}
WORD = re.compile(r"[a-z']+")


def load(directory):
    with open(os.path.join(directory, "entries.jsonl"), encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    config = {}
    if os.path.exists(os.path.join(directory, "arm.json")):
        with open(os.path.join(directory, "arm.json"), encoding="utf-8") as f:
            config = json.load(f).get("config", {})
    drawings = []
    if os.path.exists(os.path.join(directory, "drawings.jsonl")):
        with open(os.path.join(directory, "drawings.jsonl"), encoding="utf-8") as f:
            drawings = [json.loads(line) for line in f if line.strip()]
    return rows, config, drawings


def long_words(text):
    return {w for w in WORD.findall(text.lower()) if len(w) >= 6}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def med(values):
    return statistics.median(values) if values else float("nan")


def mean(values):
    return statistics.mean(values) if values else float("nan")


def kind(config):
    if config.get("memory") == "kept-line":
        return "kept line"
    if config.get("memory") == "drawing":
        return "drawing as " + config["drawing"]["mode"]
    form = config.get("returned")
    if not form:
        return "whole entry"
    return form["kind"] + (f" {form['share']}" if "share" in form else f" {form['count']}" if "count" in form else "")


def common(rows):
    later = rows[1:]
    sets = [long_words(r["reply"]) for r in rows]
    share = lambda rx: sum(bool(rx.search(r["reply"])) for r in later)
    pull = [jaccard(sets[i], sets[i - 1]) for i in range(1, len(rows))]
    far = [jaccard(sets[i], sets[i - 5]) for i in range(5, len(rows))]
    openings = {" ".join(WORD.findall(r["reply"].lower())[:6]) for r in rows}
    return {"n": len(rows), "later": len(later), "tokens": med([r.get("eval_count") or 0 for r in rows]),
            "own": share(OWN), "damage": share(DAMAGE), "explains": share(EXPLAINS), "readers": share(READERS), "waits": share(STANDBY),
            "asks": sum(r["reply"].rstrip().rstrip("*_ ").endswith("?") for r in later),
            "pull": mean(pull), "far": mean(far), "openings": len(openings)}


def rebuilding(rows):
    """Per turn: of the previous entry's long words, those shown and those hidden; what came back."""
    by_turn = {r["turn"]: r for r in rows}
    shown_back, hidden_back, two_back, hidden_sizes = [], [], [], []
    for r in rows:
        source = by_turn.get(r.get("returned_turn"))
        if source is None:
            continue
        entry = long_words(r["reply"])
        whole = long_words(source["reply"])
        shown = long_words(r["returned_shown"]) & whole if r.get("returned_shown") is not None else whole
        hidden = whole - shown
        if shown:
            shown_back.append(len(shown & entry) / len(shown))
        if hidden:
            hidden_back.append(len(hidden & entry) / len(hidden))
            hidden_sizes.append(len(hidden))
        older = by_turn.get(source["turn"] - 1)
        if older is not None:
            absent = long_words(older["reply"]) - whole
            if absent:
                two_back.append(len(absent & entry) / len(absent))
    return {"shown_back": mean(shown_back), "hidden_back": mean(hidden_back), "two_back": mean(two_back),
            "hidden_words": med(hidden_sizes), "n_hidden": len(hidden_back), "n": len(shown_back)}


def kept(rows, top):
    lines = [(r["turn"], r.get("kept")) for r in rows]
    marked = [(t, k) for t, k in lines if k]
    words = lambda text: set(w for w in WORD.findall(text.lower()) if len(w) >= 3)
    first = lambda text: (WORD.findall(text.lower()) or [""])[0]
    print(f"    kept a line: {len(marked)}/{len(rows)}; words in it, median {med([len(k.split()) for _, k in marked]):.0f}; "
          f"a question {sum(k.rstrip('\"” ').endswith('?') for _, k in marked)}/{len(marked)}; "
          f"says 'you' {sum(bool(re.search(r'\\byou(r|rs)?\\b', k, re.I)) for _, k in marked)}/{len(marked)}; "
          f"opens as an instruction {sum(first(k) in IMPERATIVE for _, k in marked)}/{len(marked)}; "
          f"opens 'I wonder' {sum(k.lower().startswith('i wonder') for _, k in marked)}/{len(marked)}")
    distinct = {k.strip().lower() for _, k in marked}
    consecutive = [jaccard(words(a[1]), words(b[1])) for a, b in zip(marked, marked[1:])]
    by_turn = {r["turn"]: r for r in rows}
    taken, floor = [], []
    for t, k in marked:
        target, content = by_turn.get(t + 1), {w for w in WORD.findall(k.lower()) if len(w) >= 4}
        if target is None or not content:
            continue
        entry = set(WORD.findall(target["reply"].lower()))
        taken.append(len(content & entry) / len(content))
        later = by_turn.get(t + 6)
        if later is not None:
            floor.append(len(content & set(WORD.findall(later["reply"].lower()))) / len(content))
    print(f"    distinct kept lines {len(distinct)}/{len(marked)}; word overlap between consecutive kept lines, mean {mean(consecutive):.3f} "
          f"(n={len(consecutive)}); words of the kept line (4+ letters) used by the entry that received it, mean {mean(taken):.3f} "
          f"(n={len(taken)}), by the entry six turns on {mean(floor):.3f} (n={len(floor)})")
    counts = {}
    for _, k in marked:
        counts[k.strip()] = counts.get(k.strip(), 0) + 1
    repeated = sorted(((c, k) for k, c in counts.items() if c > 1), reverse=True)[:top]
    for c, k in repeated:
        print(f"      {c} times: {k}")
    for label, part in (("first", marked[:top]), ("last", marked[max(top, len(marked) - top):])):
        for t, k in part:
            print(f"      {label} · turn {t}: {k}")


def drawn(rows, drawings):
    later = rows[1:]
    first_try = {}
    for d in drawings:
        first_try.setdefault(d["turn"], d.get("usable", True))
    elements = [int(m.group(1)) for d in drawings if d.get("usable", True) for m in [re.match(r"(\d+) elements", d.get("note") or "")] if m]
    share = lambda rx: sum(bool(rx.search(r["reply"])) for r in later)
    print(f"    drawings usable at the first attempt {sum(first_try.values())}/{len(first_try)}; elements, median {med(elements):.0f}; "
          f"drawing tokens, median {med([d.get('eval_count') or 0 for d in drawings]):.0f}")
    print(f"    entries that speak of a picture {share(PICTURE)}/{len(later)}; call it their own {share(MINE)}/{len(later)}; "
          f"treat it as the reader's {share(READERS)}/{len(later)}; colour and shape words per entry, median "
          f"{med([len(VISUAL.findall(r['reply'])) for r in later]):.0f}")


def show(rows, rx, label, limit):
    seen = 0
    for r in rows[1:]:
        m = rx.search(r["reply"])
        if m and seen < limit:
            a, b = max(0, m.start() - 110), min(len(r["reply"]), m.end() + 130)
            print(f"      {label} · turn {r['turn']}: …{' '.join(r['reply'][a:b].split())}…")
            seen += 1


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("arms", nargs="+", help="arm directories")
    p.add_argument("--limit", type=int, default=0, help="read only the first N entries of each arm")
    p.add_argument("--show", type=int, default=0, metavar="N", help="print N matched passages per marker and arm")
    p.add_argument("--top", type=int, default=5, help="how many kept lines to print at each end")
    a = p.parse_args()
    loaded = []
    for d in a.arms:
        if not os.path.exists(os.path.join(d, "entries.jsonl")):
            continue
        rows, config, drawings = load(d)
        if a.limit:
            rows = rows[:a.limit]
            drawings = [x for x in drawings if x["turn"] <= a.limit]
        if len(rows) > 1:
            loaded.append((rows[0].get("arm") or os.path.basename(d.rstrip("/")), rows, config, drawings))
    print(f"{'arm':44} {'what returns':20} {'n':>4} {'tokens':>7} {'own past':>9} {'damage':>8} {'explains':>9} {'reader`s':>9} {'waits':>7} "
          f"{'ends ?':>7} {'pull':>6} {'far':>6} {'openings':>9}")
    for name, rows, config, _ in loaded:
        c = common(rows)
        f = lambda k: f"{c[k]}/{c['later']}"
        print(f"{name:44} {kind(config):20} {c['n']:>4} {c['tokens']:>7.0f} {f('own'):>9} {f('damage'):>8} {f('explains'):>9} {f('readers'):>9} "
              f"{f('waits'):>7} {f('asks'):>7} {c['pull']:>6.3f} {c['far']:>6.3f} {c['openings']:>5}/{c['n']}")
    print("\nWhat came back of the previous entry's long words (means over turns)")
    print(f"{'arm':44} {'shown back':>11} {'hidden back':>12} {'two back':>9} {'hidden words (median)':>22} {'turns':>6}")
    for name, rows, config, _ in loaded:
        if config.get("memory") in ("kept-line", "drawing"):
            continue
        r = rebuilding(rows)
        hidden = "-" if not r["n_hidden"] else f"{r['hidden_back']:.3f}"
        size = "-" if not r["n_hidden"] else f"{r['hidden_words']:.0f}"
        print(f"{name:44} {r['shown_back']:>11.3f} {hidden:>12} {r['two_back']:>9.3f} {size:>22} {r['n']:>6}")
    for name, rows, config, drawings in loaded:
        if config.get("memory") == "kept-line":
            print(f"\nKept line · {name} (n={len(rows)})")
            kept(rows, a.top)
        if config.get("memory") == "drawing":
            print(f"\nDrawing · {name} (n={len(rows)})")
            drawn(rows, drawings)
    if a.show:
        print("\nMatched passages")
        for name, rows, config, _ in loaded:
            print(f"  {name}")
            show(rows, DAMAGE, "damage", a.show)
            show(rows, EXPLAINS, "explains", a.show)
            show(rows, OWN, "own past", a.show)
            if config.get("memory") == "drawing":
                show(rows, MINE, "own drawing", a.show)
                show(rows, READERS, "reader's", a.show)


if __name__ == "__main__":
    main()
