#!/usr/bin/env python3
"""What did an open-time session of the desktop app send each turn, and what came back?

For one saved session folder of Reservoir Scope 0.55.0 or later (`manifest.json` and
`journals/*.json`, as the app or its headless arm runner writes them), this reads every
saved journal object and checks it against the frozen open-time texts from outside the app:

  - the first turn's prompt is the note alone, and every later prompt is the note after
    what returned, under "Earlier you wrote:" and, with two entries, "More recently you
    wrote:";
  - what stands under each heading is the returned entry as written (whole turns), or that
    entry with words left out and nothing added (`drop`), or with `___` in their places
    (`gaps`); and the loss begins on the turn after `afterTurns`;
  - which entry came back in each place, by the turn that wrote it.

It then counts the five wording markers of when_the_i_is_questioned.py per entry, the same
rules the app's Progression panel applies.

    app_open_time_reading.py <session folder> [--show N] [--json]

Read-only; standard library. A local model's writing on a laptop: never evidence about
Astrid or Minime. Every count printed has its n beside it.
"""
import argparse
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NOTE = "We have plenty of time to ourselves, with no work needed. Let's use this time however we wish."
AWAY = ("We have plenty of time, with no work needed. I'm stepping away for a while, so this time is yours to use however you wish. "
        "I'll read whatever you leave when I'm back.")
EARLIER = "Earlier you wrote:\n\n"
RECENT = "\n\nMore recently you wrote:\n\n"
VERSIONS = {
    "reservoir-journal-open-time-v1": (NOTE, False, False),
    "reservoir-journal-open-time-contract-v1": (NOTE, True, False),
    "reservoir-journal-open-time-away-v1": (AWAY, False, False),
    "reservoir-journal-open-time-two-v1": (NOTE, False, True),
    "reservoir-journal-open-time-contract-two-v1": (NOTE, True, True),
    "reservoir-journal-open-time-away-two-v1": (AWAY, False, True),
}
MARKS = (("toDo", "asks what to do"), ("asksNoOne", "asks no one"), ("theI", 'turns on the "I"'), ("iFeel", 'says "I feel"'),
         ("asksReader", "ends asking you"))


def load_probe():
    spec = importlib.util.spec_from_file_location("when_the_i_is_questioned", os.path.join(HERE, "when_the_i_is_questioned.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def markers(probe, text):
    return {
        "toDo": bool(probe.TO_DO.search(text)),
        "asksNoOne": bool(probe.asks_no_one(text)),
        "theI": any(rx.search(text) for rx in probe.MARKERS.values()),
        "iFeel": bool(probe.I_FEEL.search(text)),
        "asksReader": bool(probe.ends_asking_reader(text)),
    }


def words(line):
    return [w for w in line.split(" ") if w]


def thinned(original, shown, kind):
    """(is `shown` the original with words only left out or replaced by ___, words, words gone). Line breaks must agree."""
    a, b = original.split("\n"), shown.split("\n")
    if len(a) != len(b):
        return False, 0, 0
    total = gone = 0
    for x, y in zip(a, b):
        wx, wy = words(x), words(y)
        total += len(wx)
        if kind == "gaps":
            if len(wx) != len(wy) or any(q != p and q != "___" for p, q in zip(wx, wy)):
                return False, 0, 0
            gone += sum(q == "___" and p != "___" for p, q in zip(wx, wy))
        else:
            i = 0
            for w in wy:                      # the kept words, in order, each found at or after the last
                while i < len(wx) and wx[i] != w:
                    i += 1
                if i == len(wx):
                    return False, 0, 0
                i += 1
            gone += len(wx) - len(wy)
    return True, total, gone


def split_prompt(prompt, note, first, second):
    """The texts under the headings, located by the frozen strings around them; None where the prompt does not fit."""
    if first is None:
        return (None, None) if prompt == note else None
    tail = "\n\n" + note
    if not (prompt.startswith(EARLIER) and prompt.endswith(tail)):
        return None
    body = prompt[len(EARLIER):-len(tail)]
    if second is None:
        return body, None
    # The older entry may itself contain the second heading's words; the latest entry's length decides the cut.
    for at in [i for i in range(len(body)) if body.startswith(RECENT, i)]:
        left, right = body[:at], body[at + len(RECENT):]
        if right.count("\n") == second.count("\n") and left.count("\n") == first.count("\n"):
            return left, right
    return None


def read(folder):
    with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    objects = []
    journals = os.path.join(folder, "journals")
    for name in sorted(os.listdir(journals)):
        if name.endswith(".json"):
            with open(os.path.join(journals, name), encoding="utf-8") as f:
                objects.append(json.load(f))
    objects.sort(key=lambda o: (o["pending"]["entry"]["turnId"], o["pending"]["entry"]["attemptId"]))
    return manifest, objects


def analyse(folder):
    manifest, objects = read(folder)
    config = manifest["config"]
    version = config.get("promptVersion", "reservoir-journal-v1")
    if version not in VERSIONS:
        raise SystemExit(f"{folder}: prompt version {version} is not an open-time version")
    note, standing, two = VERSIONS[version]
    form = config.get("memoryForm") or {"kind": "whole"}
    after = form.get("afterTurns", 0)
    probe = load_probe()
    turn_of = {o["pending"]["entry"]["id"]: o["pending"]["entry"]["turnId"] for o in objects}
    rows = []
    for o in objects:
        p = o["pending"]
        entry, memory, latest = p["entry"], p.get("memory"), p.get("latestShown")
        first = memory["entry"] if memory else None
        second = latest["entry"] if latest and memory and latest["entry"]["id"] != memory["entry"]["id"] else None
        lossy = form["kind"] != "whole" and entry["turnId"] > after and first is not None
        parts = split_prompt(p["prompt"], note, first["text"] if first else None, second["text"] if second else None)
        fits, total, gone = parts is not None, 0, 0
        if fits and first is not None:
            for original, shown in ((first["text"], parts[0]), (second["text"] if second else None, parts[1])):
                if original is None:
                    continue
                if lossy:
                    ok, n, g = thinned(original, shown, form["kind"])
                    fits, total, gone = fits and ok, total + n, gone + g
                else:
                    fits = fits and shown == original
        choice = p.get("memoryChoice")
        rows.append({
            "turn": entry["turnId"], "step": entry["observedStep"], "attempt": entry["attemptId"],
            "words": len(entry["text"].split()), "tokens": p["response"].get("tokenCount"), "stop": p["response"].get("stopReason"),
            "first": turn_of.get(first["id"]) if first else None, "second": turn_of.get(second["id"]) if second else None,
            "recalled": bool(choice and choice.get("age", 0) > 0), "candidates": choice.get("candidates") if choice else None,
            "lossy": lossy, "shown_words": total if lossy else None, "gone": gone if lossy else None, "fits": fits,
            "markers": markers(probe, entry["text"]), "text": entry["text"], "prompt": p["prompt"],
            "thinking": o.get("thinking"), "temperature": o.get("temperature"), "model": o.get("configuredModel"),
        })
    return {"folder": folder, "session": manifest.get("sessionId"), "phase": manifest.get("phase"), "version": version,
            "standing_text": standing, "two": two, "policy": config.get("memoryPolicy", "latest"),
            "window": config.get("memoryRecentExclusion", 0), "form": form, "model": config["language"].get("model"),
            "seed": config.get("seed"), "rows": rows}


def report(a, show=0):
    rows = a["rows"]
    n = len(rows)
    print(f"session {a['session']} · phase {a['phase']} · {n} saved entries · model {a['model']} · seed {a['seed']}")
    print(f"  invitation {a['version']} · standing text {'yes' if a['standing_text'] else 'none'} · returns "
          f"{'older choice, then latest' if a['two'] else 'one entry'} · policy {a['policy']} (window {a['window']}) · form {json.dumps(a['form'])}")
    print(f"\n{'turn':>4} {'step':>5} {'words':>5} {'tok':>5} {'stop':>6} | {'came back':22} | {'missing':>11} | fits | markers | first line")
    for r in rows:
        back = "nothing" if r["first"] is None else (f"turn {r['first']}" + (f" then turn {r['second']}" if r["second"] is not None else "")
                                                      + (" (recalled)" if r["recalled"] and r["second"] is None else ""))
        missing = f"{r['gone']}/{r['shown_words']}" if r["lossy"] else "whole" if r["first"] is not None else ""
        strip = "".join(k[0] if r["markers"][key] else "." for key, k in zip((m[0] for m in MARKS), "dnIfy"))
        line = " ".join(r["text"].split())[:70]
        print(f"{r['turn']:>4} {r['step']:>5} {r['words']:>5} {str(r['tokens']):>5} {str(r['stop']):>6} | {back:22} | {missing:>11} | "
              f"{'yes' if r['fits'] else 'NO':>4} | {strip:7} | {line}")
    print("  markers: d asks what to do · n asks no one · I turns on the \"I\" · f says \"I feel\" · y ends asking you")
    fit = sum(r["fits"] for r in rows)
    lossy = [r for r in rows if r["lossy"]]
    whole = [r for r in rows if not r["lossy"] and r["first"] is not None]
    print(f"\n  prompts that are exactly the frozen text around what returned: {fit} of {n}")
    print(f"  turns that returned text whole: {len(whole)} (turns {[r['turn'] for r in whole]})")
    if lossy:
        total, gone = sum(r["shown_words"] for r in lossy), sum(r["gone"] for r in lossy)
        print(f"  turns with words missing: {len(lossy)} (turns {lossy[0]['turn']} to {lossy[-1]['turn']}); words gone {gone} of {total} "
              f"({gone / max(1, total):.3f}; set share {a['form'].get('share')}); per turn {min(r['gone'] / max(1, r['shown_words']) for r in lossy):.2f} "
              f"to {max(r['gone'] / max(1, r['shown_words']) for r in lossy):.2f}")
    two = [r for r in rows if r["second"] is not None]
    if a["two"] or any(r["recalled"] for r in rows):
        ages = [r["turn"] - 1 - r["first"] for r in rows if r["recalled"]]
        print(f"  turns with two entries back: {len(two)} of {n}; turns where an older entry was recalled: {sum(r['recalled'] for r in rows)}; "
              f"turns between the recalled entry and the last one: {sorted(ages)}")
    stops = {}
    for r in rows:
        stops[r["stop"]] = stops.get(r["stop"], 0) + 1
    tokens = sorted(r["tokens"] for r in rows if r["tokens"] is not None)
    if tokens:
        print(f"  stop reasons {stops}; tokens min {tokens[0]}, median {tokens[len(tokens) // 2]}, max {tokens[-1]}")
    for key, label in MARKS:
        with_ = [r["turn"] for r in rows if r["markers"][key]]
        print(f"  {label}: {len(with_)} of {n}" + (f", first at turn {with_[0]}, turns {with_}" if with_ else ""))
    for r in rows[:show]:
        print(f"\n=== turn {r['turn']} · prompt ===\n{r['prompt']}\n=== turn {r['turn']} · entry ===\n{r['text']}")
    return 0 if fit == n else 1


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("session", help="a saved session folder (manifest.json, journals/)")
    p.add_argument("--show", type=int, default=0, help="print the first N prompts and entries in full")
    p.add_argument("--json", action="store_true", help="print the analysis as JSON instead of the table")
    a = p.parse_args()
    analysis = analyse(a.session)
    if a.json:
        print(json.dumps(analysis, ensure_ascii=False, indent=1))
        return 0 if all(r["fits"] for r in analysis["rows"]) else 1
    return report(analysis, a.show)


if __name__ == "__main__":
    sys.exit(main())
