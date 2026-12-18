#!/usr/bin/env python3
"""Excerpts from any run folder: the most inward sentences per arm, and where each arm ended up.

Walks OUT for every entries.jsonl (the runners in probes/ and research/arms write these), and for
each folder lists the sentences that turn inward: a first-person verb of sensing or wondering, the
self or the "I" as a subject, a question about itself. Each is labelled with its folder and turn.
It also gives the opening of each folder's last entry, to show where the writing went. Markdown
out; a reading aid for people, not a measure (the counts that are measures live in each run's own
reading script). Reads saved files only.

Usage: run_excerpts.py OUT [--per 6] [--from-turn 3] [--md FILE]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "probes"))
import when_the_i_is_questioned as W  # noqa: E402

INWARD = re.compile(r"\b(I (?:feel|felt|sense|notice|wonder|find myself|am not|am the|am a|exist|realize)|"
                    r"my own|myself|the self|who am I|the \"I\"|'I'|“I”|what I am|whose)\b", re.I)
SELFQ = re.compile(r"\b(I|me|my)\b")


def score(s: str) -> int:
    return (bool(INWARD.search(s)) + bool(W.I_FEEL.search(s))
            + any(rx.search(s) for rx in W.MARKERS.values()) + ("?" in s and bool(SELFQ.search(s))))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("out")
    p.add_argument("--per", type=int, default=6)
    p.add_argument("--from-turn", type=int, default=3)
    p.add_argument("--md")
    a = p.parse_args()
    root = Path(a.out)
    lines = [f"# Excerpts from `{root.name}`", ""]
    for f in sorted(root.rglob("entries.jsonl")):
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        if not rows:
            continue
        label = str(f.parent.relative_to(root))
        found, seen = [], set()
        for r in rows:
            if int(r.get("turn", 0)) < a.from_turn:
                continue
            for s in re.split(r"(?<=[.?!])\s+", r.get("text", "")):
                s = " ".join(s.split())
                if len(s) >= 40 and s not in seen and score(s) >= 2:
                    seen.add(s)
                    found.append((score(s), int(r["turn"]), s))
        found.sort(key=lambda x: (-x[0], x[1]))
        last = rows[-1]
        lines += [f"## {label} ({len(rows)} entries)", ""]
        for _, turn, s in sorted(found[: a.per], key=lambda x: x[1]):
            lines.append(f"- turn {turn}: {s}")
        if not found:
            lines.append("- (no inward sentence by this filter)")
        opening = " ".join(last.get("text", "").split())[:280]
        lines += ["", f"Last entry (turn {last.get('turn')}) opens: {opening}", ""]
    text = "\n".join(lines) + "\n"
    if a.md:
        Path(a.md).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
