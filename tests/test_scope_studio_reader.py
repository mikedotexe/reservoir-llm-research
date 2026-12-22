"""Reading a private trace must not leak prompts or trust journal markup."""

import hashlib
import unittest

from probes.scope_studio_reader import render


class StudioReaderTests(unittest.TestCase):
    def setUp(self):
        text = "<script>Hello</script>"
        self.receipt = dict(step=1, sampled_id=2, muted_id=3, lead_ids=[1])
        self.memory = dict(prefix_tokens=44, read_steps=3, learned_pages=2,
                           learned_examples=7, learned_draw_checks=3, learned_draw_changes=1)
        self.row = dict(
            turn=1, model="gemma", served_name="gemma-4", text=text,
            reply_sha256=hashlib.sha256(text.encode()).hexdigest(),
            geometry=dict(custom_note_injected="private user message"),
            underneath=dict(after_response=dict(one_invitation=1, open_page=1, learned_memory=1,
                            memory=self.memory, tokens=2, ended_by_eos=True,
                            learned_changed_draws=[self.receipt])),
        )

    def read(self):
        return render([self.row], lambda ids: "".join(["", "<script>", "Hello", "Goodbye"][i] for i in ids))

    def test_preserves_text_and_replay_without_exposing_the_note(self):
        html = self.read()
        for expected in ("&lt;script&gt;", "Draw 2", "Hello", "Goodbye", "Received a human note"):
            self.assertIn(expected, html)
        for forbidden in ("<script>", "private user message"):
            self.assertNotIn(forbidden, html)

    def test_only_matched_complete_measurements(self):
        self.memory["learned_draw_checks"] = 2
        self.assertIn("No complete paired comparison", self.read())
        self.assertNotIn("Goodbye", self.read())
        self.memory["learned_draw_checks"] = 3
        self.receipt["lead_ids"] = []
        with self.assertRaisesRegex(ValueError, "Misaligned"):
            self.read()
        self.row["text"] = "another response"
        with self.assertRaisesRegex(ValueError, "matching"):
            self.read()
