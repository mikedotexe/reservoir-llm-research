"""probes/app_open_time_reading.py on small made-up sessions: whole, words dropped, gaps, and a prompt that does not fit."""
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
