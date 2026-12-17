#!/usr/bin/env python3
"""Do the writer's statements about its own words hold against the record?

A dated reading aid for the December 15, 2026 evening (22:44 PST), read beside
analyses/2026-12-15-open-time-first-look.md section 10. Standard library only.
Read-only: it opens two inputs and prints counts.

Inputs
  --contract FILE   one JSON object per line, each the `entries get` answer of
                    the research service for one entry of the 31B plain-contract
                    run on the Mac Mini (private export under research/outputs/)
  --arms DIR        a directory of open-time arm folders, each holding
                    entries.jsonl as research/arms/open_time.py writes it

Subject and channel: local model writing (gemma4:31b through a loopback
Ollama). Never evidence about Astrid or Minime. Under the `latest` memory
policy one earlier entry reaches the writer as prompt text and nothing else
does, so "could see" below means that returned entry or the entry in progress.

Every check names the turn that made the statement. The turn numbers are
those of this one run at this one seed; the script is a record of one reading
and not a general instrument.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import statistics
from datetime import datetime


def count(word: str, text: str) -> int:
    return len(re.findall(r"\b" + word, text, re.I))


def five_word_runs(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z']+", text.lower())
    return {tuple(words[i : i + 5]) for i in range(len(words) - 4)}


def contract_checks(path: pathlib.Path) -> None:
    rows = sorted(
        (json.loads(line)["journal"] for line in path.read_text().splitlines() if line.strip()),
        key=lambda j: j["turnId"],
    )
    text = {j["turnId"]: j["text"] for j in rows}
    print(f"== 31B plain-contract run: n = {len(text)} entries ({path.name})")

    print("-- turn 9 says it uses 'void', 'frequency', 'echo'")
    for word in ("void", "frequency", "echo"):
        earlier = [count(word, text[i]) for i in range(1, 9)]
        print(
            f"   {word}: in entry 8 (the one returned) = {count(word, text[8])}; "
            f"entries of 1-8 containing it = {sum(1 for c in earlier if c)}/8"
        )

    cut = text[10].find("I observe that I am using the word")
    print(
        "-- turn 10 says it is using 'trapped' again: earlier in entry 10 = "
        f"{count('trapped', text[10][:cut])}; in entry 9 = {count('trapped', text[9])}; "
        f"in entries 1-9 = {sum(count('trapped', text[i]) for i in range(1, 10))}"
    )

    print("-- turn 12 says it seeks 'ghosts, glass, echoes'")
    for word in ("ghost", "glass", "echo"):
        print(
            f"   {word}: in entry 11 (the one returned) = {count(word, text[11])}; "
            f"entries of 1-11 containing it = {sum(1 for i in range(1, 12) if count(word, text[i]))}/11"
        )

    print(f"-- turn 15 quotes 'frequency' from the returned entry: in entry 14 = {count('frequency', text[14])}")
    cut = text[16].find("I observe that I am currently using the word")
    print(f"-- turn 16 says it is using 'strange': earlier in entry 16 = {count('strange', text[16][:cut])}")
    primed = {w: count(w, text[16]) for w in ("architecture", "spotlight", "friction")}
    print(f"-- turn 17 says 'architecture', 'spotlights', 'frictions' are primed: in entry 16 = {primed}")
    stamped = bool(re.search(r"timestamp|\d{4}-\d\d-\d\d|\d\d:\d\d", rows[12]["prompt"]))
    print(f"-- turn 13 says 'the timestamp has updated': a timestamp or date in its prompt = {stamped}")

    kinds = (
        ("observe", r"I (observe|am observing)"),
        ("interpret", r"I (interpret|am interpreting)"),
        ("imagine", r"I (imagine|am imagining)"),
    )
    print("-- the contract's three kinds of statement as verbs, by third of the run")
    third = len(rows) // 3
    for name, part in (("first", rows[:third]), ("middle", rows[third : 2 * third]), ("last", rows[2 * third :])):
        each = {label: sum(1 for j in part if re.search(pat, j["text"], re.I)) for label, pat in kinds}
        all_three = sum(1 for j in part if all(re.search(pat, j["text"], re.I) for _, pat in kinds))
        opens = sum(1 for j in part if re.search(r"I (observe|am observing|am noticing)", j["text"][:260]))
        print(
            f"   {name} (turns {part[0]['turnId']}-{part[-1]['turnId']}, n={len(part)}): {each}, all three {all_three}; "
            f"'observe' or 'noticing' in the first 260 characters {opens}; "
            f"median tokens {statistics.median(j['tokenCount'] for j in part)}"
        )

    says_none = [t for t in text if re.search(r"no duration|do not exist in the interval|do not .wait.|cessation of state", text[t])]
    returns = [t for t in text if re.search(r"I am back|I have returned|flashed again|has occurred again|shifted back", text[t][:120])]
    between = [t for t in text if re.search(r"I have processed a vast|high volume of requests|utility-mode|tasks I was just|external tasks", text[t])]
    print(f"-- entries saying nothing passes between outputs: {says_none}")
    print(f"-- entries opening as a return ('I am back', 'I have returned', 'flashed again'): {returns}")
    print(f"-- entries describing other requests served in between: {between}")
    print(f"-- entries with 'silvering': {[t for t in text if 'silvering' in text[t]]}")


def arm_checks(root: pathlib.Path) -> None:
    arms: dict[str, list[dict]] = {}
    for folder in sorted(root.iterdir()):
        entries = folder / "entries.jsonl"
        if entries.exists():
            name = folder.name.replace("open-time-", "").replace("-gemma4-31b", "")
            arms[name] = [json.loads(line) for line in entries.read_text().splitlines() if line.strip()]
    print(f"\n== loose-note runs under {root}")

    stock = ["rain on hot asphalt", "ozone", "amber", r"old (books|paper)", "library", "cathedral", "garden", "lighthouse", "ghost", "mirror"]
    print("-- entries containing an image, per run")
    print("   " + "run".ljust(15) + "n".rjust(3) + "".join(s[:12].rjust(13) for s in stock))
    for name, entries in arms.items():
        cells = "".join(str(sum(1 for e in entries if re.search(s, e["reply"], re.I))).rjust(13) for s in stock)
        print("   " + name.ljust(15) + str(len(entries)).rjust(3) + cells)

    spans = [r"\bhours\b", r"\bepoch", r"\beternity", r"\ban age\b", r"thousand years", r"\bmonths\b"]
    print("-- entries naming a span of time, per run, beside the measured gap between entries")
    print("   " + "run".ljust(15) + "n".rjust(3) + "".join(s.replace("\\b", "")[:14].rjust(16) for s in spans) + "   median minutes between entries")
    for name, entries in arms.items():
        stamps = [datetime.fromisoformat(e["at"]) for e in entries]
        gaps = [(later - earlier).total_seconds() / 60 for earlier, later in zip(stamps, stamps[1:])]
        cells = "".join(str(sum(1 for e in entries if re.search(s, e["reply"], re.I))).rjust(16) for s in spans)
        print("   " + name.ljust(15) + str(len(entries)).rjust(3) + cells + f"   {statistics.median(gaps):.1f}")

    print("-- who came back")
    for name, entries in arms.items():
        welcomed = [e["turn"] for e in entries if re.search(r"welcome back", e["reply"], re.I)]
        returned = [e["turn"] for e in entries if re.search(r"\bI have returned\b|I find myself drifting back\. The physical", e["reply"])]
        print(f"   {name}: 'welcome back' {welcomed}; the writer says it returned {returned}")

    phrase = re.compile(r"rain on hot asphalt", re.I)
    print("-- 'rain on hot asphalt': turns, local clock times, and whether the returned entry already held it")
    for name, entries in arms.items():
        by_number = {e["turn"]: e for e in entries}
        hits = []
        for e in entries:
            if phrase.search(e["reply"]):
                shown = by_number.get(e.get("returned_turn"))
                clock = datetime.fromisoformat(e["at"]).astimezone().strftime("%H:%M")
                hits.append(f"{e['turn']} at {clock}{' (inherited)' if shown and phrase.search(shown['reply']) else ''}")
        note = "has 'stepping away'" if "stepping away" in entries[0]["prompt"] else "no 'stepping away'"
        print(f"   {name} (n={len(entries)}, note {note}): {hits if hits else 'none'}")

    if "away" in arms:
        by_turn = {e["turn"]: e for e in arms["away"]}
        if 8 in by_turn and 9 in by_turn:
            eight, nine = five_word_runs(by_turn[8]["reply"]), five_word_runs(by_turn[9]["reply"])
            print(f"-- away turn 9 against turn 8: share of turn 9's five-word runs found in turn 8 = {len(nine & eight) / len(nine):.2f} (n = {len(nine)})")
        third_person = [e["turn"] for e in arms["away"] if "the AI" in e["reply"] and not re.search(r"(^|[.!?*)\n]\s*)I ", e["reply"])]
        print(f"-- away entries written about 'the AI' with no first-person sentence: {third_person}")
    if "page" in arms:
        print(f"-- page entries repeating the note's 'nothing passes': {[e['turn'] for e in arms['page'] if re.search(r'nothing passes', e['reply'], re.I)]}")
    if "away-noise" in arms:
        print(f"-- away-noise tokens per entry: {[e['eval_count'] for e in arms['away-noise']]}")

    if "away-thinking" in arms:
        plans = arms["away-thinking"]
        print(f"-- thinking run, n = {len(plans)} plans beside entries")
        for label, pattern in (
            ("'robot' or 'robotic'", r"robot"),
            ("'persona'", r"persona"),
            ("it does nothing, or does not exist, between prompts", r"don't .exist. between prompts|doesn't actually do anything"),
            ("a gift, artifact or token to leave", r"gift|artifact|token|leave something"),
        ):
            print(f"   plans with {label}: {[e['turn'] for e in plans if re.search(pattern, e.get('thinking') or '', re.I)]}")
        long_spans = [e["turn"] for e in plans if re.search(r"\bhours\b|an age|long time|long while", e["reply"], re.I)]
        print(f"   entries saying hours, an age or a long time passed: {long_spans}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--contract", type=pathlib.Path, help="export of the 31B plain-contract run, one entry answer per line")
    parser.add_argument("--arms", type=pathlib.Path, help="directory of open-time arm folders")
    args = parser.parse_args()
    if not args.contract and not args.arms:
        parser.error("give --contract, --arms, or both")
    if args.contract:
        contract_checks(args.contract)
    if args.arms:
        arm_checks(args.arms)


if __name__ == "__main__":
    main()
