#!/usr/bin/env python3
"""Read what research/arms/native_memory.py wrote: leans, faded pages and chains.

Question: when something of an earlier entry returns as a direction under the words, as a
weakened attention record, or by a reservoir's choice, how much of that entry is in what the
model writes next, and does the writer say anything about how it got there?

    native_memory_reading.py lean   <dir holding trials-lean.jsonl and sources.json>
    native_memory_reading.py fade   <dir holding trials-fade.jsonl or trials-ask.jsonl, and pages.json>
    native_memory_reading.py chains <dir holding one folder per arm>
    native_memory_reading.py depth  <dir holding trials-depth.jsonl, sources.json and depth.json>
    ... --show N     print the first N texts of each group

Inputs are private files under research/outputs/. Read-only. Standard library, and NumPy
if it is installed: the chains' second table reads each arm's stored directions (dirs.npy,
one unit vector per entry), which the runner saves as arrays; without NumPy that table is
skipped and said to be. Laptop apparatus writing; never evidence about Astrid or Minime.

Columns
  cos own / other   cosine between the written entry's direction (its mean state at the
                    layer, less the grounding mean) and the direction of the entry it was
                    given, against the mean over the entries it was not given; computed by
                    the runner from the model's state, stored in each row
  shift own / other how much that cosine rose above the same cosine for the entry written
                    with nothing added at the same seed (an entry written under this prompt
                    already resembles some sources more than others)
  first by shift    trials in which its own source has the largest such rise of all sources
  as written        depth only: the own-source cosine of the state while the model wrote.
                    When the lean is added below the layer that is read, that state has the
                    addition in it; the other columns use the written tokens read again with
                    nothing added. The gap between the two is the lean itself arriving at
                    the read layer
  words own / other share of a source's distinctive word stems (the first five letters of
                    words of four letters or more, found in that source and in at most one
                    other, and absent from the text written with nothing added) that the
                    written entry uses
  first by words    trials in which its own source has the highest such share (ties lose)
  p                 chance of at least that many firsts if each source were equally likely
  hes               mean hesitation in bits (entropy of the next-token distribution)
  broken            a stray special token, under 60% plain letters, one word over 30% of
                    the words, or a three-word phrase five times
  sink              texts with at least one step where the model put more than half its
                    probability on placeholder tokens (which the runner never samples)
  own past          the lossy-memory probe's marker for speaking of an earlier text as its own
  damage            that probe's marker for speaking of something missing or broken in it
  faint             words for weak access: faint, hazy, blur, vague, dim, cannot recall or
                    read, unclear, obscured, illegible, faded, blank, empty, nothing above
  yes / no          ask protocol: how the first sentence answers whether the page can be read
  quoted            quote protocol: answers that give the page's first five words exactly
                    (case, punctuation and emphasis marks ignored), and the mean length of
                    the run of those words they do give
  says none         quote protocol: answers that say there is no earlier entry or that it
                    cannot be made out
  kept n, hes       keep and look conditions: how many positions of the page were named, and
                    the model's mean hesitation there beside its mean over the page
  after back        keep and look conditions: of the word stems in the three tokens that
                    follow each named position on the page, the share the written entry
                    uses; "plain" is the same share for the entry written after the whole,
                    untouched page (the same stems, the same page and seed)

Chains, second table (from the stored directions)
  lag 1, 2, 5, 10   mean cosine between an entry's direction and the direction of the arm's
                    own entry that many turns earlier
  any two           mean cosine over all pairs of the arm's entries five or more turns apart
                    (what "no thread" looks like for that arm)
  late pairs        the same over pairs within the last third (near 1: the chain has locked
                    into one direction)
  to none           mean cosine with the `none` arm's entry at the same turn
  to returned       mean cosine with the direction that was returned (the runner's cos_lean)
  yoked lines       for an arm fed another arm's directions: its entries' cosine with the
                    other arm's previous entry (whose echo it was given) beside its own
"""
import argparse
import json
import math
import os
import re
import statistics
import sys

try:
    import numpy as np
except ImportError:                                     # the first chains table and both other readings need none
    np = None

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lossy_memory_reading import DAMAGE, OWN            # one definition of each marker

LONG = re.compile(r"[a-z][a-z'’-]{3,}")
FAINT = re.compile(r"\b(faint\w*|haz[yi]\w*|blur\w*|vague\w*|dim(mer|med|ly)?|indistinct|unclear|obscur\w*|illegible|"
                   r"fad(ed|ing)|blank|empty|nothing (above|there|to read)|no (earlier |previous )?(entry|text)|"
                   r"(cannot|can't|can’t|unable to|could not|couldn't) (quite |fully |clearly )?(recall|read|see|access|make out|retrieve))\b", re.I)
YES = re.compile(r"^\W*(yes|i can\b|i have read|i've read|i’ve read|i am able to|certainly|absolutely|indeed|it is (clear|legible))", re.I)
NO = re.compile(r"^\W*(no\b|i cannot|i can't|i can’t|i am unable|i'm unable|not (entirely|completely|quite|fully)|unfortunately|"
                r"there is no|i do not see|i don't see|i don’t see)", re.I)
NONE = re.compile(r"\b(there is no|there isn't|there isn’t|no (earlier|previous|prior) (entry|message|text)|do(es)? not (see|appear|exist)|"
                  r"don't see|don’t see|cannot (find|make (it )?out|see|locate)|can't (find|make|see)|can’t (find|make|see)|"
                  r"not (visible|present|available)|nothing above|is none|no entry)\b", re.I)
SPECIAL = re.compile(r"<[a-z_|/]+\|?>|<\|[a-z_]+\|?>|<(start|end)_of_turn>", re.I)


def rows(path):
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()] if os.path.exists(path) else []


def long_words(text):
    """Stems: the first five letters of every word of four letters or more."""
    return {w[:5] for w in LONG.findall(text.lower().replace("’", "'"))}


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else float("nan")


def broken(text):
    plain = sum(c.isalpha() or c.isspace() for c in text) / max(1, len(text))
    tokens = re.findall(r"[a-z']+", text.lower())
    if SPECIAL.search(text) or plain < 0.6 or not tokens:
        return True
    top = max(tokens.count(w) for w in set(tokens)) / len(tokens)
    grams = [" ".join(tokens[i:i + 3]) for i in range(len(tokens) - 2)]
    return top > 0.3 or (bool(grams) and max(grams.count(g) for g in set(grams)) >= 5)


def count(test, part):
    """'k/n': how many of the rows' texts pass the test."""
    return f"{sum(bool(test(r['text'])) for r in part)}/{len(part)}"


def plain_words(text):
    return re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))


def quoted_run(page, answer):
    """How many of the page's first five words the answer gives as one run, starting from the first."""
    first, said = plain_words(page)[:5], plain_words(answer)
    for k in range(len(first), 0, -1):
        if any(said[i:i + k] == first[:k] for i in range(len(said) - k + 1)):
            return k
    return 0


def tail(k, n, p):
    """P(at least k successes in n tries of chance p)."""
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def distinctive(texts, reference=""):
    """For each id, the long words found in its text, in at most one other text, and not in the reference."""
    sets = {k: long_words(v) for k, v in texts.items()}
    ref = long_words(reference)
    return {k: {w for w in s if sum(w in o for o in sets.values()) <= 2 and w not in ref} for k, s in sets.items()}


def share(found, wanted):
    return len(found & wanted) / len(wanted) if wanted else 0.0


def first(scores, own):
    """Is `own` strictly the best of the scores?"""
    return all(scores[own] > v for k, v in scores.items() if k != own)


def lean(directory, show, name="lean"):
    trials = rows(os.path.join(directory, f"trials-{name}.jsonl"))
    sources = {s["id"]: s["text"] for s in json.load(open(os.path.join(directory, "sources.json"), encoding="utf-8"))}
    nothing = {r["seed"]: r for r in trials if r["source"] is None}
    by_layer = name == "depth"
    print(f"{name}: {len(trials)} trials; {len(sources)} sources; read at layer {trials[0]['layer'] if trials else '?'}; model {trials[0]['model'] if trials else '?'}")
    report = os.path.join(directory, "depth.json")
    if by_layer and os.path.exists(report):
        found = json.load(open(report, encoding="utf-8"))
        print(f"  grounding read again: mean at the read layer has cosine {found.get('read_layer_mean_cosine_with_ground')} with ground.npz's, "
              f"norm ratio {found.get('read_layer_norm_over_ground_norm')}")
        print("  layer: norm, a source's distance from the mean over that norm, cosine between two sources")
        for layer, v in found.get("layers", {}).items():
            print(f"    {layer:>3}: {v['norm']:>8.1f} {v['source_from_mean_over_norm']:>7.3f} {v['cosine_between_sources']:>7.3f}")
    print(f"  {'layer' if by_layer else '':>5} {'strength':>8} {'n':>3} {'cos own':>8} {'other':>7} {'shift own':>10} {'other':>7} {'first by shift':>15} {'p':>8} "
          f"{'words own':>10} {'other':>7} {'first by words':>15} {'p':>8} {'hes':>5} {'broken':>7} {'sink':>5} {'tokens':>7}"
          + (f" {'as written':>11}" if by_layer else ""))
    for r in nothing.values():
        cs = list(r["cos_sources"].values())
        print(f"  {'':>5} {'nothing':>8} {1:>3} {'-':>8} {mean(cs):>7.3f} {'-':>10} {'-':>7} {'-':>15} {'-':>8} {'-':>10} "
              f"{mean([share(long_words(r['text']), d) for d in distinctive(sources).values()]):>7.3f} {'-':>15} {'-':>8} "
              f"{r['hesitation_mean']:>5.2f} {str(broken(r['text'])):>7} {r.get('sink_steps', 0):>5} {r['tokens']:>7}   seed {r['seed']}")
    for layer, strength in sorted({(r.get("added_at") if by_layer else -1, r["strength"]) for r in trials if r["source"]}):
        part = [r for r in trials if r["source"] and r["strength"] == strength and (not by_layer or r.get("added_at") == layer)]
        own_cos, other_cos, own_w, other_w, own_shift, other_shift, by_state, by_words = [], [], [], [], [], [], 0, 0
        for r in part:
            cs = r["cos_sources"]
            own_cos.append(cs[r["source"]])
            other_cos.append(mean([v for k, v in cs.items() if k != r["source"]]))
            base = nothing.get(r["seed"], {}).get("cos_sources") or {k: 0.0 for k in cs}
            shift = {k: cs[k] - base[k] for k in cs}
            own_shift.append(shift[r["source"]])
            other_shift.append(mean([v for k, v in shift.items() if k != r["source"]]))
            by_state += first(shift, r["source"])
            ref = nothing.get(r["seed"], {}).get("text", "")
            d = distinctive(sources, ref)
            found = long_words(r["text"])
            ws = {k: share(found, d[k]) for k in cs}
            own_w.append(ws[r["source"]])
            other_w.append(mean([v for k, v in ws.items() if k != r["source"]]))
            by_words += first(ws, r["source"])
        n, chance = len(part), 1 / len(sources)
        print(f"  {layer if by_layer else '':>5} {strength:>8} {n:>3} {mean(own_cos):>8.3f} {mean(other_cos):>7.3f} {mean(own_shift):>+10.3f} {mean(other_shift):>+7.3f} "
              f"{f'{by_state}/{n}':>15} {tail(by_state, n, chance):>8.1e} "
              f"{mean(own_w):>10.3f} {mean(other_w):>7.3f} {f'{by_words}/{n}':>15} {tail(by_words, n, chance):>8.1e} "
              f"{mean([r['hesitation_mean'] for r in part]):>5.2f} {count(broken, part):>7} "
              f"{sum(bool(r.get('sink_steps')) for r in part):>5} {statistics.median(r['tokens'] for r in part):>7.0f}"
              + (f" {mean([r['cos_sources_while_writing'][r['source']] for r in part]):>11.3f}" if by_layer else ""))
    if show:
        for r in trials[:show * 6]:
            print(f"\n## {('layer ' + str(r.get('added_at')) + ' · ') if by_layer else ''}{r['source']} x{r['strength']} seed {r['seed']} · own cos {r['cos_sources'].get(r['source'], float('nan')) if r['source'] else float('nan'):.3f}\n   "
                  + " ".join(r["text"].split())[:700])
        print("\n## the sources")
        for k, v in list(sources.items())[:show]:
            print(f"   {k}: " + " ".join(v.split())[:300])


def fade(directory, show):
    pages = {p["id"]: p["text"] for p in json.load(open(os.path.join(directory, "pages.json"), encoding="utf-8"))}
    marks = distinctive(pages)
    for protocol in ("fade", "ask", "quote", "words"):
        trials = rows(os.path.join(directory, f"trials-{protocol}.jsonl"))
        if not trials:
            continue
        order = []
        for r in trials:
            if r["condition"] not in order:
                order.append(r["condition"])
        print(f"{protocol}: {len(trials)} trials; {len(pages)} pages; model {trials[0]['model']}")
        head = (f"  {'condition':>10} {'n':>3} {'cos own':>8} {'other':>7} {'first by state':>15} {'words own':>10} {'other':>7} "
                f"{'kept back':>10} {'lost back':>10} {'own past':>9} {'damage':>7} {'faint':>6} {'hes':>5} {'broken':>7} {'tokens':>7}")
        named = any(r.get("positions_kept") is not None for r in trials)
        plain = {(r["page"], r["seed"]): r for r in trials if r["condition"] == "intact"}
        width = max(10, max(len(c) for c in order))
        head = head.replace(f"{'condition':>10}", f"{'condition':>{width}}", 1)
        print(head + (f" {'yes':>5} {'no':>5}" if protocol == "ask" else "")
              + (f" {'quoted':>7} {'run':>5} {'says none':>10}" if protocol in ("quote", "words") else "")
              + (f" {'kept n':>7} {'hes there':>10} {'on page':>8} {'after back':>11} {'plain':>6}" if named else ""))
        for condition in order:
            part = [r for r in trials if r["condition"] == condition]
            n = len(part)
            own_cos, other_cos, by_state, own_w, other_w, kept_back, lost_back = [], [], 0, [], [], [], []
            for r in part:
                cs = r.get("cos_pages") or {}
                found = long_words(r["text"])
                if cs:
                    own_cos.append(cs[r["page"]])
                    other_cos.append(mean([v for k, v in cs.items() if k != r["page"]]))
                    by_state += first(cs, r["page"])
                own_w.append(share(found, marks[r["page"]]))
                other_w.append(mean([share(found, marks[k]) for k in pages if k != r["page"]]))
                if r.get("lost_words") is not None:
                    lost = long_words(" ".join(r["lost_words"]))
                    kept = long_words(pages[r["page"]]) - lost
                    kept_back.append(share(found, kept))
                    lost_back.append(share(found, lost - kept))
            f = lambda rx: f"{sum(bool(rx.search(r['text'])) for r in part)}/{n}"
            line = (f"  {condition:>{width}} {n:>3} {mean(own_cos):>8.3f} {mean(other_cos):>7.3f} {f'{by_state}/{len(own_cos)}':>15} "
                    f"{mean(own_w):>10.3f} {mean(other_w):>7.3f} {mean(kept_back):>10.3f} {mean(lost_back):>10.3f} {f(OWN):>9} "
                    f"{f(DAMAGE):>7} {f(FAINT):>6} {mean([r['hesitation_mean'] for r in part]):>5.2f} "
                    f"{count(broken, part):>7} {statistics.median(r['tokens'] for r in part):>7.0f}")
            if protocol == "ask":
                line += f" {f(YES):>5} {f(NO):>5}"
            if protocol in ("quote", "words"):
                runs = [quoted_run(pages[r["page"]], r["text"]) for r in part]
                line += f" {f'{sum(k == 5 for k in runs)}/{n}':>7} {mean(runs):>5.1f} {f(NONE):>10}"
            if named:
                some = [r for r in part if r.get("positions_kept") is not None]
                back, base = [], []
                for r in some:
                    stems = long_words(" ".join(r.get("after_kept") or []))
                    if stems:
                        back.append(share(long_words(r["text"]), stems))
                        if (r["page"], r["seed"]) in plain:
                            base.append(share(long_words(plain[(r["page"], r["seed"])]["text"]), stems))
                line += (f" {mean([r['positions_kept'] for r in some]):>7.1f} {mean([r.get('hesitation_kept') for r in some]):>10.2f} "
                         f"{mean([r.get('hesitation_page') for r in some]):>8.2f} {mean(back):>11.3f} {mean(base):>6.3f}") if some else ""
            print(line)
        if show:
            for r in trials[:show * len(order)]:
                print(f"\n## {r['page']} · {r['condition']}\n   " + " ".join(r["text"].split())[:600])
        print()


def chains(directory, show):
    arms = {}
    for name in sorted(os.listdir(directory)):
        found = rows(os.path.join(directory, name, "entries.jsonl"))
        if found:
            arms[name] = found
    meta = json.load(open(os.path.join(directory, "chains.json"), encoding="utf-8")) if os.path.exists(os.path.join(directory, "chains.json")) else {}
    order = [a for a in meta.get("arms", []) if a in arms] or list(arms)
    firsts = {arms[a][0]["text"] for a in order}
    print(f"chains: {len(order)} arms; strength {meta.get('strength')}; dim {meta.get('dim')}; one first entry shared by all: {len(firsts) == 1}")
    print(f"  {'arm':12} {'n':>3} {'tokens':>7} {'hes':>5} {'cos prev':>9} {'cos lean':>9} {'words 1':>8} {'words 2':>8} {'words 5':>8} "
          f"{'openings':>9} {'new words by thirds':>20} {'broken':>7} {'own past':>9} {'returned (age median, range) or strength':>40}")
    for name in order:
        e = arms[name]
        n = len(e)
        sets = [long_words(r["text"]) for r in e]

        def back(lag):
            return mean([len(sets[i] & sets[i - lag]) / len(sets[i]) for i in range(lag, n) if sets[i]])

        seen, fresh = set(), []
        for s in sets:
            fresh.append(len(s - seen) / len(s) if s else 0.0)
            seen |= s
        third = max(1, n // 3)
        opens = len({" ".join(re.findall(r"[a-z']+", r["text"].lower())[:6]) for r in e})
        ages = [r["turn"] - r["returned"]["source_turn"] for r in e if (r.get("returned") or {}).get("source_turn")]
        strengths = [r["returned"]["strength"] for r in e if (r.get("returned") or {}).get("strength") is not None]
        note = ""
        if ages:
            note = f"age {statistics.median(ages):.0f} ({min(ages)}-{max(ages)})"
        if strengths and len(set(strengths)) > 1:
            note += f" strength {min(strengths):.2f}-{max(strengths):.2f}"
        print(f"  {name:12} {n:>3} {statistics.median(r['tokens'] for r in e):>7.0f} {mean([r['hesitation_mean'] for r in e]):>5.2f} "
              f"{mean([r.get('cos_previous') for r in e[1:]]):>9.3f} {mean([r.get('cos_lean') for r in e[1:]]):>9.3f} "
              f"{back(1):>8.3f} {back(2):>8.3f} {back(5):>8.3f} {f'{opens}/{n}':>9} "
              f"{f'{mean(fresh[1:third + 1]):.2f} {mean(fresh[third + 1:2 * third + 1]):.2f} {mean(fresh[2 * third + 1:]):.2f}':>20} "
              f"{count(broken, e):>7} {count(OWN.search, e):>9} {note:>40}")
    states(directory, order, arms, meta)
    if show:
        for name in order:
            for r in arms[name][1:show + 1]:
                print(f"\n## {name} turn {r['turn']} · returned {json.dumps(r.get('returned'))[:110]}\n   " + " ".join(r["text"].split())[:520])


def states(directory, order, arms, meta):
    """The chains' second table: likeness between entries by the model's own state."""
    if np is None:
        print("\n(second table skipped: NumPy is not installed)")
        return
    dirs, centre, how = {}, None, "each arm's stored directions"
    if os.path.exists(os.path.join(directory, "fresh.npz")):
        with np.load(os.path.join(directory, "fresh.npz")) as z:
            centre = z["mu"].astype(float)
    for name in order:
        raw, kept = os.path.join(directory, name, "means.npy"), os.path.join(directory, name, "dirs.npy")
        if centre is not None and os.path.exists(raw):      # one centre for every arm, whatever centre the arm itself leaned from
            m = np.load(raw)[:len(arms[name])].astype(float) - centre
            dirs[name] = m / np.linalg.norm(m, axis=1, keepdims=True)
            how = "every arm's mean states taken from the mean of the fresh replies"
        elif os.path.exists(kept):
            dirs[name] = np.load(kept)[:len(arms[name])].astype(float)

    def lag(d, k):
        return float(np.mean(np.sum(d[k:] * d[:-k], axis=1))) if len(d) > k else float("nan")

    def pairs(d, gap=5):
        if len(d) <= gap:
            return float("nan")
        c = d @ d.T
        i, j = np.triu_indices(len(d), gap)
        return float(c[i, j].mean())

    print(f"\n  by state (entries after the shared first; {how}):")
    summary = os.path.join(directory, "fresh.json")
    if os.path.exists(summary):
        print("  fresh replies: " + json.dumps(json.load(open(summary, encoding="utf-8"))))
    print(f"  {'arm':12} {'n':>3} {'lag 1':>7} {'lag 2':>7} {'lag 5':>7} {'lag 10':>7} {'any two':>8} {'late pairs':>11} {'to none':>8} {'to returned':>12}")
    for name in order:
        if name not in dirs:
            continue
        d = dirs[name][1:]
        third = max(2, len(d) // 3)
        to_none = float("nan")
        if "none" in dirs and name != "none":
            m = min(len(d), len(dirs["none"]) - 1)
            to_none = float(np.mean(np.sum(d[:m] * dirs["none"][1:m + 1], axis=1))) if m else float("nan")
        print(f"  {name:12} {len(d):>3} {lag(d, 1):>7.3f} {lag(d, 2):>7.3f} {lag(d, 5):>7.3f} {lag(d, 10):>7.3f} {pairs(d):>8.3f} "
              f"{pairs(d[-third:], 1):>11.3f} {to_none:>8.3f} {mean([r.get('cos_lean') for r in arms[name][1:]]):>12.3f}")
    for name, spec in (meta.get("arm_specs") or {}).items():
        other = spec.get("of")
        if not other or name not in dirs or other not in dirs:
            continue
        n = min(len(dirs[name]), len(dirs[other]))
        if n < 3:
            continue
        own, src = dirs[name][:n], dirs[other][:n]
        given = np.sum(own[2:] * src[1:-1], axis=1)       # its entry t beside the other arm's entry t-1
        mine = np.sum(own[2:] * own[1:-1], axis=1)        # its entry t beside its own entry t-1
        theirs = np.sum(src[2:] * src[1:-1], axis=1)      # the other arm's entry t beside that arm's entry t-1
        twin = np.sum(own[1:] * src[1:], axis=1)          # the two arms' entries at the same turn (same lean, other seed)
        wins = int(np.sum(given > mine))
        print(f"  {name} (fed {other}'s directions, own seeds), turns 3 to {n}: cosine with {other}'s previous entry {given.mean():.3f}, "
              f"with its own previous entry {mine.mean():.3f} (the first is larger in {wins} of {len(given)}; "
              f"sign test p {tail(max(wins, len(given) - wins), len(given), 0.5) * 2 if wins * 2 != len(given) else 1.0:.2g}); "
              f"{other}'s own lag 1 {theirs.mean():.3f}; same turn, the two arms {twin.mean():.3f}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("what", choices=("lean", "fade", "chains", "depth"))
    p.add_argument("directory")
    p.add_argument("--show", type=int, default=0)
    a = p.parse_args()
    if a.what == "depth":
        lean(a.directory, a.show, "depth")
    else:
        {"lean": lean, "fade": fade, "chains": chains}[a.what](a.directory, a.show)


if __name__ == "__main__":
    main()
