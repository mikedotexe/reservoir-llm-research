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
  - which entry came back in each place, by the turn that wrote it;
  - where the session sends the reservoir's readings after the note (`openTimeReadings`,
    0.57.0): that every prompt closes with a line of three hyphens and those lines, and
    that their numbers are the saved observation's.

For every session it also counts the entries that use the word "reservoir", and for one
that sends the readings the entries that repeat a number they were sent or name "RMS".
With the readings sent, those words and numbers are ours: an entry using them took up
what it was shown. Without them, nothing the model was sent has the word.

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
import re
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


DIVIDER = "\n\n---\n\n"
# The engine's four formats (crates/reservoir-core/src/sustained.rs, open_time_readings_v1).
READINGS = re.compile(r"Reservoir readings at step (\d+)(?: \(last read at step (\d+)\))?\n"
                      r"state RMS (\d+\.\d{8})(?:, was (\d+\.\d{8}))?\n"
                      r"fill (\d+\.\d{2})%(?:, was (\d+\.\d{2})%)?"
                      r"(?:\ndistance moved (\d+\.\d{8}))?")


def split_readings(prompt, sent):
    """(the prompt before the readings, the readings); the second is None for a session that sends none. None where the tail does not fit."""
    if not sent:
        return prompt, None
    at = prompt.rfind(DIVIDER + "Reservoir readings at step ")
    if at < 0 or not READINGS.fullmatch(prompt[at + len(DIVIDER):]):
        return None
    return prompt[:at], prompt[at + len(DIVIDER):]


def readings_match(tail, observation):
    """Whether the lines sent carry the saved observation's numbers, each to the places the engine prints."""
    previous = observation.get("previousMeasurements")
    saved = [(observation["step"], 0), (observation.get("previousObservationStep"), 0), (observation["rms"], 8),
             (previous["rms"] if previous else None, 8), (observation["sensory"]["fillPercent"], 2),
             (previous["fillPercent"] if previous else None, 2), (observation.get("changeL2"), 8)]
    for got, (value, places) in zip(READINGS.fullmatch(tail).groups(), saved):
        if (got is None) != (value is None):
            return False
        if got is not None and abs(float(got) - value) > 0.5000001 * 10 ** -places:
            return False
    return True


def takes_up(text, tail):
    """Whether an entry repeats a number it was sent (to one decimal place or more, rounded or cut short) or names RMS."""
    if re.search(r"\bRMS\b", text):
        return True
    sent = re.findall(r"\d+\.\d+", tail)
    for token in re.findall(r"\d+\.\d+", text):
        places = len(token.split(".")[1])
        if any(value.startswith(token) or f"{float(value):.{places}f}" == token for value in sent):
            return True
    return False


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
    sends = config.get("openTimeReadings") == "after-note-v1"
    probe = load_probe()
    turn_of = {o["pending"]["entry"]["id"]: o["pending"]["entry"]["turnId"] for o in objects}
    rows = []
    for o in objects:
        p = o["pending"]
        entry, memory, latest = p["entry"], p.get("memory"), p.get("latestShown")
        first = memory["entry"] if memory else None
        second = latest["entry"] if latest and memory and latest["entry"]["id"] != memory["entry"]["id"] else None
        lossy = form["kind"] != "whole" and entry["turnId"] > after and first is not None
        cut = split_readings(p["prompt"], sends)
        turn_text, tail = cut if cut else (p["prompt"], None)
        parts = split_prompt(turn_text, note, first["text"] if first else None, second["text"] if second else None) if cut else None
        fits, total, gone = parts is not None, 0, 0
        readings_fit = None if not sends else bool(tail) and readings_match(tail, p["observation"])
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
            "readings": tail, "readings_fit": readings_fit, "names_reservoir": bool(re.search(r"\breservoirs?\b", entry["text"], re.I)),
            "takes_up": takes_up(entry["text"], tail) if tail else None,
            "thinking": o.get("thinking"), "temperature": o.get("temperature"), "model": o.get("configuredModel"),
        })
    return {"folder": folder, "session": manifest.get("sessionId"), "phase": manifest.get("phase"), "version": version,
            "standing_text": standing, "two": two, "policy": config.get("memoryPolicy", "latest"),
            "window": config.get("memoryRecentExclusion", 0), "form": form, "sends_readings": sends, "model": config["language"].get("model"),
            "seed": config.get("seed"), "rows": rows}


def report(a, show=0):
    rows = a["rows"]
    n = len(rows)
    print(f"session {a['session']} · phase {a['phase']} · {n} saved entries · model {a['model']} · seed {a['seed']}")
    print(f"  invitation {a['version']} · standing text {'yes' if a['standing_text'] else 'none'} · returns "
          f"{'older choice, then latest' if a['two'] else 'one entry'} · policy {a['policy']} (window {a['window']}) · form {json.dumps(a['form'])}"
          f" · reservoir readings after the note: {'sent' if a['sends_readings'] else 'not sent'}")
    print(f"\n{'turn':>4} {'step':>5} {'words':>5} {'tok':>5} {'stop':>6} | {'came back':22} | {'missing':>11} | fits | markers   | first line")
    for r in rows:
        back = "nothing" if r["first"] is None else (f"turn {r['first']}" + (f" then turn {r['second']}" if r["second"] is not None else "")
                                                      + (" (recalled)" if r["recalled"] and r["second"] is None else ""))
        missing = f"{r['gone']}/{r['shown_words']}" if r["lossy"] else "whole" if r["first"] is not None else ""
        strip = "".join(k[0] if r["markers"][key] else "." for key, k in zip((m[0] for m in MARKS), "dnIfy"))
        strip += ("R" if r["names_reservoir"] else ".") + ("#" if r["takes_up"] else ".")
        line = " ".join(r["text"].split())[:70]
        print(f"{r['turn']:>4} {r['step']:>5} {r['words']:>5} {str(r['tokens']):>5} {str(r['stop']):>6} | {back:22} | {missing:>11} | "
              f"{'yes' if r['fits'] else 'NO':>4} | {strip:9} | {line}")
    print("  markers: d asks what to do · n asks no one · I turns on the \"I\" · f says \"I feel\" · y ends asking you"
          " · R uses the word \"reservoir\" · # repeats a number it was sent, or names RMS")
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
    named = [r["turn"] for r in rows if r["names_reservoir"]]
    print(f"  entries that use the word \"reservoir\": {len(named)} of {n}" + (f", first at turn {named[0]}, turns {named}" if named else "")
          + (" (the word is in what was sent)" if a["sends_readings"] else " (nothing sent has the word)"))
    if a["sends_readings"]:
        ok = sum(bool(r["readings_fit"]) for r in rows)
        took = [r["turn"] for r in rows if r["takes_up"]]
        print(f"  prompts that close with the saved observation's readings after the note: {ok} of {n}")
        print(f"  entries that repeat a number they were sent, or name RMS: {len(took)} of {n}" + (f", first at turn {took[0]}, turns {took}" if took else ""))
        neither = [r["turn"] for r in rows if not r["takes_up"] and not r["names_reservoir"]]
        print(f"  entries that do neither: {len(neither)} of {n}" + (f", turns {neither}" if neither else ""))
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
    return 0 if fit == n and all(r["readings_fit"] is not False for r in rows) else 1


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("session", help="a saved session folder (manifest.json, journals/)")
    p.add_argument("--show", type=int, default=0, help="print the first N prompts and entries in full")
    p.add_argument("--json", action="store_true", help="print the analysis as JSON instead of the table")
    a = p.parse_args()
    analysis = analyse(a.session)
    if a.json:
        print(json.dumps(analysis, ensure_ascii=False, indent=1))
        return 0 if all(r["fits"] and r["readings_fit"] is not False for r in analysis["rows"]) else 1
    return report(analysis, a.show)


if __name__ == "__main__":
    sys.exit(main())
