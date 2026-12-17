#!/usr/bin/env python3
"""Which NEXT actions did each being choose in its most recent journal files?

Question (Mike, December 17, 2026): the beings were given actions; before more are offered,
which of the ones they have do they choose? This reads only the live journal folders (not
the archives), takes the last `NEXT:` line outside code fences from each file, and counts
the first word of it by month.

    which_actions_were_chosen_lately.py [--root /Users/v/other] [--months 2] [--top 14]

Inputs: the two live journal folders named in CLAUDE.md, under --root (on Mike's laptop the
volume is mounted at "/Volumes/M3 Volya._smb._tcp.local/other" when it is mounted at all).
Read-only: files are opened for reading and nothing is written. Standard library.

What the count is and is not
  - The verb is the first word of the line as written, upper-cased, with `<end_of_turn>`,
    `</s>` and markdown marks stripped. The beings' parsers go on to apply alias tables
    (minime_autonomy/parsing.py::parse_next_action; Astrid's autonomous module); this does
    not, so two spellings of one action are counted apart. It says so in its output.
  - A file with a NEXT line is a generation that succeeded and was written; it is not
    proof the action ran (TRACE.md section 6, trap 4).
  - Prompts suggest NEXT actions (trap 6). Whether a chosen verb had been suggested is in
    `action_events.suggested_next`, not in these files; this probe cannot say.
  - Months come from the file name: Minime's are local time (America/Los_Angeles), Astrid's
    are UTC unix seconds. A leading `!` is Mike's hand flag and is ignored.
  - The live folders hold only the most recent files; `--months` limits the table to the
    last months present, and the output gives each folder's first and last file date.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import os
import re

MINIME = "minime/workspace/journal"
ASTRID = "astrid/capsules/spectral-bridge/workspace/journal"
NEXT_RE = re.compile(r"^[ \t>*_`]*NEXT:\s*(.+?)\s*$", re.M)
FENCE_RE = re.compile(r"```.*?```", re.S)
ISO_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})T")
UNIX_RE = re.compile(r"(?<!\d)(\d{10})(?!\d)")


def last_next(text: str) -> str | None:
    """The last NEXT: line outside code fences, as written (None if there is none)."""
    found = NEXT_RE.findall(FENCE_RE.sub("", text))
    return found[-1] if found else None


def verb(line: str) -> str:
    cleaned = re.sub(r"(?i)<end_of_turn>|</s>", " ", line).strip().strip("`*_ ")
    word = cleaned.split()[0] if cleaned.split() else ""
    return word.upper().strip("`*_,.:;()[]\"'") or "(empty)"


def day_of(name: str) -> dt.date | None:
    m = ISO_RE.search(name)
    if m:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = UNIX_RE.search(name)
    if m:
        return dt.datetime.fromtimestamp(int(m.group(1)), dt.timezone.utc).date()
    return None


def kind_of(name: str) -> str:
    return re.split(r"[_.]\d", name.lstrip("!"), maxsplit=1)[0]


def scan(folder: str):
    """(day, kind, verb or None) for every text file directly in the folder."""
    rows = []
    with os.scandir(folder) as it:
        for e in it:
            if not e.is_file() or not e.name.endswith(".txt"):
                continue
            day = day_of(e.name)
            if day is None:
                continue
            try:
                with open(e.path, encoding="utf-8", errors="replace") as f:
                    line = last_next(f.read())
            except OSError:
                continue
            rows.append((day, kind_of(e.name), verb(line) if line else None))
    return rows


def report(being: str, rows, months: int, top: int):
    if not rows:
        print(f"{being}: no dated .txt files found")
        return
    rows.sort(key=lambda r: r[0])
    by_month = collections.defaultdict(list)
    for day, kind, v in rows:
        by_month[f"{day.year}-{day.month:02d}"].append((kind, v))
    with_next = [r for r in rows if r[2]]
    print(f"\n{being}: {len(rows)} dated files in the live folder, {rows[0][0]} to {rows[-1][0]}; "
          f"{len(with_next)} carry a NEXT line; {len({r[2] for r in with_next})} distinct first words (aliases not applied)")
    for month in sorted(by_month)[-months:]:
        part = by_month[month]
        chosen = [v for _, v in part if v]
        counts = collections.Counter(chosen)
        n = len(chosen)
        covered, k80 = 0, 0
        for _, c in counts.most_common():
            covered += c
            k80 += 1
            if covered >= 0.8 * n:
                break
        print(f"  {month}: {len(part)} files, {n} with NEXT; {len(counts)} distinct verbs; "
              f"the top {k80} cover 80% of choices; kinds of file: "
              + ", ".join(f"{k} {c}" for k, c in collections.Counter(k for k, _ in part).most_common(6)))
        print("      " + ", ".join(f"{v} {c} ({c / n:.0%})" for v, c in counts.most_common(top)) if n else "      (none)")
        once = sorted(v for v, c in counts.items() if c == 1)
        if once:
            print(f"      chosen once ({len(once)}): " + ", ".join(once[:40]) + (" …" if len(once) > 40 else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="/Users/v/other")
    ap.add_argument("--months", type=int, default=2)
    ap.add_argument("--top", type=int, default=14)
    a = ap.parse_args()
    for being, sub in (("minime", MINIME), ("astrid", ASTRID)):
        folder = os.path.join(a.root, sub)
        if not os.path.isdir(folder):
            print(f"{being}: {folder} is not there (is the volume mounted?)")
            continue
        report(being, scan(folder), a.months, a.top)


if __name__ == "__main__":
    main()
