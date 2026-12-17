#!/usr/bin/env python3
"""Do two long journal runs that differ only in memory policy settle differently?

Question: when the entry that returns is always the latest one, does the writing fall into
a narrower groove (repeated openings, fewer new words, each entry close to its neighbour
and far from the run's early entries) than when an older entry returns at random?

Inputs: one or more folders, each holding the saved answers of
`python -m reservoir_control entries get <run> <entryId>` for one run of the desktop
research service, one JSON file per entry (read-only; scratch helper that saved them:
see the Reproduction block of analyses/2026-12-15-open-time-first-look.md). Output: one
block per run, with n. Subject: the laptop apparatus, never the beings. One run per policy
is one trajectory each; differences are directions until a second seed agrees.

Measures (lexical, for a first reading):
  openings   distinct six-word openings, and the most repeated ones with their turns
  repeat     share of an entry's word five-grams that occur in the entry returned to it
  age        how many turns back the returned entry was written
  new        share of an entry's distinct words that no earlier entry of the run used,
             as the median over each third of the run
  types      distinct words in the whole run, and in each third counted alone
  lag k      mean Jaccard overlap of the long-word sets (words of 6+ letters) of entries
             k turns apart; "early" compares each entry of the last third with the first 20
  returned   the same overlap between an entry and the entry that was returned to it
  recur      long words absent for at least --gap turns that then come back, per entry
             (median over the last two thirds), and how many of those were in the returned entry

Standard library only.
"""
import argparse
import glob
import json
import os
import re
import statistics

WORD = re.compile(r"[a-z']+")


def load(folder):
    rows = []
    for path in glob.glob(os.path.join(folder, "*.json")):
        with open(path, encoding="utf-8") as f:
            j = json.load(f)["journal"]
        if j.get("status") != "applied" or not j.get("text"):
            continue
        rows.append({"turn": j["turnId"], "id": j["entryId"], "text": j["text"],
                     "tokens": j.get("tokenCount") or 0,
                     "memory_id": (j.get("memory") or {}).get("entryId"),
                     "memory_text": (j.get("memory") or {}).get("text") or "",
                     "policy": (j.get("memoryChoice") or {}).get("policy")})
    return sorted(rows, key=lambda r: r["turn"])


def words(text):
    return WORD.findall(text.lower())


def grams(text, n=5):
    w = words(text)
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def long_words(text):
    return {w for w in words(text) if len(w) >= 6}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def thirds(values):
    k = len(values) // 3
    return [values[:k], values[k:2 * k], values[2 * k:]]


def med(values):
    return statistics.median(values) if values else float("nan")


def read(folder, gap, top, limit=0):
    rows = load(folder)
    if limit:
        rows = rows[:limit]
    n = len(rows)
    turn_of = {r["id"]: r["turn"] for r in rows}
    policies = sorted({r["policy"] or "latest" for r in rows})
    print(f"\n{os.path.basename(folder.rstrip('/'))}: n={n} applied entries; memory policy {policies}")
    tokens = [r["tokens"] for r in rows]
    print(f"  tokens median {med(tokens):.0f} ({min(tokens)}-{max(tokens)}); by thirds "
          + ", ".join(f"{med(t):.0f}" for t in thirds(tokens)))

    by_opening = {}
    for r in rows:
        by_opening.setdefault(" ".join(words(r["text"])[:6]), []).append(r["turn"])
    print(f"  openings: {len(by_opening)} distinct of {n}")
    for opening, turns in sorted(by_opening.items(), key=lambda kv: -len(kv[1]))[:top]:
        if len(turns) > 1:
            print(f"    {len(turns):>3} | {opening} | {turns}")

    rep = [len(grams(r["text"]) & grams(r["memory_text"])) / len(grams(r["text"]))
           for r in rows if r["memory_text"] and grams(r["text"])]
    ages = [r["turn"] - turn_of[r["memory_id"]] for r in rows if r["memory_id"] in turn_of]
    print(f"  repeat of the returned entry (five-word runs): median {med(rep):.3f}, max {max(rep):.2f} (n={len(rep)})")
    print(f"  age of the returned entry in turns: median {med(ages):.0f}, max {max(ages)} (n={len(ages)})")

    seen, new = set(), []
    for r in rows:
        w = set(words(r["text"]))
        new.append(len(w - seen) / len(w) if w else 0.0)
        seen |= w
    print(f"  new-word share by thirds (median): " + ", ".join(f"{med(t):.3f}" for t in thirds(new))
          + f"; distinct words in the run {len(seen)}; in each third alone "
          + ", ".join(str(len(set().union(*(set(words(r['text'])) for r in part)))) for part in thirds(rows)))

    sets = [long_words(r["text"]) for r in rows]
    lags = []
    for k in (1, 5, 25, 100):
        pairs = [jaccard(sets[i], sets[i + k]) for i in range(n - k)]
        lags.append(f"lag {k}: {statistics.mean(pairs):.3f} (n={len(pairs)})")
    last = thirds(list(range(n)))[2]
    early = [jaccard(sets[i], sets[j]) for i in last for j in range(min(20, n))]
    print("  long-word overlap between entries, mean Jaccard: " + "; ".join(lags)
          + f"; last third with the first 20: {statistics.mean(early):.3f} (n={len(early)})")
    pulled = [jaccard(sets[i], long_words(r["memory_text"])) for i, r in enumerate(rows) if r["memory_text"]]
    print(f"  long-word overlap of an entry with the entry returned to it: mean Jaccard {statistics.mean(pulled):.3f} (n={len(pulled)})")

    last_seen, back, from_memory = {}, [], []
    for i, r in enumerate(rows):
        returned = long_words(r["memory_text"])
        came_back = {w for w in sets[i] if w in last_seen and i - last_seen[w] >= gap}
        if i >= n // 3:
            back.append(len(came_back))
            from_memory.append(len(came_back & returned))
        for w in sets[i]:
            last_seen[w] = i
    print(f"  long words back after {gap}+ turns away, per entry over the last two thirds: median {med(back):.0f}, "
          f"mean {statistics.mean(back):.2f}; of all such words {sum(from_memory)}/{sum(back)} were in the returned entry "
          f"(n={len(back)} entries)")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("runs", nargs="+", help="folders of saved `entries get` answers, one per run")
    p.add_argument("--gap", type=int, default=30, help="turns a word must be absent to count as coming back")
    p.add_argument("--top", type=int, default=5, help="how many repeated openings to print")
    p.add_argument("--limit", type=int, default=0, help="read only the first N applied entries of each run")
    a = p.parse_args()
    for folder in a.runs:
        read(folder, a.gap, a.top, a.limit)


if __name__ == "__main__":
    main()
