"""research/arms/meet.py: two kept-line writers who may exchange a line, with a stand-in for the model."""
import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research", "arms"))
import meet  # noqa: E402

CONFIG = {"format": "meet-v0", "name": "pair", "model": "stand-in", "endpoint": "http://127.0.0.1:11434", "seed": 7,
          "options": {"temperature": 0.7}, "think": False, "system": "standing text", "invitation": "the note",
          "writers": [{"name": "a", "start_line": "a begins here"}, {"name": "b", "start_line": None}],
          "ask_at": 2, "max_turns": 6, "pace_seconds": 0}


def lines_of(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def reply(keep=None, meet_answer=None, send=None):
    return "An entry.\n" + (f"Keep: {keep}\n" if keep else "") + (f"Send: {send}\n" if send else "") + (f"Meet: {meet_answer}\n" if meet_answer else "")


class Channel(unittest.TestCase):
    def setUp(self):
        self.c = json.loads(json.dumps(CONFIG))
        self.s = meet.new_state(self.c)

    def turn(self, a, b):
        sent = {n: meet.message(self.c, self.s, n) for n in ("a", "b")}
        self.s = meet.advance(self.c, self.s, {"a": a, "b": b})
        return sent

    def test_before_the_asking_each_writer_sees_only_its_own_line(self):
        sent = self.turn(reply("a1"), reply("b1"))
        self.assertEqual(sent["a"][0], "The line you kept last time:\n\na begins here\n\nthe note")
        self.assertEqual(sent["b"][0], "the note")
        self.assertEqual(self.s["channel"], "unasked")

    def test_both_say_yes_and_lines_pass_a_turn_later(self):
        self.turn(reply("a1"), reply("b1"))
        sent = self.turn(reply("a2", "yes"), reply("b2", "Yes."))
        self.assertIn(meet.ASK, sent["a"][0])
        self.assertIn(meet.ASK, sent["b"][0])
        self.assertEqual(self.s["channel"], "open")
        sent = self.turn(reply("a3", send="from a, turn 3"), reply("b3", send="from b, turn 3"))
        self.assertIn(meet.OPEN, sent["a"][0])
        self.assertNotIn("A line the other writer sent you", sent["a"][0], "nothing has been sent yet")
        self.assertNotIn(meet.ASK, sent["a"][0])
        sent = self.turn(reply("a4", send="from a, turn 4"), reply("b4"))
        self.assertIn("A line the other writer sent you:\n\nfrom b, turn 3", sent["a"][0])
        self.assertIn("The line you kept last time:\n\na3", sent["a"][0])
        self.assertEqual(sent["a"][1], "from b, turn 3")
        self.assertIn("A line the other writer sent you:\n\nfrom a, turn 3", sent["b"][0])
        sent = self.turn(reply("a5"), reply("b5"))
        self.assertIn("from a, turn 4", sent["b"][0])
        self.assertNotIn("A line the other writer sent you", sent["a"][0], "b sent nothing on turn 4")

    def test_one_no_and_nothing_passes_and_each_is_told_once(self):
        self.turn(reply("a1"), reply("b1"))
        self.turn(reply("a2", "yes"), reply("b2", "no"))
        self.assertEqual(self.s["channel"], "closed")
        sent = self.turn(reply("a3", send="ignored"), reply("b3"))
        self.assertIn("you said yes and the other writer said no, so no lines are passed", sent["a"][0])
        self.assertIn("you said no and the other writer said yes, so no lines are passed", sent["b"][0])
        self.assertNotIn(meet.ASK, sent["a"][0])
        sent = self.turn(reply("a4"), reply("b4"))
        self.assertNotIn("no lines are passed", sent["a"][0])
        self.assertNotIn("A line the other writer sent you", sent["b"][0])
        self.assertEqual(sent["a"][0], "The line you kept last time:\n\na3\n\nthe note")

    def test_the_one_who_answered_waits_and_silence_closes_after_three_askings(self):
        self.turn(reply("a1"), reply("b1"))
        self.turn(reply("a2", "yes"), reply("b2"))
        self.assertEqual(self.s["channel"], "asked")
        sent = self.turn(reply("a3"), reply("b3", "I am not sure"))
        self.assertIn("You answered yes", sent["a"][0])
        self.assertIn(meet.ASK, sent["b"][0])
        self.turn(reply("a4"), reply("b4"))
        self.assertEqual(self.s["channel"], "closed")
        sent = self.turn(reply("a5"), reply("b5"))
        self.assertIn("you said yes and the other writer gave no answer", sent["a"][0])
        self.assertIn("you gave no answer and the other writer said yes", sent["b"][0])

    def test_either_can_stop_it_and_the_other_is_told_once(self):
        self.turn(reply("a1"), reply("b1"))
        self.turn(reply("a2", "yes"), reply("b2", "yes"))
        self.turn(reply("a3", send="hello"), reply("b3", send="hello back"))
        self.turn(reply("a4", send="more"), reply("b4", meet_answer="no"))
        self.assertEqual(self.s["channel"], "closed")
        sent = self.turn(reply("a5"), reply("b5"))
        self.assertIn(meet.CLOSED_BY_OTHER, sent["a"][0])
        self.assertNotIn(meet.CLOSED_BY_OTHER, sent["b"][0])
        self.assertNotIn("A line the other writer sent you", sent["b"][0])
        sent = self.turn(reply("a6"), reply("b6"))
        self.assertNotIn(meet.CLOSED_BY_OTHER, sent["a"][0])

    def test_a_greeting_from_a_person_is_shown_once_to_both_above_the_note(self):
        self.c["greeting"] = {"turn": 1, "head": "A line from the person who wrote this note:", "line": "welcome, friends"}
        sent = self.turn(reply("a1"), reply("b1"))
        self.assertEqual(sent["b"][0], "A line from the person who wrote this note:\n\nwelcome, friends\n\nthe note")
        self.assertEqual(sent["a"][0], "The line you kept last time:\n\na begins here\n\nA line from the person who wrote this note:\n\n"
                                       "welcome, friends\n\nthe note")
        self.c["greetings"] = [{"turn": 3, "head": "A note about that line:", "line": "its sender is a person"}]
        sent = self.turn(reply("a2", "yes"), reply("b2", "yes"))
        self.assertNotIn("welcome, friends", sent["a"][0])
        self.assertNotIn("welcome, friends", sent["b"][0])
        self.assertNotIn("its sender", sent["a"][0])
        sent = self.turn(reply("a3"), reply("b3"))
        self.assertIn("A note about that line:\n\nits sender is a person\n\nthe note", sent["a"][0])
        self.assertIn("A note about that line:\n\nits sender is a person\n\nthe note", sent["b"][0])
        sent = self.turn(reply("a4"), reply("b4"))
        self.assertNotIn("its sender", sent["b"][0])

    def test_answers_are_read_strictly(self):
        self.assertEqual(meet.answer_of("text\n**Meet:** yes, gladly"), "yes")
        self.assertEqual(meet.answer_of("Meet: No."), "no")
        self.assertIsNone(meet.answer_of("Meet: I would like that"))
        self.assertIsNone(meet.answer_of("no line here"))


class Loop(unittest.TestCase):
    def test_a_run_is_recorded_and_resumes_where_it_stopped(self):
        calls = []

        def stand_in(endpoint, path, body=None, deadline=30):
            prompt = body["messages"][1]["content"]
            calls.append(prompt)
            who = "a" if ("a begins here" in prompt or re.search(r"kept last time:\n\na\d", prompt)) else "b"
            text = f"Entry.\nKeep: {who}{body['options']['seed']}"
            if meet.ASK in prompt:
                text += "\nMeet: yes"
            if meet.OPEN in prompt:
                text += f"\nSend: {who} sends on seed {body['options']['seed']}"
            return {"message": {"content": text}, "done_reason": "stop", "eval_count": 5}

        request, sleep = meet.ot.request, meet.time.sleep
        meet.ot.request, meet.time.sleep = stand_in, lambda s: None
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "pair.json")
                c = dict(CONFIG, max_turns=3)
                with open(path, "w") as f:
                    json.dump(c, f)
                out = os.path.join(folder, "out")
                args = type("A", (), {"config": path, "out": out, "max_hours": None, "quiet": True})
                meet.run(args)
                rows = {n: lines_of(os.path.join(out, n, "entries.jsonl")) for n in "ab"}
                self.assertEqual([len(rows[n]) for n in "ab"], [3, 3])
                self.assertEqual([r["channel"] for r in rows["a"]], ["unasked", "unasked", "open"])
                self.assertEqual(rows["a"][1]["meet"], "yes")
                self.assertIsNone(rows["a"][2]["shown_other"])
                self.assertTrue(rows["a"][2]["sent"].startswith("a sends"))
                with open(path, "w") as f:
                    json.dump(dict(c, max_turns=5), f)
                meet.run(args)
                rows = {n: lines_of(os.path.join(out, n, "entries.jsonl")) for n in "ab"}
                self.assertEqual([len(rows[n]) for n in "ab"], [5, 5])
                self.assertTrue(rows["b"][3]["shown_other"].startswith("a sends"))
                self.assertIn(rows["a"][2]["sent"], rows["b"][3]["prompt"])
                self.assertEqual(rows["a"][3]["kept"][0], "a")
                self.assertNotEqual(rows["a"][3]["sampling_seed"], rows["b"][3]["sampling_seed"])
                with open(os.path.join(out, "a", "arm.json")) as f:
                    self.assertEqual(json.load(f)["config"]["memory"], "kept-line")
                events = lines_of(os.path.join(out, "events.jsonl"))
                self.assertEqual([e["to"] for e in events if e["event"] == "channel"], ["open"])
                self.assertEqual([e["event"] for e in events].count("start"), 2)
        finally:
            meet.ot.request, meet.time.sleep = request, sleep


if __name__ == "__main__":
    unittest.main()
