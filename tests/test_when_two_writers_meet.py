"""probes/when_two_writers_meet.py: the pair readings, on a made-up pair."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes"))
import when_two_writers_meet as tw


def pair(folder, a, b):
    for name, lines in (("a", a), ("b", b)):
        os.makedirs(os.path.join(folder, name))
        with open(os.path.join(folder, name, "entries.jsonl"), "w", encoding="utf-8") as f:
            for turn, (kept, sent, shown, reply) in enumerate(lines, 1):
                f.write(json.dumps({"turn": turn, "kept": kept, "sent": sent, "shown_other": shown, "reply": reply}) + "\n")
    with open(os.path.join(folder, "events.jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"event": "channel", "turn": 1, "answers": {"a": "yes", "b": "yes"}}) + "\n")
    return tw.load(folder)


class Readings(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.pair = pair(os.path.join(self.dir.name, "meet-made-up"),
                         [("The harbour keeps its lanterns lit.", None, None, "An entry."),
                          ("The harbour keeps its lanterns lit.", "Does the harbour remember the ships?", None, "An entry."),
                          ("The lanterns answer the tide.", "We are the lanterns of a harbour.", "The tide forgets every ship.", "The other writer speaks of the tide.")],
                         [("A field of winter barley.", None, None, "An entry."),
                          ("A field of winter barley.", "The tide forgets every ship.", None, "An entry."),
                          ("Does the harbour remember the ships?", "A barley field at night.", "Does the harbour remember the ships?", "Their line stays with me.")])

    def tearDown(self):
        self.dir.cleanup()

    def test_lines_that_share_a_content_word_are_found_by_turn(self):
        a, b = self.pair["writers"]["a"], self.pair["writers"]["b"]
        found, both = tw.shared_turns(tw.by_turn(a, "sent"), tw.by_turn(b, "sent"), range(1, 4))
        self.assertEqual(both, 2)                                   # no line was sent on turn 1
        self.assertEqual(found, [])                                 # "harbour" against "tide", then "lanterns" against "barley"
        found, _ = tw.shared_turns(tw.by_turn(a, "sent"), tw.by_turn(b, "kept"), range(1, 4))
        self.assertEqual(found, [(3, ["harbour"])])                 # the same turn's lines only: turn 2 has nothing in common

    def test_a_writers_line_counts_what_it_says(self):
        line = tw.writer_line("a", self.pair["writers"]["a"], 30)
        self.assertIn("kept 3, distinct 2, repeating the last 1", line)
        self.assertIn("sent 2", line)
        self.assertIn('begin "We" 1/2', line)
        self.assertIn("speaks of the other in 1/1", line)
        self.assertIn("takes up a word of the line it was shown on 1/1", line)   # "tide"

    def test_a_kept_line_the_other_sent_is_reported(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            tw.read(self.pair, 30)
        self.assertIn("one keeps a line the other sent on turns [3]", out.getvalue())
        self.assertIn('asked at turn 1, answers {"a": "yes", "b": "yes"}', out.getvalue())

    def test_a_word_is_counted_over_the_run_for_the_pair_and_for_a_writer_alone(self):
        import re
        self.assertEqual(tw.has(re.compile("harbour", re.I), ["The harbour keeps.", "", None, "A field."]), (1, 2))
        alone = os.path.join(self.dir.name, "alone")
        os.makedirs(alone)
        with open(os.path.join(alone, "entries.jsonl"), "w", encoding="utf-8") as f:
            for turn, kept in enumerate(["A harbour at dusk.", "Nothing of it.", "Nothing again."], 1):
                f.write(json.dumps({"turn": turn, "kept": kept}) + "\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            tw.word_over_the_run([self.pair], "harbour", [alone])
        text = out.getvalue()
        self.assertRegex(text, r"meet-made-up a\s+2/3 \(0\.67\)\s+2/2 \(1\.00\)")      # a keeps it twice and sends it twice
        self.assertRegex(text, r"meet-made-up b\s+1/3 \(0\.33\)\s+0/2 \(0\.00\)")
        self.assertRegex(text, r"the pairs together\s+3/6 \(0\.50\)\s+2/4 \(0\.50\)")
        self.assertRegex(text, r"alone: alone\s+1/3 \(0\.33\)\s+1/1 \(1\.00\)\s+0/1 \(0\.00\)")


if __name__ == "__main__":
    unittest.main()
