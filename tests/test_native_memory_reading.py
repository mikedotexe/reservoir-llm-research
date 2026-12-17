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


if __name__ == "__main__":
    unittest.main()
