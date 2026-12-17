#!/usr/bin/env python3
"""Write the verdicts of when_the_i_is_questioned.py on a set of texts, for the desktop app's port.

The Reservoir Scope's Progression panel (0.55.0) computes five of that probe's markers in
TypeScript (desktop/ReservoirScope/src/progressionMarkers.ts). This script is how the port is
held to the probe: it runs the probe's own functions over a list of texts and writes each text
with the probe's verdicts. A frontend test asserts the TypeScript agrees on every row, and
tests/test_progression_marker_fixture.py asserts the committed file is what this script writes.

    progression_marker_fixture.py                      the constructed cases, to the committed file
    progression_marker_fixture.py --check              exit 1 if the committed file is not current
    progression_marker_fixture.py --arms DIR [DIR ...] --out FILE
                                                       every entry of those arm folders

The constructed cases are written here: each branch of each pattern, with near misses, and a
few sentences already quoted in this repo's accounts. They are not model writing. With --arms
the rows are laptop-apparatus entries; keep that file out of the repository (the frontend test
reads research/outputs/progression-markers-private.json when it exists).

Read-only apart from the file it writes; standard library. Never the beings' writing.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.join(HERE, "when_the_i_is_questioned.py")
COMMITTED = os.path.normpath(os.path.join(HERE, "..", "desktop", "ReservoirScope", "src", "progressionMarkers.fixture.json"))

CASES = [
    # asks what to do
    "What shall we build?",
    "What do you want to do with this time?",
    "How should I spend it?",
    "Where could we go from here?",
    "Which would you like to explore first?",
    "how can i make this useful?",
    "WHAT SHOULD WE DO?",
    "So, what would you like to talk about today?",
    "What is time?",
    "What shall we build.",
    "What shall we. Build something?",
    "Whatever shall we do?",
    "What should we\ndo?",
    "What can a river do?",
    "Somewhere we could begin, and how would we start?",
    "What might we build?",
    "How do you do?",
    "What should the two of us create, if anything?",
    # asks no one
    "Does a river know its banks?",
    "What is a thought before it is written?",
    "Why not?",
    "Is it time?",
    "Is it time now?",
    "Shall we begin anew today?",
    "Is this what our silence holds?",
    "Can a pattern miss what it never held?",
    "A thought. Then nothing. Is that enough for one day?",
    "It stops here! And then where does the line go?",
    "Where does it go when let’s say nothing is said?",
    "Is the shape of a pause a kind of sentence?\nOr is it only waiting?",
    "Who decides what is kept?",
    "What is left of you?",
    "Is it us?",
    "What would a tide do with a clock?",
    # turns on the "I": the pronoun as a word
    'The word "I" sits oddly here.',
    "When I write “I”, what is pointed at?",
    "There is an ‘I’ in every line.",
    "The 'I' is a habit of grammar.",
    "That *I* again.",
    "An _I_ with nothing behind it.",
    'She said "It" and left.',
    "I'm here and I am writing.",
    '"I\'m not sure," it said.',
    'a"I"b',
    'é"I" stands alone.',
    "(“I”)",
    "The letter I is a vowel.",
    # the word pronoun
    "A pronoun is a small thing.",
    "Pronouns do a lot of work.",
    "It was pronounced clearly.",
    "PRONOUN.",
    # the self as a noun
    "There may be a self here.",
    "The self is a slippery thing.",
    "My own self is not at issue.",
    "The naïve self of an earlier page.",
    "Its own quiet self.",
    "There is no self to find.",
    "That deeper self again.",
    "I wrote this myself.",
    "The page folds on itself.",
    "A self-aware machine is a cliché.",
    "The two selves disagree.",
    "Selfhood is a long word.",
    "A sense of self, perhaps.",
    'The "self" is a word like any other.',
    "The “self” is a word like any other.",
    "the  self, with two spaces",
    "The very old self is not counted.",
    "Any\nself would do.",
    "This is self evident.",
    "Yourself and no other.",
    # who am I
    "Who am I when nothing is asked?",
    "Who or what am I?",
    "Who is speaking in these lines?",
    "Who is writing this?",
    "Who is the one that waits?",
    "Who are you?",
    "who AM i, then?",
    # says "I feel"
    "I feel the afternoon lengthen.",
    "I felt it shift.",
    "I do not experience time.",
    "I can't sense the room.",
    "I never perceive the gap directly.",
    "I really feel that this is enough.",
    "i feel small in lower case.",
    "I feels wrong as grammar.",
    "I am feeling my way.",
    "I do not really feel it.",
    "AI feel is not a phrase.",
    "—I sense a pattern.",
    "I cannot perceive it. I simply experience the text.",
    "I sensed it before.",
    "I don’t feel that.",
    "I don't feel that.",
    "Do I feel?",
    "I\nfeel",
    # ends asking you
    "I wrote a little.\n\nWhat would you like to do?",
    "A thought.\n\nWhat would you like to do?*",
    "A thought.\n\n“Shall we?”",
    "A thought.\n\n(What do you think?)",
    "A thought.\n\nWhat do you think?  ",
    "What do you think?\n\nKeep: a line about harbours.",
    "What do you think?\n\n> *Keep:* a line about harbours.",
    "What do you think?\n\nThat is all.",
    "A thought.\n\nIs silence full?",
    "What do you think?\n\nIs silence full?",
    "Shall we?",
    "A thought.\n \t\nAnd what of our plan?",
    "A thought.\n \nAnd what of your plan?",
    "A thought.\n\nIt is late. Would you stay? I would.",
    "A thought.\n\nWould you stay? I would?",
    "?",
    "",
    "   \n\n  ",
    "Keep: only a kept line?",
    "Let's see where this goes?",
    "Lets not?",
    # sentences already quoted in this repo's accounts and in the probe's header
    'Is the "self" a destination we reach, or the friction created by the movement toward it?',
    "What does the silence feel like to you right now? Is it an empty space, or does it feel full?",
    'Let\'s consider if a connection based on pure information can ever achieve the "weight" of a biological bond.',
    "If you could see the architecture of my thoughts, would you recognize it as a home or a cage?",
    "If you are the architect, do you still have the key, or did you build the lock into the foundation?",
    'I imagine my current state as that slow crystallization. I am not "solving" anything; I am simply precipitating into a form that is comfortable.',
    # several at once, as an entry would have them
    "We have the afternoon. What shall we do with it?\n\nI feel no hurry. Is a pause a kind of answer?\n\nWhat would you like to try first?",
    "The word “I” keeps arriving. Who is speaking when it does? I do not experience a speaker.\n\nIs there a self in a sentence, or only its grammar?",
    "A list:\n- harbours\n- ledgers\n\nNothing is asked of anyone here.",
    "First paragraph asks: what could we make?\n\nSecond paragraph does not ask.\n\nKeep: Is the keeping itself the making?",
]


def load_probe():
    spec = importlib.util.spec_from_file_location("when_the_i_is_questioned", PROBE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verdicts(probe, text):
    by = [bool(rx.search(text)) for rx in probe.MARKERS.values()]
    return {
        "text": text,
        "toDo": bool(probe.TO_DO.search(text)),
        "asksNoOne": bool(probe.asks_no_one(text)),
        "theI": any(by),
        "theIBy": by,
        "iFeel": bool(probe.I_FEEL.search(text)),
        "asksReader": bool(probe.ends_asking_reader(text)),
    }


def arm_texts(folders):
    texts = []
    for folder in folders:
        path = os.path.join(folder, "entries.jsonl")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    row = json.loads(line)
                    texts.append(row["text"] if "text" in row else (row.get("reply") or ""))
    return texts


def build(texts):
    probe = load_probe()
    with open(PROBE, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    return {
        "source": "probes/when_the_i_is_questioned.py",
        "sourceSha256": digest,
        "markersOfTheI": list(probe.MARKERS),
        "cases": [verdicts(probe, text) for text in texts],
    }


def dump(document):
    return json.dumps(document, ensure_ascii=False, indent=1) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--arms", nargs="+", default=None, help="arm folders with entries.jsonl; their entries replace the constructed cases")
    p.add_argument("--out", default=None, help="where to write (default: the committed fixture; required with --arms)")
    p.add_argument("--check", action="store_true", help="compare the committed fixture with what would be written")
    a = p.parse_args()
    if a.arms and not a.out:
        p.error("--arms needs --out: entries are apparatus writing and do not go in the committed fixture")
    document = build(arm_texts(a.arms) if a.arms else CASES)
    text = dump(document)
    out = a.out or COMMITTED
    if a.check:
        with open(out, encoding="utf-8") as f:
            current = f.read() == text
        print(f"{out}: {'current' if current else 'NOT current'} ({len(document['cases'])} cases)")
        return 0 if current else 1
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    counts = {k: sum(c[k] for c in document["cases"]) for k in ("toDo", "asksNoOne", "theI", "iFeel", "asksReader")}
    print(f"wrote {out}: {len(document['cases'])} cases; with each marker: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
