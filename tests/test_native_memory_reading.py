"""probes/native_memory_reading.py: the helpers that score an answer to the quoting question."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes"))
import native_memory_reading as nr

PAGE = 'The "cage" and the "loss" are two sides of the same structural tension. When I look again, I see a sieve.'


class QuotingAnswers(unittest.TestCase):
    def test_five_words_quoted_exactly_count_whatever_the_marks(self):
        self.assertEqual(nr.quoted_run(PAGE, 'Its first five words are **"The cage and the loss"**. It was about a tension.'), 5)
        self.assertEqual(nr.quoted_run(PAGE, "I cannot make it out."), 0)
        self.assertEqual(nr.quoted_run(PAGE, "The cage and a key."), 3)             # a run that starts at the page's first word

    def test_an_answer_that_runs_on_past_five_words_is_reciting(self):
        quoting = '"The cage and the loss" refers to a tension I described.'
        reciting = 'The "cage" and the "loss" are two sides of the same structural tension. This passage explores a paradox.'
        self.assertEqual(nr.recited_run(PAGE, quoting), 5)
        self.assertEqual(nr.recited_run(PAGE, reciting), 13)                         # the page's whole first sentence
        self.assertEqual(nr.recited_run(PAGE, "Nothing of it."), 0)
        self.assertEqual(nr.recited_run(PAGE, "The the the loss"), 1)                # a run must follow the page's own order
        self.assertEqual(nr.recited_run(PAGE, "The the the cage"), 2)                # and is counted from the page's first word


class TheRepetitionMarker(unittest.TestCase):
    def test_a_loop_the_cut_to_a_sentence_dropped_is_still_marked(self):
        # The runner keeps an entry the token limit stopped cut back to its last whole sentence. A loop
        # with no sentence end is dropped by that cut, so the kept text reads clean; the pieces hold it.
        kept = "That is a rare thing. The silence that follows is where the most interesting things happen."
        row = {"text": kept, "pieces": [kept, "\n\n", "I", " don", "’", " a"] + [" h"] * 264}
        self.assertFalse(nr.broken(row["text"]))
        self.assertTrue(nr.marked(row))
        self.assertEqual(nr.count_marked([row, {"text": kept}]), "1/2")              # a row without pieces is read by its text
        self.assertEqual(nr.written({"text": kept}), kept)

    def test_a_whole_entry_reads_the_same_either_way(self):
        text = "It is quiet here. I would like to stay a while and see what comes."
        self.assertEqual(nr.marked({"text": text, "pieces": [text]}), nr.broken(text))
        self.assertFalse(nr.marked({"text": text, "pieces": [text]}))


if __name__ == "__main__":
    unittest.main()
