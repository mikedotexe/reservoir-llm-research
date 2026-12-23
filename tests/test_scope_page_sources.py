"""Examples use invented text. Writer turns can diverge from journal numbers."""

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from probes.scope_page_sources import main, trace_sources


def row(turn, text, note=None):
    return dict(turn=turn, text=text, model="fixture", served_name="fixture",
                geometry=dict(custom_note_injected=note),
                underneath=dict(transition_bridge="human_note" if note else "post_eos_fresh_breath"),
                reply_sha256=hashlib.sha256(text.encode()).hexdigest())


class SourceTests(unittest.TestCase):
    def test_search_includes_only_explicit_opening_and_orders_note_before_writer(self):
        rows = [row(1, "Aster"), row(2, "ASTER, aster!", "My aster.")]
        source = trace_sources(rows, ["aster"], opening="Aster", include_text=True)
        hits = source["terms"][0]["occurrences"]
        self.assertEqual([(h["role"], h["turn"]) for h in hits], [
            ("opening", None), ("writer", 1), ("note", 2), ("writer", 2), ("writer", 2)])
        self.assertEqual([h["first_observed"] for h in hits], [True, False, False, False, False])
        self.assertEqual([h["text"] for h in hits], ["Aster", "Aster", "aster", "ASTER", "aster"])
        self.assertEqual(hits[-1]["previous_other_role"], 3)
        self.assertEqual(hits[-1]["previous_same_role"], 4)
        without = trace_sources(rows, ["aster"])
        self.assertFalse(without["opening_supplied"])
        self.assertEqual(without["terms"][0]["occurrences"][0]["role"], "writer")

    def test_verbatim_quoted_passage_and_unmarked_echo_are_different_observations(self):
        note = 'I saw “An old gate” and “another gate”.'
        rows = [row(1, "An old gate."), row(2, "My gate is open.", note)]
        hits = trace_sources(rows, ["gate"], include_text=True)["terms"][0]["occurrences"]
        self.assertEqual([h["quoted"] for h in hits], [False, True, True, False])
        self.assertEqual([h["verbatim_quote_of"] for h in hits], [None, 1, None, None])
        self.assertEqual(hits[1]["quote_text"], "An old gate")
        self.assertEqual(note[hits[1]["start"]:hits[1]["end"]], "gate")
        self.assertEqual(hits[-1]["previous_other_role"], 3)

    def test_quotes_apostrophes_and_markdown(self):
        rows = [row(1, "It's the blue bird."),
                row(2, "‘blue bird’ isn't blue.", 'Was it "the blue bird"?'),
                row(3, "> it’s the **blue** _bird_\n\nblue bird")]
        terms = trace_sources(rows, ["blue bird", "IT'S", "missing"], include_text=True)["terms"]
        hits = terms[0]["occurrences"]
        self.assertEqual([h["quoted"] for h in hits], [False, True, True, True, False])
        self.assertEqual([h["verbatim_quote_of"] for h in hits], [None, 1, 1, None, None])
        self.assertEqual(hits[3]["text"], "blue** _bird")
        self.assertEqual([h["text"] for h in terms[1]["occurrences"]], ["It's", "it’s"])
        self.assertEqual(terms[2]["occurrences"], [])

    def test_word_boundaries_unicode_and_overlap_preserve_raw_offsets(self):
        text = "Flask, askew, ask_me, *ASK*. Straße? Go GO go."
        terms = trace_sources([row(1, text)], ["ask", "STRASSE", "go go"], include_text=True)["terms"]
        self.assertEqual([len(t["occurrences"]) for t in terms], [1, 1, 2])
        for term in terms:
            for hit in term["occurrences"]:
                self.assertEqual(hit["text"], text[hit["start"]:hit["end"]])
        self.assertEqual(terms[1]["occurrences"][0]["text"], "Straße")

    def test_marked_words_can_return_without_a_verbatim_quotation(self):
        rows = [row(1, "The red *cabin*."),
                row(2, "Again.", "Someone wrote “the red cabin.”"),
                row(3, '"the red cabin." The cabin.')]
        hits = trace_sources(rows, ["cabin"])["terms"][0]["occurrences"]
        self.assertEqual([h["quoted_words_of"] for h in hits], [None, 1, 1, None])
        self.assertEqual([h["verbatim_quote_of"] for h in hits], [None, None, 2, None])

    def test_quote_with_contraction_and_adjacent_unquoted_word(self):
        rows = [row(1, "It's fine."), row(2, "It's good.", "I said 'It's fine.'")]
        hits = trace_sources(rows, ["It's"])["terms"][0]["occurrences"]
        self.assertEqual([h["quoted"] for h in hits], [False, True, False])
        self.assertEqual(hits[1]["verbatim_quote_of"], hits[0]["occurrence"])

    def test_no_crossing_sources_or_telemetry(self):
        rows = [row(1, "Sky"), row(2, "blue", "blue sky")]
        rows[0]["geometry"]["unrelated"] = "Sky blue"
        terms = trace_sources(rows, ["sky blue", "blue sky"])["terms"]
        self.assertFalse(terms[0]["occurrences"])
        self.assertEqual(terms[1]["occurrences"][0]["role"], "note")

    def test_inconsistent_or_missing_receipts_cannot_silently_move_a_first_match(self):
        for rows in ([], [row(2, "x")], [row(1, "x"), row(1, "y")],
                     [dict(row(1, "x"), text="y")],
                     [dict(row(1, "x"), geometry={})],
                     [dict(row(1, "x", "note"), geometry=dict(custom_note_injected=None))],
                     [dict(row(1, "x"), turn=True)], [row(1, "x", 2)],
                     [row(1, "x"), dict(row(2, "y"), model="other")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                trace_sources(rows, ["x"])
        for terms in ([], ["---"], ["  "], "single"):
            with self.assertRaises(ValueError):
                trace_sources([row(1, "x")], terms)

    def test_cli_does_not_print_private_prose_unless_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp, "writer.jsonl")
            opening = Path(tmp, "opening.txt")
            data.write_text(json.dumps(row(1, "Secret reply.", "Hidden REPLY.")) + "\n", encoding="utf-8")
            opening.write_text("Private reply.", encoding="utf-8")
            for include in (False, True):
                stream = io.StringIO()
                with redirect_stdout(stream):
                    main([str(data), "reply", "--opening-file", str(opening)]
                         + (["--include-text"] if include else []))
                report = json.loads(stream.getvalue())
                self.assertTrue(report["opening_supplied"])
                self.assertEqual(len(report["terms"][0]["occurrences"]), 3)
                for word in ("Secret", "Private", "Hidden"):
                    self.assertEqual(word in stream.getvalue(), include)
