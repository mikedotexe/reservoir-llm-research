"""Scope's writer receipts, without a model, MLX runtime or live server."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop" / "ReservoirScope" / "layer_writer"))

from ollama_beneath import STATUS_TURN_LIMIT, Writer, _intervention, _reply_receipt, _status_turn  # noqa: E402


class BeneathStatusTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.writer = w = Writer.__new__(Writer)
        w.record = Path(temp.name)
        w.session = None
        w.status_lock = threading.Lock()
        w.a = SimpleNamespace(name="local:test", model="private-path", engine="six", source="own",
                              coupling="coupled", replicate=0, cap=0.145)
        w.use_lmhead_crystal = False
        w.lmhead_rt = None
        w.world_mode = "off"
        w.world_actions = False
        w.push_layer, w.read_layer = 25, 34
        w.writing_turn = None
        w.nu = 2.0
        w.mu_push = np.zeros(2)
        w.env = SimpleNamespace(tokenizer=SimpleNamespace(encode=lambda text, **kw: [1]))
        w.NM = SimpleNamespace(
            render=lambda env, messages: [1, 2, 3],
            write=Mock(return_value={"text": "  raw decode  ", "tokens": 2, "states": [], "ended": False}),
            kept_text=lambda result: "  kept H₂O  ",
            read_ids=lambda env, ids, layers: {layer: np.array([[0.0, 1.0]]) for layer in layers},
        )
        w._make_bridge = lambda cfg: SimpleNamespace(
            fill=np.zeros(6),
            compose=lambda: {"direction": [1.0, 0.0], "strength": 0.125, "amplitude": 0.8,
                             "sources": {}, "fillsPct": [10.0] * 6},
            advance=lambda trace: np.zeros((6, 10)),
        )
        self.body = {"model": w.a.name, "messages": [{"role": "user", "content": "private prompt"}],
                     "options": {"seed": 2**64 - 1}}

    def test_open_page_requires_a_continuous_writer(self):
        w = self.writer
        self.assertEqual(w._build_status(None)["open_page"], 0)
        w.chat_lock = threading.Lock()
        with self.assertRaises(ValueError):
            w.chat(dict(self.body, open_page=1))
        w.a.engine = "chronotope3d"
        self.assertEqual(w._build_status(None)["open_page"], 1)

    def test_saved_proof_is_for_returned_text_and_is_preserved_on_resume(self):
        w = self.writer
        response = w._chat_locked(self.body)
        reply = response["message"]["content"]
        self.assertEqual(reply, "kept H2O")
        receipt = w.status()["per_turn"][0]
        self.assertEqual(receipt["reply_sha256"], hashlib.sha256(reply.encode()).hexdigest())
        self.assertEqual(receipt["seed"], 2**31 - 1)
        self.assertGreater(receipt["recorded_at_ms"], 0)
        self.assertEqual(receipt["served_name"], "local:test")
        self.assertEqual(receipt["intervention"], "layers")
        self.assertEqual(receipt["layer_strength"], 0.125)
        np.testing.assert_allclose(w.NM.write.call_args.kwargs["lean"], [0.25, 0])
        path = w.session["file"]
        stored = json.loads(path.read_text())
        self.assertEqual(stored["text"], "raw decode")
        self.assertEqual(stored["reply_sha256"], receipt["reply_sha256"])
        w.resume_session(path)
        self.assertEqual(w.status()["per_turn"], [receipt])

    def resume_chronotope(self, rows, *, crystal=True):
        w = self.writer
        w.a.engine = "chronotope3d"
        w.use_lmhead_crystal = crystal
        w.lmhead_rt = Mock() if crystal else None
        w.mu_read = np.zeros(2)
        bridge = SimpleNamespace(fill=np.zeros(6), lock=threading.Lock(), last_telemetry={},
                                 wall_ticks=0, metabolic_tau=0.0, advance=Mock(), absorb=Mock())
        w._make_bridge = lambda cfg: bridge
        path = w.record / "writer.jsonl"
        transcript = "".join(json.dumps({"turn": i, **row}) + "\n" for i, row in enumerate(rows, 1))
        path.write_text(transcript)
        w.resume_session(path)
        self.assertEqual(path.read_text(), transcript)
        return bridge

    @staticmethod
    def chrono_row(reply, *, note=None, gestures=(), gate=0.0, enabled=True):
        # The continuous writer saves every returned string in both fields.
        return {
            "text": reply, "kept_text": reply, "engine": "chronotope3d",
            "geometry": {"custom_note_injected": note, "inline_gestures": list(gestures)},
            "underneath": {"lmhead_crystal": {"enabled": enabled},
                           "after_response": {"kerr_gate_produced": gate}},
        }

    def test_resume_restores_notes_before_only_the_accepted_keeps(self):
        first = "The garden gate was **orange** all winter. [keep]"
        second = "The train leaves for **London** each Thursday. [keep]"
        notes = ["The garden gate is **green**.", "Station name **Elm**.", "Ordinary note", "Last note"]
        rows = [
            self.chrono_row(first, note=notes[0]),  # a literal marker without a recorded gesture
            self.chrono_row(second, note=notes[1], gestures=["keep", "rest"]),
            self.chrono_row("…", note=notes[2], gestures=["keep"], gate=None),
            self.chrono_row("This fallback looks like **ordinary** prose now.", note=notes[3],
                            gestures=["keep"], gate=None),
        ]
        bridge = self.resume_chronotope(rows)
        w = self.writer
        bank = w.session["full_crystal"]
        self.assertEqual(w.lmhead_rt.etch_bold_identifiers_h6.call_args_list, [
            call(bank, notes[0], max_spans=6), call(bank, notes[1], max_spans=6),
            call(bank, second, max_spans=4),
            call(bank, notes[2], max_spans=6), call(bank, notes[3], max_spans=6),
        ])
        self.assertEqual(w.session["recent_human_notes"], notes[-3:])
        self.assertEqual(w.lmhead_rt.replay_text_into_habit_h1.call_args_list, [call(bank, first), call(bank, second)])
        self.assertEqual([c.kwargs["explicit_keep"] for c in bridge.absorb.call_args_list], [False, True])
        self.assertEqual([c.kwargs["etch_multiplier"] for c in bridge.absorb.call_args_list], [1.0, 1.45])
        self.assertNotIn(notes[-1], json.dumps(w.status()))

    def test_resume_respects_original_brief_turn_setting(self):
        brief = self.chrono_row("[rest]")
        brief["underneath"]["after_response"].update(allow_brief_turns=True, reply_accepted=True)
        bridge = self.resume_chronotope([brief, self.chrono_row("No.")])
        bridge.absorb.assert_called_once()
        self.assertEqual(bridge.absorb.call_args.kwargs["prose_text"], "[rest]")
        self.writer.lmhead_rt.etch_bold_identifiers_h6.assert_not_called()

    def test_resume_requires_evidence_for_episodic_replies(self):
        row = self.chrono_row("The sky was **purple** at dusk today.", gestures=["keep"])
        unknown = {"lmhead_crystal": {"enabled": True}, "after_response": {}}
        disabled = self.chrono_row("The river ran **west** until summer.", gestures=["keep"],
                                   note="A private **note**.", enabled=False)
        for variant in (
            {"underneath": unknown}, {"underneath": {}}, {"underneath": {"lmhead_crystal": True}},
            {"geometry": {"inline_gestures": "keep"}},
            {"text": "conflicting text"}, {"reply_sha256": "invalid"}, {"hesitation_mean": 0.01},
            {"engine": "torus3d"}, disabled,
        ):
            with self.subTest(variant=variant):
                self.resume_chronotope([{**row, **variant}])
                self.writer.lmhead_rt.etch_bold_identifiers_h6.assert_not_called()

    def test_resume_retains_the_note_even_without_a_crystal(self):
        note = "The tide turns at **noon**."
        self.resume_chronotope([self.chrono_row("…", note=note, gate=None)], crystal=False)
        self.assertEqual(self.writer.session["recent_human_notes"], [note])

    def test_resume_uses_recorded_acceptance_even_when_gate_is_not_reported(self):
        first = "Flight paths converge above **Boston** in winter."
        second = "The radio tower went **silent** at dawn."
        rows = [self.chrono_row(text, gestures=["keep"]) for text in (first, second)]
        for row, accepted in zip(rows, (True, False)):
            row["underneath"]["after_response"] = {"reply_accepted": accepted}
        self.resume_chronotope(rows)
        w = self.writer
        w.lmhead_rt.etch_bold_identifiers_h6.assert_called_once_with(w.session["full_crystal"], first, max_spans=4)

    def test_placebo_keeps_composed_strength_in_transcript_only(self):
        w = self.writer
        w.a.source = "none"
        w._chat_locked(self.body)
        self.assertIsNone(w.NM.write.call_args.kwargs["lean"])
        self.assertEqual(w.status()["intervention"], "none")
        self.assertEqual(w.status()["per_turn"][0]["intervention"], "none")
        self.assertFalse(w.status()["per_turn"][0]["applied"])
        self.assertEqual(w.status()["strengths"], [0.0])
        self.assertEqual(json.loads(w.session["file"].read_text())["strength"], 0.125)

    def test_configured_crystal_does_not_imply_it_ran_or_pushed_a_layer(self):
        w = self.writer
        w.a.engine = "chronotope3d"
        w.use_lmhead_crystal = True
        self.assertEqual(w._build_status(None)["intervention"], "layers")
        w.lmhead_rt = object()
        self.assertEqual(w._build_status(None)["served_name"], "local:test")
        self.assertEqual(w._build_status(None)["intervention"], "output")
        nominal = {"turn": 2, "strength": 0.12, "applied": True}
        quiet = _status_turn({**nominal, **_intervention(False, 0.0, 0.0)})
        self.assertEqual(quiet["intervention"], "none")
        self.assertFalse(quiet["applied"])
        out = _status_turn({**nominal, **_intervention(True, 0.0, 0.0)})
        self.assertEqual(out["intervention"], "output")
        self.assertTrue(out["applied"])
        self.assertEqual(out["strength"], 0.0)
        self.assertNotIn("layer_strength", out)
        read_only = _status_turn({**nominal, **_intervention(False, 0.0, 1.2)})
        self.assertEqual(read_only["intervention"], "layers")
        self.assertTrue(read_only["applied"])
        self.assertEqual(read_only["layer_strength"], 0.0)
        self.assertEqual(read_only["read_amplitude"], 1.2)

    def test_legacy_continuous_replies_require_evidence(self):
        record = {"turn": 4, "applied": True, "strength": 0.05, "text": "reply", "kept_text": "reply",
                  "engine": "chronotope3d", "at": "2026-01-01T00:00:00.125+00:00",
                  "underneath": {"lmhead_crystal": {"enabled": True}}}
        receipt = _status_turn(record)
        self.assertEqual(receipt["reply_sha256"], hashlib.sha256(b"reply").hexdigest())
        self.assertEqual(receipt["recorded_at_ms"], 1767225600125)
        self.assertNotIn("intervention", receipt)
        self.assertNotIn("reply_sha256", _status_turn({**record, "kept_text": "different"}))
        self.assertNotIn("recorded_at_ms", _status_turn({**record, "at": "unknown"}))
        record["underneath"]["after_response"] = {"lmhead_pivots": [{"sampled": "private"}]}
        self.assertEqual(_status_turn(record)["intervention"], "output")

    def test_long_status_keeps_latest_geometry_without_reply_or_diagnostic_prose(self):
        w = self.writer
        w.new_session()
        total = STATUS_TURN_LIMIT + 20
        geom = {"custom_note_injected": "private note", "crystallized_landmark": "private excerpt",
                "last_action": {"kind": "etch", "raw": "private command"},
                "last_reconsolidation": {"reconsolidated": True, "breath": 3, "matched_snippet": "private"},
                "last_rest": {"rested": True, "rest_ticks": 45}, "planet_positions": [[1, 2, 3]],
                "sensory_cortex_meta": {"why": "private thought"}}
        record = {**_reply_receipt("private reply", w.a.name, 42), "engine": "chronotope3d",
                  "text": "private reply", "geometry": geom, "underneath": {"full": "private" * 1024},
                  "action": geom["last_action"], "strength": 0.06, "intervention": "output"}
        w.session.update(dirs=[None] * total, latest_geometry=geom,
                         per_turn=[_status_turn({**record, "turn": n + 1}) for n in range(total)])
        status = w._build_status(w.session)
        self.assertEqual(status["turns"], total)
        self.assertEqual(len(status["per_turn"]), STATUS_TURN_LIMIT)
        self.assertEqual(status["per_turn"][-1]["turn"], total)
        self.assertEqual(status["per_turn"][0]["geometry"]["last_reconsolidation"]["breath"], 3)
        self.assertEqual(status["latest_geometry"]["planet_positions"], [[1, 2, 3]])
        self.assertNotIn("private", json.dumps(status))
        self.assertLess(len(json.dumps(status)), 1024 * 1024)
        self.assertIn("private", record["geometry"]["last_reconsolidation"]["matched_snippet"])
