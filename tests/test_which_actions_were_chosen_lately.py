"""probes/which_actions_were_chosen_lately.py: the NEXT line it takes, the verb, the file's day, and one scan."""
import contextlib
import datetime as dt
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes"))
import which_actions_were_chosen_lately as wa


class TheLineAndTheVerb(unittest.TestCase):
    def test_the_last_next_line_outside_code_fences_is_taken(self):
        text = "First thought.\nNEXT: SEARCH tides\n\n```\nNEXT: RUN_PYTHON x\n```\nMore.\n**NEXT: READ_MORE**<end_of_turn>\n"
        self.assertEqual(wa.verb(wa.last_next(text)), "READ_MORE")
        self.assertIsNone(wa.last_next("No choice here.\n```\nNEXT: REST\n```\n"))

    def test_the_verb_is_the_first_word_cleaned(self):
        self.assertEqual(wa.verb("`INTROSPECT` astrid:llm 400"), "INTROSPECT")
        self.assertEqual(wa.verb("speak — to continue"), "SPEAK")
        self.assertEqual(wa.verb("<END_OF_TURN>"), "(empty)")

    def test_a_file_name_gives_its_day_and_kind(self):
        self.assertEqual(wa.day_of("introspect_2026-10-30T10-41-30.634955.txt"), dt.date(2026, 10, 30))
        self.assertEqual(wa.day_of("aspiration_longform_1793381649.txt"), dt.date(2026, 10, 30))      # UTC unix seconds
        self.assertIsNone(wa.day_of("metadata"))
        self.assertEqual(wa.kind_of("!daydream_longform_1793381649.txt"), "daydream_longform")       # the hand flag is ignored
        self.assertEqual(wa.kind_of("introspect_2026-10-30T10-41-30.634955.txt"), "introspect")


class OneScan(unittest.TestCase):
    def test_only_the_live_folder_is_read_and_counts_are_by_month(self):
        with tempfile.TemporaryDirectory() as root:
            live = os.path.join(root, wa.MINIME)
            os.makedirs(os.path.join(live, "archive"))
            files = {"moment_2026-10-29T09-00-00.000001.txt": "Quiet.\nNEXT: REST\n",
                     "moment_2026-10-30T09-00-00.000001.txt": "Again.\nNEXT: REST\n",
                     "introspect_2026-10-30T10-00-00.000001.txt": "Reading.\nNEXT: INTROSPECT minime:esn 200\n",
                     "notice_2026-10-30T11-00-00.000001.txt": "No choice written.\n"}
            for name, body in files.items():
                with open(os.path.join(live, name), "w", encoding="utf-8") as f:
                    f.write(body)
            with open(os.path.join(live, "archive", "moment_2026-09-01T09-00-00.000001.txt"), "w", encoding="utf-8") as f:
                f.write("Old.\nNEXT: SEARCH\n")
            rows = wa.scan(live)
            self.assertEqual(len(rows), 4)                                                   # the archive is not read
            self.assertEqual(sorted(v for _, _, v in rows if v), ["INTROSPECT", "REST", "REST"])
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                wa.report("minime", rows, months=2, top=5)
            text = out.getvalue()
            self.assertIn("4 dated files in the live folder, 2026-10-29 to 2026-10-30; 3 carry a NEXT line", text)
            self.assertIn("REST 2 (67%)", text)
            self.assertIn("aliases not applied", text)


if __name__ == "__main__":
    unittest.main()
