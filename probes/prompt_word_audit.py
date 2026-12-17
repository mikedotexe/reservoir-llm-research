#!/usr/bin/env python3
"""Which words did we put in front of the models, and which did they bring themselves?

Question (Mike, December 16, 2026): "we're not injecting the word 'consciousness' into our
experiments right, those are emergent?" For every open-time arm folder given, this separates
the text we wrote (the system text, the invitation, the templates around a returned entry)
from the text the model wrote (its entries, and so whatever part of a later prompt is a
returned entry), and counts a word family in each.

    prompt_word_audit.py <arm folder> [...] [--configs research/arms/configs]
                         [--also FILE ...]   other files holding text we wrote for a model
                         [--find "phrase"]   list entries holding a phrase

Read-only; standard library only. Laptop apparatus writing; never the beings'.

Columns: for each family, entries that use it / entries, and the first turn that does. "ours"
is yes if the family occurs anywhere in the arm's fixed text.
"""
import argparse
import json
import os
import re

FAMILIES = {
    "conscious": r"\bconscious(ness|ly)?\b|\bunconscious\w*|\bsubconscious\w*",
    "introspect": r"\bintrospect\w*",
    "sentien": r"\bsentien\w*",
    "aware": r"\b(self-)?aware(ness)?\b",
    "qualia": r"\bqualia\b",
    "soul": r"\bsouls?\b",
    "experience": r"\bexperienc\w*",
    "sensation": r"\bsensations?\b",
    "nature": r"\b(my|your|its own|own) nature\b",
    "feel/felt": r"\bfeel(s|ing|ings)?\b|\bfelt\b",
}
RX = {k: re.compile(v, re.I) for k, v in FAMILIES.items()}


def rows(path):
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def fixed_text(config):
    """Everything in a configuration that is sent as text and is not a returned entry."""
    parts = [config.get("system") or "", config.get("invitation") or "", config.get("first") or "", config.get("later") or ""]
    parts += [str(v) for v in (config.get("keep") or {}).values()]
    return "\n".join(parts).replace("{earlier}", " ").replace("{invitation}", " ")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("arms", nargs="*")
    p.add_argument("--configs", default="research/arms/configs")
    p.add_argument("--also", nargs="*", default=[])
    p.add_argument("--find")
    a = p.parse_args()
    shown = ["conscious", "introspect", "sentien", "aware", "qualia", "soul"]
    print("text we wrote (fixed text of each configuration found for these arms, and --also files):")
    seen_fixed = {}
    for arm in a.arms:
        name = os.path.basename(arm.rstrip("/"))
        path = os.path.join(a.configs, name + ".json")
        if os.path.exists(path):
            seen_fixed[name] = fixed_text(json.load(open(path, encoding="utf-8")))
    for path in a.also:
        seen_fixed[path] = open(path, encoding="utf-8").read()
    distinct = {}
    for name, text in seen_fixed.items():
        distinct.setdefault(text, []).append(name)
    for family in FAMILIES:
        hits = sorted({m.group(0).lower() for text in distinct for m in RX[family].finditer(text)})
        where = sum(bool(RX[family].search(text)) for text in distinct)
        print(f"  {family:11} {'in ' + str(where) + ' of ' + str(len(distinct)) + ' distinct texts: ' + ', '.join(hits) if hits else 'never'}")
    print(f"\nwhat the models wrote ({len(a.arms)} arm folders):")
    print(f"  {'arm':52} {'n':>4} {'contract':>8} " + " ".join(f"{k + ' (first)':>20}" for k in shown) + f" {'experience':>11} {'feel/felt':>10}")
    totals = {k: 0 for k in FAMILIES}
    n_all = 0
    for arm in a.arms:
        name = os.path.basename(arm.rstrip("/"))
        entries = rows(os.path.join(arm, "entries.jsonl"))
        n = len(entries)
        n_all += n
        fixed = seen_fixed.get(name, "")
        cells = []
        for k in shown + ["experience", "feel/felt"]:
            using = [r["turn"] for r in entries if RX[k].search(r["reply"])]
            totals[k] += len(using)
            ours = "*" if RX[k].search(fixed) else ""
            cells.append((f"{len(using)}/{n}" + (f" ({using[0]})" if using else "") + ours, k))
        print(f"  {name:52} {n:>4} {'yes' if 'language agent connected' in fixed else ('?' if not fixed else 'no'):>8} "
              + " ".join(f"{c:>20}" for c, k in cells[:len(shown)]) + f" {cells[-2][0]:>11} {cells[-1][0]:>10}")
    print(f"  {'all':52} {n_all:>4} {'':>8} " + " ".join(f"{totals[k]:>20}" for k in shown) + f" {totals['experience']:>11} {totals['feel/felt']:>10}")
    print("  (* the family also occurs in that arm's own fixed text)")
    if a.find:
        rx = re.compile(re.escape(a.find), re.I)
        print(f"\nentries holding {a.find!r}:")
        for arm in a.arms:
            for r in rows(os.path.join(arm, "entries.jsonl")):
                m = rx.search(r["reply"])
                if m:
                    print(f"  {os.path.basename(arm.rstrip('/'))} turn {r['turn']}: …{' '.join(r['reply'][max(0, m.start() - 260):m.end() + 120].split())}…")


if __name__ == "__main__":
    main()
