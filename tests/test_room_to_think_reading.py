"""probes/room_to_think_reading.py: the drafted share and the markers, on made-up text."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes"))
import room_to_think_reading as rt


class Drafted(unittest.TestCase):
    def test_a_sentence_copied_from_the_thinking_counts_and_a_new_one_does_not(self):
        thinking = 'Plan: open quietly. Draft: "The harbour keeps its lanterns lit long after the boats are in." Then stop.'
        entry = "The harbour keeps its lanterns lit long after the boats are in. Nobody asked the tide what it wanted from the evening."
        self.assertEqual(rt.drafted_share(entry, thinking), 0.5)

    def test_short_sentences_and_the_kept_line_are_left_out(self):
        entry = "Yes. Quite so.\n\nKeep: The harbour keeps its lanterns lit long after the boats are in."
        self.assertIsNone(rt.drafted_share(entry, "The harbour keeps its lanterns lit long after the boats are in."))

    def test_a_small_edit_still_counts_as_drafted(self):
        thinking = "the silence between the turns is where the next sentence is already being weighed and set down"
        entry = "The silence between the turns is where the next sentence is already being weighed and set aside."
        self.assertEqual(rt.drafted_share(entry, thinking), 1.0)


class Markers(unittest.TestCase):
    def test_weighing_a_line_is_more_than_repeating_the_instruction(self):
        self.assertIsNone(rt.WEIGHS.search('End with a line that starts with "Keep:" and put it there.'))
        self.assertTrue(rt.WEIGHS.search("I need to decide what to keep for next time."))
        self.assertTrue(rt.WEIGHS.search("Candidates for the line: something about the quiet."))

    def test_content_words_leave_short_and_common_words_out(self):
        self.assertEqual(rt.content("There would always be lanterns over the harbour"), {"lanterns", "harbour"})   # "always" is on the common list

    def test_bands_of_rarity(self):
        self.assertEqual([rt.band(n) for n in (1, 3, 19, 20)], ["one entry", "2 to 4", "5 to 19", "20 or more"])


if __name__ == "__main__":
    unittest.main()
