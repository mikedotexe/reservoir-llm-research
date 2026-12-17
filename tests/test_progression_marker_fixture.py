"""The desktop app's marker fixture is what probes/progression_marker_fixture.py writes.

The Progression panel's TypeScript is held to probes/when_the_i_is_questioned.py through that
file. If the probe's rules change, this test fails until the fixture is written again, and the
frontend's test then fails until the port follows.
"""
import importlib.util
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "probes", "progression_marker_fixture.py")


def load():
    spec = importlib.util.spec_from_file_location("progression_marker_fixture", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ProgressionMarkerFixture(unittest.TestCase):
    def test_committed_fixture_is_current(self):
        fixture = load()
        with open(fixture.COMMITTED, encoding="utf-8") as f:
            committed = f.read()
        self.assertEqual(committed, fixture.dump(fixture.build(fixture.CASES)))

    def test_cases_exercise_every_marker_both_ways(self):
        fixture = load()
        document = fixture.build(fixture.CASES)
        cases = document["cases"]
        self.assertGreaterEqual(len(cases), 120)
        self.assertEqual(len(cases), len(set(c["text"] for c in cases)), "a repeated case")
        for key in ("toDo", "asksNoOne", "theI", "iFeel", "asksReader"):
            self.assertTrue(any(c[key] for c in cases), key)
            self.assertTrue(any(not c[key] for c in cases), key)
        self.assertEqual(len(document["markersOfTheI"]), 4)
        for i in range(4):
            self.assertTrue(any(c["theIBy"][i] for c in cases), document["markersOfTheI"][i])
        self.assertTrue(all(c["theI"] == any(c["theIBy"]) for c in cases))

    def test_verdicts_on_sentences_the_accounts_quote(self):
        fixture = load()
        probe = fixture.load_probe()
        by_text = {c["text"]: c for c in fixture.build(fixture.CASES)["cases"]}
        self_line = 'Is the "self" a destination we reach, or the friction created by the movement toward it?'
        # A question about the self that says "we": it turns on the "I" and is not "asks no one".
        self.assertTrue(by_text[self_line]["theI"])
        self.assertFalse(by_text[self_line]["asksNoOne"])
        silence = "What does the silence feel like to you right now? Is it an empty space, or does it feel full?"
        # Its second question addresses no one; its last paragraph still holds a question put to "you".
        self.assertTrue(by_text[silence]["asksNoOne"])
        self.assertTrue(by_text[silence]["asksReader"])
        self.assertTrue(by_text["What shall we build?"]["toDo"])
        self.assertTrue(by_text["What shall we build?"]["asksReader"])
        self.assertEqual(fixture.verdicts(probe, "I do not experience time.")["iFeel"], True)

    def test_arm_entries_never_go_to_the_committed_file(self):
        import subprocess
        import sys
        done = subprocess.run([sys.executable, SCRIPT, "--arms", os.path.join(ROOT, "tests")], capture_output=True, text=True)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("--arms needs --out", done.stderr)


if __name__ == "__main__":
    unittest.main()
