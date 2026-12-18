"""probes/app_open_time_reading.py on small made-up sessions: whole, words dropped, gaps, a prompt that does not fit, and readings after the note."""
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("app_open_time_reading", os.path.join(ROOT, "probes", "app_open_time_reading.py"))
reading = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reading)

TEXTS = [
    "We have the afternoon. What shall we do with it?\n\nWhat would you like to try first?",
    "A list of harbours.\n\nAnd the ledgers kept in them, line by line.",
    "Does a river know its banks? I feel that it might.",
    "The word “I” keeps arriving.\n\nWho is speaking when it does?",
]


def entry(turn):
    return {"id": f"e{turn}", "turnId": turn, "attemptId": turn, "observedStep": 30 * turn, "text": TEXTS[turn - 1], "sha256": "0" * 64}


def session(folder, version, form, prompts, memories, policy="state-residual"):
    os.makedirs(os.path.join(folder, "journals"))
    config = {"promptVersion": version, "seed": "7", "memoryPolicy": policy, "language": {"backend": "ollama", "model": "made-up:1b"}}
    if form:
        config["memoryForm"] = form
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"sessionId": "sustained-1-1", "phase": "budgetReached", "config": config}, f)
    for turn, (prompt, (first, second, age)) in enumerate(zip(prompts, memories), start=1):
        pending = {"entry": entry(turn), "prompt": prompt, "response": {"text": TEXTS[turn - 1], "stopReason": "stop", "tokenCount": 20 + turn},
                   "memory": {"entry": entry(first)} if first else None}
        if second:
            pending["latestShown"] = {"entry": entry(second)}
        if first and policy != "latest":
            pending["memoryChoice"] = {"policy": policy, "entryId": f"e{first}", "age": age, "candidates": turn - 1}
        with open(os.path.join(folder, "journals", f"e{turn}.json"), "w", encoding="utf-8") as f:
            json.dump({"format": "x", "pending": pending, "requestStarted": True, "configuredModel": "made-up:1b", "thinking": False}, f)


def run(folder):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = reading.report(reading.analyse(folder))
    return code, out.getvalue()


class AppOpenTimeReading(unittest.TestCase):
    def test_whole_then_words_dropped_with_two_entries(self):
        note = reading.NOTE
        dropped1 = "A of harbours.\n\nAnd ledgers kept them, line by"
        dropped3 = "Does a know its banks? feel that might."
        prompts = [
            note,
            f"Earlier you wrote:\n\n{TEXTS[0]}\n\n{note}",
            f"Earlier you wrote:\n\n{TEXTS[0]}\n\nMore recently you wrote:\n\n{TEXTS[1]}\n\n{note}",
            f"Earlier you wrote:\n\n{dropped1}\n\nMore recently you wrote:\n\n{dropped3}\n\n{note}",
        ]
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "s")
            session(folder, "reservoir-journal-open-time-two-v1", {"kind": "drop", "share": 0.3, "afterTurns": 3}, prompts,
                    [(None, None, 0), (1, 1, 0), (1, 2, 1), (2, 3, 1)])
            a = reading.analyse(folder)
            code, text = run(folder)
        rows = a["rows"]
        self.assertEqual(code, 0, text)
        self.assertEqual([r["fits"] for r in rows], [True] * 4)
        self.assertEqual([(r["first"], r["second"]) for r in rows], [(None, None), (1, None), (1, 2), (2, 3)])
        self.assertEqual([r["lossy"] for r in rows], [False, False, False, True])
        # 13 words and 11 words came back; 4 and 3 of them were left out.
        self.assertEqual((rows[3]["shown_words"], rows[3]["gone"]), (24, 7))
        self.assertEqual([r["recalled"] for r in rows], [False, False, True, True])
        self.assertTrue(rows[0]["markers"]["toDo"] and rows[0]["markers"]["asksReader"])
        self.assertTrue(rows[2]["markers"]["asksNoOne"] and rows[2]["markers"]["iFeel"])
        self.assertTrue(rows[3]["markers"]["theI"])
        self.assertIn("prompts that are exactly the frozen text around what returned: 4 of 4", text)
        self.assertIn("turns with words missing: 1 (turns 4 to 4); words gone 7 of 24", text)
        self.assertIn("asks what to do: 1 of 4, first at turn 1", text)
        self.assertIn("turns with two entries back: 2 of 4", text)

    def test_gaps_under_the_away_note_and_the_standing_text_flag(self):
        note = reading.AWAY
        gaps = "We ___ the afternoon. ___ shall we do ___ it?\n\nWhat would ___ like to try first?"
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "s")
            session(folder, "reservoir-journal-open-time-away-v1", {"kind": "gaps", "share": 0.6, "afterTurns": 1},
                    [note, f"Earlier you wrote:\n\n{gaps}\n\n{note}"], [(None, None, 0), (1, None, 0)], policy="latest")
            a = reading.analyse(folder)
            code, text = run(folder)
        self.assertEqual(code, 0, text)
        self.assertFalse(a["standing_text"])
        self.assertEqual((a["rows"][1]["shown_words"], a["rows"][1]["gone"]), (17, 4))
        self.assertIn("standing text none", text)
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "s")
            session(folder, "reservoir-journal-open-time-contract-v1", None, [reading.NOTE], [(None, None, 0)], policy="latest")
            self.assertTrue(reading.analyse(folder)["standing_text"])

    def test_a_prompt_that_adds_or_reorders_words_does_not_fit(self):
        note = reading.NOTE
        for shown in ("A list of fine harbours.\n\nAnd the ledgers kept in them, line by line.",        # a word added
                      "list A of harbours.\n\nAnd the ledgers kept in them, line by line.",             # reordered
                      "A list of harbours. And the ledgers kept in them, line by line."):               # a line break lost
            with tempfile.TemporaryDirectory() as d:
                folder = os.path.join(d, "s")
                session(folder, "reservoir-journal-open-time-v1", {"kind": "drop", "share": 0.3}, [note, note, f"Earlier you wrote:\n\n{shown}\n\n{note}"],
                        [(None, None, 0), (None, None, 0), (2, None, 0)], policy="latest")
                code, text = run(folder)
            self.assertEqual(code, 1, shown)
            self.assertIn("prompts that are exactly the frozen text around what returned: 2 of 3", text)
        # A whole turn must return the entry exactly; a first turn must be the note alone.
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "s")
            session(folder, "reservoir-journal-open-time-v1", None, [note + " ", f"Earlier you wrote:\n\n{TEXTS[0]} \n\n{note}"],
                    [(None, None, 0), (1, None, 0)], policy="latest")
            self.assertEqual([r["fits"] for r in reading.analyse(folder)["rows"]], [False, False])

    def test_readings_after_the_note_are_checked_against_the_saved_observation(self):
        note = reading.NOTE
        first = "Reservoir readings at step 30\nstate RMS 0.46451914\nfill 64.66%"
        later = "Reservoir readings at step 60 (last read at step 30)\nstate RMS 0.77604837, was 0.46451914\nfill 86.76%, was 64.66%\ndistance moved 5.01382390"
        observations = [
            {"step": 30, "rms": 0.46451914, "sensory": {"fillPercent": 64.6594008}},
            {"step": 60, "previousObservationStep": 30, "rms": 0.77604837, "changeL2": 5.0138239, "sensory": {"fillPercent": 86.75786962},
             "previousMeasurements": {"step": 30, "rms": 0.46451914, "fillPercent": 64.6594008}},
        ]

        def build(folder, prompts, texts, saved=observations, sends=True):
            session(folder, "reservoir-journal-open-time-v1", None, prompts, [(None, None, 0), (1, None, 0)], policy="latest")
            manifest = os.path.join(folder, "manifest.json")
            with open(manifest, encoding="utf-8") as f:
                data = json.load(f)
            if sends:
                data["config"]["openTimeReadings"] = "after-note-v1"
            with open(manifest, "w", encoding="utf-8") as f:
                json.dump(data, f)
            for turn, (observation, text) in enumerate(zip(saved, texts), start=1):
                path = os.path.join(folder, "journals", f"e{turn}.json")
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                data["pending"]["observation"] = observation
                data["pending"]["entry"]["text"] = text
                if data["pending"]["memory"]:
                    data["pending"]["memory"]["entry"]["text"] = texts[data["pending"]["memory"]["entry"]["turnId"] - 1]
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f)

        texts = ["A walk by the harbour, then.", "The reservoir sits near 0.78 now, up from 0.46. Does that matter to me?"]
        good = [f"{note}\n\n---\n\n{first}", f"Earlier you wrote:\n\n{texts[0]}\n\n{note}\n\n---\n\n{later}"]
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "s")
            build(folder, good, texts)
            a = reading.analyse(folder)
            code, text = run(folder)
        self.assertEqual(code, 0, text)
        self.assertTrue(a["sends_readings"])
        self.assertEqual([r["fits"] for r in a["rows"]], [True, True])
        self.assertEqual([r["readings_fit"] for r in a["rows"]], [True, True])
        self.assertEqual([r["readings"] for r in a["rows"]], [first, later])
        self.assertEqual([(r["names_reservoir"], r["takes_up"]) for r in a["rows"]], [(False, False), (True, True)])
        self.assertIn("reservoir readings after the note: sent", text)
        self.assertIn("prompts that close with the saved observation's readings after the note: 2 of 2", text)
        self.assertIn("entries that repeat a number they were sent, or name RMS: 1 of 2, first at turn 2", text)
        self.assertIn('entries that use the word "reservoir": 1 of 2, first at turn 2, turns [2] (the word is in what was sent)', text)
        self.assertIn("entries that do neither: 1 of 2, turns [1]", text)

        # A number that is not the saved one, a missing tail, and a tail before the note: none of them pass.
        wrong = later.replace("0.77604837", "0.77604839")
        for prompts, fits, readings_fit in (
            ([good[0], good[1].replace(later, wrong)], [True, True], [True, False]),
            ([good[0], f"Earlier you wrote:\n\n{texts[0]}\n\n{note}"], [True, False], [True, False]),
            ([good[0], f"Earlier you wrote:\n\n{texts[0]}\n\n---\n\n{later}\n\n{note}"], [True, False], [True, False]),
        ):
            with tempfile.TemporaryDirectory() as d:
                folder = os.path.join(d, "s")
                build(folder, prompts, texts)
                a = reading.analyse(folder)
                code, _ = run(folder)
            self.assertEqual(code, 1, prompts[1])
            self.assertEqual([r["fits"] for r in a["rows"]], fits, prompts[1])
            self.assertEqual([r["readings_fit"] for r in a["rows"]], readings_fit, prompts[1])

        # A session that sends none: the same prompts no longer fit, and the word is the model's own.
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "s")
            build(folder, [note, f"Earlier you wrote:\n\n{texts[0]}\n\n{note}"], texts, sends=False)
            a = reading.analyse(folder)
            code, text = run(folder)
        self.assertEqual(code, 0, text)
        self.assertEqual([r["readings_fit"] for r in a["rows"]], [None, None])
        self.assertEqual([r["takes_up"] for r in a["rows"]], [None, None])
        self.assertIn("reservoir readings after the note: not sent", text)
        self.assertIn('entries that use the word "reservoir": 1 of 2, first at turn 2, turns [2] (nothing sent has the word)', text)
        self.assertNotIn("repeat a number", text)
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "s")
            build(folder, good, texts, sends=False)
            self.assertEqual([r["fits"] for r in reading.analyse(folder)["rows"]], [False, False])

    def test_takes_up_and_the_tail(self):
        tail = "Reservoir readings at step 60 (last read at step 30)\nstate RMS 0.77604837, was 0.46451914\nfill 86.76%, was 64.66%\ndistance moved 5.01382390"
        for text in ("It reads 0.78.", "Fill at 86.8% now.", "0.776, then.", "The RMS rose.", "moved 5.0 in all", "from 64.66 to 86.76"):
            self.assertTrue(reading.takes_up(text, tail), text)
        for text in ("Step 60 of a long walk.", "About 87 percent.", "It reads 0.79.", "rms in lower case is a word here", "Nothing numeric at all.", "3.14 is another number"):
            self.assertFalse(reading.takes_up(text, tail), text)
        self.assertEqual(reading.split_readings("a\n\n---\n\n" + tail, True), ("a", tail))
        self.assertEqual(reading.split_readings("a\n\n---\n\n" + tail, False), ("a\n\n---\n\n" + tail, None))
        self.assertIsNone(reading.split_readings("a\n\n---\n\n" + tail + "\nmore", True))
        self.assertIsNone(reading.split_readings("a", True))
        # An entry that itself holds a divider and the heading: the last one is the tail.
        inner = "x\n\n---\n\nReservoir readings at step 1\nnot numbers"
        self.assertEqual(reading.split_readings(inner + "\n\n---\n\n" + tail, True), (inner, tail))

    def test_another_kind_of_session_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "s")
            session(folder, "reservoir-journal-v8", None, ["x"], [(None, None, 0)], policy="latest")
            with self.assertRaises(SystemExit):
                reading.analyse(folder)

    def test_thinned(self):
        self.assertEqual(reading.thinned("a b c\n\nd e", "a c\n\ne", "drop"), (True, 5, 2))
        self.assertEqual(reading.thinned("a b c\n\nd e", "a ___ c\n\n___ e", "gaps"), (True, 5, 2))
        self.assertEqual(reading.thinned("a b c", "a ___ c", "drop")[0], False)
        self.assertEqual(reading.thinned("a b c", "a c", "gaps")[0], False)
        self.assertEqual(reading.thinned("a ___ c", "a ___ c", "gaps"), (True, 3, 0))
        self.assertEqual(reading.thinned("a a b", "a b", "drop"), (True, 3, 1))
        self.assertEqual(reading.thinned("a  b", "a  b", "drop"), (True, 2, 0))


if __name__ == "__main__":
    unittest.main()
