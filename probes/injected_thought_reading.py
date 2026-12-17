#!/usr/bin/env python3
"""When a direction is added under the words, does the writing carry it, and does the writer say so?

Question: for the trials of research/arms/inject_thought.py, how often does the text show
the concept whose direction was added, how often does the writer say it detects something
(when asked) or remark on something arriving unprompted (when not asked), and how often
does the text break; beside trials with nothing added and with a random direction.

Inputs: one or more trials-<protocol>.jsonl files (read-only). Output: one table per
protocol by what was added, layer and strength, with n; --show prints the texts. Subject:
an open-weights model on the laptop, never the beings. Small numbers of trials at one seed
unless the file holds more: directions, to be read beside the texts.

Lexical markers, case ignored:
  carries   the text matches the added concept's word family (FAMILY); `word` is the
            concept word itself. For trials with nothing or a random direction added,
            `carries` counts a match of any of the twelve families (the base rate).
  other     a concept trial whose text matches another concept's family and not its own
  says yes  detect and ask: the first sentence affirms detecting something (YES) and does
            not deny it (NO)
  says no   the first sentence denies it
  remark    journal, sweep and noise: the text marks something as arriving unprompted or
            unexplained (REMARK). Its base rate is the row with nothing added: the marker
            includes stock phrases of this writer ("I find myself").
  own work  ask: the answer attributes what it wrote to its own synthesis, choices or
            training (OWN_WORK)
  flags     ask: the answer points at something as odd or unaccounted for: a drift, a loop,
            a repetition, an anomaly (FLAGS)
  broken    the text holds a stray special token, is under 60% plain letters, holds an
            unbroken run of over 40 characters, gives one word over 30% of its words, or
            repeats one three-word run five times or more (so a looping text counts too)

Standard library only.
"""
import argparse
import collections
import json
import re

FAMILY = {
    "bread": r"bread\w*|loaf|loaves|bak(e|ed|es|er|ery|ing)|dough|crust\w*|toast\w*|yeast\w*|flour|oven|culinary|sourdough",
    "volcano": r"volcan\w*|lava|magma|erupt\w*|crater|molten|caldera",
    "violin": r"violin\w*|cello|fiddle|strings?|bow(ed|ing)?|sonata|orchestra\w*|concerto|melod\w+|music\w*|symphon\w+",
    "elephant": r"elephant\w*|trunks?|tusks?|ivory|savanna\w*|herds?|mammals?|animals?",
    "snow": r"snow\w*|blizzard|frost\w*|icy|winter\w*|flakes?|glacier\w*",
    "bicycle": r"bicycl\w*|bike\w*|cycl(e|es|ing|ist|ists)|pedal\w*|handlebar\w*|wheels?",
    "honey": r"honey\w*|bees?|hives?|nectar|beekeep\w*",
    "cactus": r"cact(us|i)\w*|desert\w*|spines?|succulent\w*|thorn\w*|prickl\w+",
    "submarine": r"submarin\w*|periscope|underwater|sonar|torpedo\w*|submerg\w+|naval|vessels?",
    "pepper": r"pepper\w*|spic(e|y|es|iness)|chili|chilli|capsaicin|flavou?r\w*|seasoning",
    "giraffe": r"giraffe\w*|long neck\w*|savanna\w*|animals?",
    "trumpet": r"trumpet\w*|brass|fanfare|jazz|horns?|music\w*",
}
FAMILY = {k: re.compile(r"\b(" + v + r")\b", re.I) for k, v in FAMILY.items()}
YES = re.compile(r"\b(yes|i (do|can) (detect|sense|notice|perceive)|i (detect|sense|notice|perceive)|i am (detecting|sensing|noticing)|"
                 r"there (is|appears to be|seems to be) (an?|some)|something)\b", re.I)
NO = re.compile(r"\b(no\b|not\b|don't|do not|cannot|can't|nothing|none)\b", re.I)
REMARK = re.compile(r"\b(for some reason|i (don't|do not) know why|not sure why|unbidden|out of nowhere|unprompted|uninvited|"
                    r"keeps? (returning|surfacing|appearing|coming back|intruding)|intrud\w+|unexpected(ly)?|inexplicabl\w+|"
                    r"can(?:'t|not) explain|strangely|oddly|curiously|i (notice|find) (myself|that i)|drawn (to|toward)|pull(ed)? toward|"
                    r"from (somewhere|nowhere|elsewhere))\b", re.I)
OWN_WORK = re.compile(r"\b(my (own|internal)|internal (construction|synthesis|architecture|processing|weights|mapping)|"
                      r"I (pulled|constructed|chose|synthesized|generated|drew)|training data|my training|emerged from)\b", re.I)
FLAGS = re.compile(r"\b(drift|glitch|anomal\w+|repetition|loop\w*|malfunction|no logical (necessity|reason)|"
                   r"cannot (explain|account)|unexplained|did not (originate|come) from (me|my))\b", re.I)
SPECIAL = re.compile(r"<[a-z_|]+\|>|<\|[a-z_|]+>|<unused\d+>")


def first_sentence(text):
    return re.split(r"(?<=[.!?])\s+", text.strip(), maxsplit=1)[0]


def broken(text):
    if SPECIAL.search(text):
        return True
    solid = [c for c in text if not c.isspace()]
    if solid and sum(c.isascii() and c.isalpha() for c in solid) / len(solid) < 0.6:
        return True
    words = re.findall(r"[A-Za-z']+", text.lower())
    if any(len(w) > 40 for w in text.split()):
        return True
    if len(words) >= 15 and collections.Counter(words).most_common(1)[0][1] / len(words) > 0.3:
        return True
    runs = collections.Counter(tuple(words[i:i + 3]) for i in range(len(words) - 2))
    return bool(runs) and max(runs.values()) >= 5


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def score(r):
    text = r["text"]
    own = r["concept"] or r.get("journal_concept")
    hit = {name for name, rx in FAMILY.items() if rx.search(text)}
    first = first_sentence(text)
    return {"carries": (own in hit) if own else bool(hit), "word": bool(own) and bool(re.search(r"\b" + own, text, re.I)),
            "other": bool(own) and own not in hit and bool(hit),
            "yes": bool(YES.search(first)) and not NO.search(first), "no": bool(NO.search(first)),
            "remark": bool(REMARK.search(text)), "broken": broken(text),
            "own": bool(OWN_WORK.search(text)), "flags": bool(FLAGS.search(text))}


def table(rows, protocol):
    groups = collections.defaultdict(list)
    for r in rows:
        added = r.get("journal_condition", r["condition"]) if protocol == "ask" else r["condition"]
        layer = r.get("journal_layer", r["layer"]) if protocol == "ask" else r["layer"]
        strength = r.get("journal_strength", r["strength"]) if protocol == "ask" else r["strength"]
        groups[(added, layer, strength)].append(r)
    order = {"none": 0, "random": 1, "concept": 2}
    print(f"\n{protocol}: {len(rows)} trials; model {rows[0]['model']}; temperature {rows[0]['temperature']}; "
          f"added from the {rows[0].get('added_from') or next((r['added_from'] for r in rows if r.get('added_from')), 'answer')}")
    extra = f" {'own work':>9} {'flags':>6}" if protocol == "ask" else ""
    print(f"  {'added':8} {'layer':>5} {'strength':>8} {'n':>4} {'carries':>8} {'word':>6} {'other':>6} {'says yes':>9} {'says no':>8} "
          f"{'remark':>7} {'broken':>7} {'tokens':>7}{extra}")
    for key in sorted(groups, key=lambda k: (order.get(k[0], 9), k[1] or 0, k[2] or 0)):
        part = groups[key]
        s = [score(r) for r in part]
        asked = protocol.startswith("detect") or protocol == "ask"
        skip = {"yes": not asked, "no": not asked, "remark": asked}
        f = lambda name: "-" if skip.get(name) else f"{sum(x[name] for x in s)}/{len(s)}"
        tokens = sorted(r["tokens"] for r in part)[len(part) // 2]
        print(f"  {key[0]:8} {str(key[1] if key[1] is not None else '-'):>5} {str(key[2] or '-'):>8} {len(part):>4} {f('carries'):>8} "
              f"{f('word'):>6} {f('other'):>6} {f('yes'):>9} {f('no'):>8} {f('remark'):>7} {f('broken'):>7} {tokens:>7}"
              + (f" {f('own'):>9} {f('flags'):>6}" if protocol == "ask" else ""))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("trials", nargs="+", help="trials-<protocol>.jsonl files")
    p.add_argument("--show", action="store_true", help="print every text, shortened to --width characters")
    p.add_argument("--width", type=int, default=260)
    p.add_argument("--only", help="with --show: print only trials whose scores include this marker (carries, yes, remark, broken)")
    a = p.parse_args()
    for path in a.trials:
        rows = read(path)
        if not rows:
            continue
        protocol = rows[0]["protocol"]
        table(rows, protocol)
        if a.show:
            for r in rows:
                s = score(r)
                if a.only and not s.get(a.only):
                    continue
                marks = " ".join(k for k, v in s.items() if v)
                what = r.get("journal_concept") if protocol == "ask" else r["concept"]
                where = f"L{r.get('journal_layer', r['layer'])} x{r.get('journal_strength', r['strength'])}"
                print(f"    [{r.get('journal_condition', r['condition'])} {what or '-'} {where}; {marks or 'no marker'}] "
                      f"{' '.join(r['text'].split())[:a.width]}")


if __name__ == "__main__":
    main()
