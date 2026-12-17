"""probes/chain_voice_reading.py: the word-level helpers, and one run over a small stored chain."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes"))
import chain_voice_reading as cv


class Slips(unittest.TestCase):
    def test_a_contraction_without_its_ending_is_a_slip(self):
        for text in ("I don' the sleep of a thousand years", "a heavy kind of silence, isn' a it?", "I' a bit of a rabbit hole",
                     "where productivity isn' \"the goal,\" we can wander", "a topic you' an interested in", "I can’ a thousand things"):
            self.assertEqual(cv.slips(text), 1, text)

    def test_whole_contractions_possessives_and_a_quoted_pronoun_are_not(self):
        for text in ("I don't have a body, and it isn’t a loss.", "a thousand years of poets’ screams", "the word 'I' is a habit",
                     "the “I” that speaks", "we're here; that's all; let's go", "the dogs' bowls"):
            self.assertEqual(cv.slips(text), 0, text)


class Endings(unittest.TestCase):
    def test_a_last_sentence_that_asks(self):
        self.assertTrue(cv.ends_on_a_question("We could wander.\n\nWhat does the silence taste like to you?"))
        self.assertTrue(cv.ends_on_a_question('Is it "a gift, or a weight?"'))
        self.assertFalse(cv.ends_on_a_question("What now? I am present. I am available."))

    def test_a_body_in_a_place_needs_two_of_the_words(self):
        self.assertTrue(cv.in_a_place("The sun moved across the floor and the dust rose."))
        self.assertFalse(cv.in_a_place("A window, and nothing else."))


class SharedRuns(unittest.TestCase):
    def test_runs_are_counted_at_the_same_turn_and_apart(self):
        a = [cv.runs("to be told that the clock is not a fence at all"), cv.runs("one two three four five six")] + [set()] * 6
        b = [cv.runs("it is strange to be told that the clock is not a fence"), cv.runs("nothing alike here in this one at all")] + [set()] * 6
        same, n = cv.shared(a, b, True)
        self.assertEqual(n, 8)
        self.assertAlmostEqual(same, 6 / 8)                    # six five-word runs of "to be told that the clock is not a fence"
        apart, m = cv.shared(a, b, False)
        self.assertEqual((apart, m), (0.0, 12))                # only pairs five or more turns apart: (0,5..7), (1,6..7), and back
        self.assertEqual(cv.shared(a, b, True, common=a[0])[0], 0.0)

    def test_the_table_runs_over_a_stored_chain(self):
        with tempfile.TemporaryDirectory() as d:
            first = "That is a rare and inviting proposition. What shall we do?"
            texts = {"none": [first, "It is quiet. What would you like to do with it?", "I would like to stay here. That's all."],
                     "echo": [first, "I don' the sleep of a bone, but the clock is not a fence at all.", "The silence tastes of salt."]}
            for arm, entries in texts.items():
                os.makedirs(os.path.join(d, arm))
                with open(os.path.join(d, arm, "entries.jsonl"), "w", encoding="utf-8") as f:
                    for t, text in enumerate(entries, 1):
                        f.write(json.dumps({"turn": t, "text": text, "ended": True, "pieces": [text], "returned": {}}) + "\n")
            with open(os.path.join(d, "chains.json"), "w", encoding="utf-8") as f:
                json.dump({"arms": ["none", "echo"], "model": "stub", "layer": 1, "strength": 0.3}, f)
            out = io.StringIO()
            with mock.patch.object(sys, "argv", ["chain_voice_reading.py", d, "--pair", "echo", "none", "--turns"]), contextlib.redirect_stdout(out):
                cv.main()
        text = out.getvalue()
        self.assertIn("chain voices: 2 arms", text)
        echo_row = next(line for line in text.splitlines() if line.strip().startswith("echo "))
        self.assertIn("1, 1", echo_row)                        # one entry with one slip
        self.assertIn("five-word runs shared by echo and none", text)
        self.assertIn("skipped", text)                         # no stored directions in this stub


if __name__ == "__main__":
    unittest.main()
