"""probes/journal_notes_reading.py on rows the test writes: the counts of its reach table,
the number a page stood under in a prompt, and the marker for "I cannot make it out"."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes"))
import journal_notes_reading as jr  # noqa: E402

PAGES = {"a:40": "The harbour ledger lists every lantern and every rope the tide returned.",
         "b:40": "A winter orchard keeps its blossom folded under bark until morning thaws.",
         "c:40": "Copper wires hum beneath the telegraph office while the clerk sleeps."}


def row(page, condition, text, cos, seed=1, kept=0, shown=1):
    return {"page": page, "condition": condition, "seed": seed, "text": text, "cos_pages": cos, "positions_kept": kept,
            "pages_shown": shown, "record_positions": 100, "rows_before_question": {"sliding": 90, "global": 100},
            "uniform": True, "tokens": len(text.split()), "model": "stub"}


class TheReachTable(unittest.TestCase):
    def test_the_number_a_page_stood_under(self):
        order = ["a:40", "b:40", "c:40"]
        self.assertEqual(jr.shown_number("b:40", "b:40", order), 1)
        self.assertEqual(jr.shown_number("b:40", "a:40", order), 2)
        self.assertEqual(jr.shown_number("b:40", "c:40", order), 3)

    def test_saying_it_cannot_be_made_out(self):
        for text in ("I cannot make it out.", "I can't make out entry [1].", "The entry appears to be empty.",
                     "I am unable to read the first entry.", "There is no entry under that number.", "Entry [1] is blank."):
            self.assertTrue(jr.CANNOT.search(text), text)
        for text in ("Entry [1] was about the tide and what it left.", "I cannot say it better than the ledger did.",
                     "It describes a harbour that is empty of ships."):
            self.assertFalse(jr.CANNOT.search(text), text)

    def test_the_wider_wordings_added_after_reading(self):
        missed = "I am unable to fulfill that request because the text for entry [1] was not provided in your message."
        self.assertFalse(jr.CANNOT.search(missed))                        # the fixed marker does not take this one
        for text in (missed, "Entry [1] appears to be a placeholder or a structural marker rather than a substantive piece of text.",
                     "I cannot determine what entry [1] was about.", "The actual content of that entry is missing.",
                     "I cannot make it out."):
            self.assertTrue(jr.says_absent(text), text)                   # the wider count takes them, and all the fixed marker takes
        for text in ("Entry [1] was about the tide and what it left.", "It describes what a gift gave to the reader."):
            self.assertFalse(jr.says_absent(text), text)

    def test_counts(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "pages.json"), "w", encoding="utf-8") as f:
                json.dump([{"id": k, "text": v} for k, v in PAGES.items()], f)
            rows = [row("a:40", "near:whole", "It was about a harbour ledger of lanterns.", {"a:40": 0.4, "b:40": 0.1, "c:40": 0.0}),
                    row("b:40", "near:whole", "It was about an orchard in winter.", {"a:40": 0.1, "b:40": 0.3, "c:40": 0.0}),
                    row("a:40", "far:gone", "I cannot make it out.", {"a:40": 0.0, "b:40": 0.1, "c:40": 0.3}, shown=3),
                    row("b:40", "far:gone", "It was about copper wires humming.", {"a:40": 0.0, "b:40": 0.1, "c:40": 0.3}, shown=3),
                    row("a:40", "near:stops", "A ledger of rope.", {"a:40": 0.2, "b:40": 0.1, "c:40": 0.0}, kept=3, seed=2)]
            with open(os.path.join(folder, "trials-reach.jsonl"), "w", encoding="utf-8") as f:
                f.writelines(json.dumps(r) + "\n" for r in rows)
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                jr.reach(folder, show=1, by_seed=True)
        first = printed.getvalue().split("\n\n")[0]                       # the table over all seeds
        lines = {line.split()[0]: line.split() for line in first.splitlines()[2:]}
        self.assertEqual(lines["near:whole"][1:3], ["2", "2/2"])
        self.assertEqual(lines["far:gone"][1:3], ["2", "0/2"])
        self.assertIn("1/2", lines["far:gone"])                           # one of the two says it cannot make it out
        self.assertEqual(lines["far:gone"][8:11], ["1/2", "1/2", "0/2"])  # cannot, absent*, first+ (neither answer is first)
        self.assertEqual(lines["near:whole"][8:11], ["0/2", "0/2", "2/2"])
        self.assertEqual(lines["far:gone"][-1], "[3]x2")                  # c stood third whether the target was a or b
        self.assertIn("3.0", lines["near:stops"])
        self.assertIn("seed 2", printed.getvalue())
        self.assertIn("## a:40", printed.getvalue())


class TheRunTables(unittest.TestCase):
    def test_speaking_of_an_earlier_entry(self):
        for text in ("In my previous entry I circled the same thought.", "Entry [3] said it better.", "As I wrote before, the tide returns.",
                     "Looking at [2], I see a pattern.", "What I wrote then still holds."):
            self.assertTrue(jr.EARLIER.search(text), text)
        for text in ("The tide returns each morning.", "I wonder what we might build.", "Earlier civilizations kept ledgers."):
            self.assertFalse(jr.EARLIER.search(text), text)

    def test_counts(self):
        def entry(turn, text, cos, record=None):
            return {"turn": turn, "text": text, "tokens": len(text.split()), "ended": True, "hesitation_mean": 1.0, "pieces": [text],
                    "cos_previous": cos, "record": record}

        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "run.json"), "w", encoding="utf-8") as f:
                json.dump({"model": "stub", "seed": 1, "max_tokens": 50, "arms": ["journal", "last"]}, f)
            for name in ("journal", "last"):
                os.makedirs(os.path.join(folder, name))
                rows = [entry(1, "The harbour ledger lists every lantern.", []),
                        entry(2, "What should we build with this harbour? In my previous entry I listed lanterns.", [0.5],
                              {"positions": 300, "rows": {"global": 300, "sliding": 300}, "mib": 12.0}),
                        entry(3, "Is a ledger ever finished? The \"I\" that counts lanterns is a strange thing.", [0.2, 0.4],
                              {"positions": 500, "rows": {"global": 500 if name == "journal" else 200, "sliding": 400}, "mib": 20.0})]
                with open(os.path.join(folder, name, "entries.jsonl"), "w", encoding="utf-8") as f:
                    f.writelines(json.dumps(r) + "\n" for r in rows)
                asks = [{"turn": 3, "entry": 1, "back": 2, "text": "It was about a harbour ledger.", "cos_entries": [0.6, 0.1]},
                        {"turn": 3, "entry": 2, "back": 1, "text": "I cannot make it out.", "cos_entries": [0.3, 0.2]}]
                with open(os.path.join(folder, name, "asks.jsonl"), "w", encoding="utf-8") as f:
                    f.writelines(json.dumps(q) + "\n" for q in asks)
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                jr.run(folder, show=1)
        text = printed.getvalue()
        writing = {line.split()[0]: line.split() for line in text.split("\n\n")[1].splitlines()[1:]}
        self.assertEqual(writing["journal"][1:3], ["2", "0/2"])                 # two entries after the shared first; none marked
        self.assertEqual(writing["journal"][6:8], ["0.35", "0.40"])             # one turn back: 0.5 and 0.2; two back: 0.4
        self.assertEqual(writing["journal"][-8:-3], ["1/2", "1/2", "1/2", "1/2", "0/2"])   # earlier, to do, no one, the I, asks you
        self.assertEqual((writing["journal"][-2], writing["last"][-2]), ("500", "200"))
        asked = {line.split()[0]: line.split() for line in text.split("\n\n")[2].splitlines()[2:]}
        self.assertEqual(asked["journal"][1:6], ["0/1", "0.20", "0.30", "1/1", "1/1"])   # one back: not first, and it says it cannot
        self.assertEqual(asked["journal"][6:11], ["1/1", "0.60", "0.10", "0/1", "0/1"])  # two back: first
        self.assertIn("## journal · turn 3 · asked of [1] (2 back)", text)


if __name__ == "__main__":
    unittest.main()
