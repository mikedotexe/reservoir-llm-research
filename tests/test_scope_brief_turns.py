"""Which responses does the writer permit? No model or service needed."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop/ReservoirScope/layer_writer"))
import ollama_beneath as writer


class BriefTurnTests(unittest.TestCase):
    def test_first_readable_turn_may_be_brief(self):
        for text in ("No.", "I’m done.", "[rest]", "[quiet]", "(Stillness.)",
                     "There is nothing left to say.", "静かに。", "…"):
            with self.subTest(text=text):
                self.assertTrue(writer.is_torus_breath_poisoned(text, [], .5)[0])
                self.assertEqual(writer.is_torus_breath_poisoned(text, [], .05, allow_brief=True),
                                 (False, "ok"))
                self.assertFalse(writer.is_clean_seed_candidate(text, True, .5))

    def test_structural_failures_still_identified(self):
        for text in ("", "  ", "( )", "***EOF***of_thought***", "A voice. ***EOF***"):
            self.assertTrue(writer.is_torus_breath_poisoned(text, [], .5, allow_brief=True)[0])
        repeated = "Another sentence that repeats word for word without changing anything."
        self.assertTrue(writer.is_torus_breath_poisoned(repeated, [repeated], .5, allow_brief=True)[0])

    def test_allow_brief_keeps_nonempty_guard_only(self):
        self.assertEqual(writer._turn_guards(0, False, True, True), (True, False, 0.))
        for step in (1, 5, 6, 10, 35, 51):
            self.assertEqual(writer._turn_guards(step, True, True, True), (False, False, 0.))
        self.assertEqual(writer._turn_guards(8, False, True, True), (True, False, 0.))

    def test_standard_guards_reproduce_original_boundaries(self):
        for step in range(60):
            for short in (False, True):
                expected = 2.6 * (1. - step / 52.) if short and 6 <= step < 52 else 0.
                self.assertEqual(writer._turn_guards(step, True, short, False),
                                 (step < 6, step < 10, expected))

    def test_scripted_continuous_writer_can_pause_and_then_finish_in_one_word(self):
        self.run_loop("[rest]", "No.", commands=True, prompt="open")

    def test_literal_brackets_do_not_act_on_the_writer(self):
        for word in ("[keep]", "[rest]", "[recall]", "[listen]", "[quiet]", "[shift]"):
            with self.subTest(word=word):
                self.run_loop(word, commands=False, prompt="open")
                self.run_loop(word, commands=True, prompt="")

    def test_landmark_without_a_command_receipt_does_not_prioritize_or_strip_tags(self):
        from chronotope_3d import extract_landmark_snippet
        text = "A **Peach-Gold** sky over London. [keep] A street in the dark."
        self.assertEqual(extract_landmark_snippet(text), text)
        self.assertEqual(extract_landmark_snippet(text, explicit_keep=True), "A street in the dark.")

    def test_idle_reset_cannot_overtake_queued_or_active_work(self):
        from threading import Event
        work = writer.WriterWork()
        done = Event()
        self.assertTrue(work.submit("chat"))
        self.assertFalse(work.submit("reset", only_if_idle=True))
        self.assertEqual(work.queue.get_nowait(), "chat")
        self.assertFalse(work.submit("reset", only_if_idle=True))
        work.complete(done)
        self.assertTrue(done.is_set())
        self.assertTrue(work.submit("reset", only_if_idle=True))

    def test_stop_before_any_token_is_not_retried_or_stored_as_prose(self):
        self.run_loop("No.", commands=False, prompt="", silent_first=True)

    def test_repetition_is_an_observation_in_a_blank_session(self):
        text = "A quiet line that ends exactly as it started."
        self.assertEqual(writer.is_torus_breath_poisoned(text, [text], .02, allow_brief=True,
                                                        model_only=True), (False, "ok"))

    def test_recall_miss_never_redirects_to_a_dim_neighbor(self):
        from unittest.mock import Mock
        def sequence(w, bridge, fed, sampler):
            first = {"messages": [{"role": "user", "content": "open"}]}
            w.chat(first)
            w.a.source = "own"
            bridge.sovereign_rest_until_crest = Mock(return_value={"woke_memory_turn": 7, "rest_ticks": 2})
            tracker = w.session["kv_tracker"]
            tracker.spans[0].cum_weight = .25
            tracker.rebrighten_breath = Mock(return_value={"reconsolidated": False, "reason": "not_found"})
            w.chat({**first, "options": {"seed": 1}})
            tracker.rebrighten_breath.assert_called_once()
            self.assertEqual(tracker.rebrighten_breath.call_args.kwargs["target_breath_id"], 7)
            m = w.session["per_turn"][-1]["memory"]
            self.assertEqual((m["kv_requests"], m["kv_misses"], m["kv_restored"]), (1, 1, 0))
            self.assertIsNone(bridge.last_reconsolidation)
        self.run_loop("Line.", commands=False, prompt="open", sequence=sequence)

    def test_accepted_transition_can_change_a_later_close_choice(self):
        self.check_transition(False)

    def test_open_page_records_verified_alternatives_including_stop(self):
        self.check_transition(True)

    def test_learned_memory_follows_the_accepted_pages_and_requires_a_reset(self):
        self.check_transition(True, learned=True)

    def test_reservoir_led_quiet_retry_note_and_failed_prefill(self):
        self.check_transition(True, learned=True, prime="quiet")

    def test_reservoir_led_cap_keeps_a_single_page_and_unconditional_continuation(self):
        self.check_transition(True, learned=True, prime="cap")

    def test_reservoir_led_first_draw_silence_does_not_start_a_timer(self):
        self.check_transition(True, learned=True, prime="silent")

    def check_transition(self, opened, learned=False, prime=None):
        import json
        from types import SimpleNamespace
        import numpy as np
        def sequence(w, bridge, fed, sampler):
            w.a.source = "own"
            w.gamma_room = 1.15
            if prime:
                w.world_mode, w.world_actions = "off", False
                w.writing_turn = None
                del w._build_status
            w.use_lmhead_crystal = True
            mx = w.env.mx
            mx.linalg, mx.maximum, mx.abs = np.linalg, np.maximum, np.abs
            mx.clip, mx.any = np.clip, np.any
            mask = np.array([False, False, True, True, False])
            events = []
            def write(key, value, gain):
                events.append("write")
                crystal.episodes_written += 1
                return dict(flash=1.)
            def read(key):
                events.append("read")
                return np.array([1., 0.]), 1.
            crystal = SimpleNamespace(reset_episodic=lambda: None, write_episodic_h6=write,
                                      query_episodic_h6=read, episodes_written=0, habit_writes=0)
            w.lmhead_rt = SimpleNamespace(
                make_crystal=lambda rep: crystal, subject_layer_idx=3, last_layer_idx=4,
                hidden_size=16, vocab_size=5, norm_h_last_mx=lambda h: h,
                content_mask_mx=mask, content_mask_np=mask, is_clause_subject_token=lambda _: False,
                live_room_vector_mx=lambda *args: np.zeros(2), causal_key_mx=lambda ring: ring[-1],
                centered_token_unembed_mx=lambda tid: np.array([1., 0.]),
                project_direction_to_logits=lambda v: np.array([0., 0., v[0], -v[0], 0.]))
            model = w.env.model
            def close_choices(ids, cache):
                logits = model(ids, cache)
                if ids[0, -1] == 1:
                    logits[0, 0, 2:4] = [1., 1.01 if events else .99]
                return logits
            w.env.model = close_choices
            request = {"messages": [{"role": "user", "content": ""}], "options": {"temperature": 1.}}
            if opened:
                from unittest.mock import Mock
                w.NM.render = Mock(return_value=[1])
                request = dict(self.invitation_request(writer.OPEN_PAGE), open_page=1)
                request["options"]["temperature"] = 0.
                if learned:
                    request.update(learned_memory=1, learned_attempt=1)
                if prime:
                    request["prime_mover"] = 1
                    if prime == "cap":
                        request["options"]["num_predict"] = 1
            first = w.chat(request)
            if prime:
                self.assertEqual((first["prime_mover"], first["prime_event"]), (1, 1))
                self.assertEqual(w.chat(request), first)
                request["messages"][0]["content"] = ""
                request["learned_attempt"] = 2
                window = w.session["token_window"]
                if prime == "cap":
                    self.assertEqual(first["done_reason"], "scope_turn_limit")
                    self.assertFalse(w.session["prime_state"].pages)
                    result = w.chat(request)
                    self.assertEqual((result["prime_event"], result["done_reason"]),
                                     (3, "scope_empty_stop"))
                    self.assertEqual(len(w.session["prime_state"].pages), 1)
                    self.assertEqual(w.session["prime_state"].last["prime_ticks"], 0)
                    return
                if prime == "silent":
                    self.assertEqual(first["done_reason"], "scope_empty_stop")
                    self.assertFalse(w.session["prime_state"].pages)
                else:
                    self.assertEqual(first["message"]["content"], "Line.")
                    self.assertEqual(w.session["per_turn"][-1]["memory"]["prime_event"], 1)
                before = (len(fed), len(events), len(w.session["dirs"]), w.session["kv_pos"])
                quiet = w.chat(request)
                self.assertEqual(quiet["done_reason"], "scope_quiet_window")
                self.assertEqual((quiet["prime_event"], quiet["eval_count"], quiet["prompt_eval_count"]), (0, 0, 0))
                self.assertEqual(w.chat(request), quiet)
                self.assertIs(w.session["token_window"], window)
                self.assertEqual(w.session["prime_state"].quiet, 1)
                self.assertEqual(w._snapshot["prime_quiet_windows"], 1)
                self.assertEqual(before, (len(fed), len(events), len(w.session["dirs"]), w.session["kv_pos"]))
                old = w.session["prime_state"]
                request["learned_attempt"] = 3
                with self.assertRaisesRegex(ValueError, "reservoir scheduling"):
                    w.chat({k: v for k, v in request.items() if k != "prime_mover"})
                if prime == "silent":
                    self.assertEqual(w.chat(request)["done_reason"], "scope_quiet_window")
                    self.assertEqual(w.session["empty_stops"], 1)
                    return
                request["human_note"] = True
                request["messages"][0]["content"] = "a note"
                w.NM.locate.return_value = ([2, 1], 0, 1, 0, 0)
                request["options"]["num_ctx"] = 2
                with self.assertRaises(ValueError):
                    w.chat(request)
                self.assertIs(w.session["prime_state"], old)
                del request["options"]["num_ctx"]
                self.assertEqual(w.chat(request)["prime_event"], 4)
                self.assertEqual(w.session["per_turn"][-1]["memory"]["prime_ticks"], 0)
                # A real sustained crossing can span requests. Force no
                # scheduler event here, just supply a completed content field.
                state = w.session["prime_state"]
                state.observe([(np.ones(2), 3)] * 80)
                w.session["learned_history"] = w.session["learned_history"].accept(
                    [(np.ones(2), 3)] * 80, ended=True)
                request["messages"][0]["content"] = ""
                del request["human_note"]
                request["learned_attempt"] = 4
                next_reply = w.chat(request)
                self.assertEqual(next_reply["prime_event"], 2)
                m = w.session["per_turn"][-1]["memory"]
                self.assertGreaterEqual(m["prime_peak"], 24)
                self.assertEqual(m["prime_pages"], 2)
                self.assertEqual(m["prime_draw_checks"], m["read_steps"])
                self.assertEqual(m["learned_draw_checks"], m["read_steps"])
                self.assertEqual(m["prime_draw_changes"], 0)
                return
            self.assertEqual(first["message"]["content"], "Line.")
            if learned:
                self.assertEqual(w.chat(request), first)
                self.assertEqual(w.session["learned_sources"].first[2], ("writer", 1, 0))
                request["learned_attempt"] = 2
            if opened:
                request["messages"][0]["content"] = ""
            self.assertEqual(events, ["write"])
            self.assertEqual(w.chat(request)["message"]["content"], "Line.")
            self.assertEqual(events, ["write", "read", "read", "write"])
            m = w.session["per_turn"][-1]["memory"]
            self.assertEqual((m["transition_writes"], m["after"], m["leader_changes"]), (1, 2, 1))
            self.assertGreater(m["peak_shift_ppm"], 0)
            if opened:
                self.assertEqual((m["draw_checks"],m["draw_changes"]),(2,1))
                rec = json.loads(w.session["file"].read_text().splitlines()[-1])
                saved = rec["underneath"]["after_response"]
                self.assertEqual(saved["lmhead_pivots"][0]["muted_id"],3)
                self.assertFalse(saved["lmhead_pivots"][0]["before_tied"])
                self.assertEqual(saved["changed_draws"][0]["sampled_id"],2)
                self.assertNotIn("changed_draws", m)
                if learned:
                    self.assertEqual(saved["learned_sources"], {
                        "attempt": 2, "locations": [[0, "writer", 1, 0]]
                    })
                    self.assertNotIn("learned_sources", m)
                    self.assertEqual((m["learned_examples"], m["learned_pages"]), (0, 0))
                    self.assertNotIn("learned_draw_checks", m)
                    for n in (1, 2):
                        request["learned_attempt"] += 1
                        reply = w.chat(request)
                        self.assertEqual(reply["learned_memory"], 1)
                        self.assertEqual(reply["prompt_eval_count"], 3)
                        m = w.session["per_turn"][-1]["memory"]
                        self.assertEqual((m["learned_examples"], m["learned_pages"]), (n, n))
                    self.assertEqual(m["learned_draw_checks"], 2)
                    self.assertEqual(m["learned_draw_changes"], 0)
                    self.assertEqual(m["learned_steps"], 0)  # Identical pre-token states.
                    self.assertEqual(w.chat(request), reply)
                    self.assertEqual(len(w.session["per_turn"]), 4)
                    with self.assertRaisesRegex(ValueError, "conflicting"):
                        w.chat(dict(request, human_note=True))
                    with self.assertRaisesRegex(ValueError, "Stale"):
                        w.chat(dict(request, learned_attempt=1))
                    del request["learned_memory"]
                    with self.assertRaisesRegex(ValueError, "memory mode"):
                        w.chat(request)
                    request.update(learned_attempt=5, learned_memory=1)
                    w.session["file"] = w.session["file"].parent
                    with self.assertRaises(IsADirectoryError):
                        w.chat(request)
                    with self.assertRaisesRegex(RuntimeError, "Reset the writer"):
                        w.chat(request)
                else:
                    self.assertNotIn("learned_sources", saved)
                    self.assertNotIn("learned_memory", m)
                    with self.assertRaisesRegex(ValueError, "memory mode"):
                        w.chat(dict(request, learned_memory=1, learned_attempt=3))
            else:
                self.assertNotIn("draw_checks", m)
        self.run_loop("Line.", commands=False, prompt="", sequence=sequence, silent_first=prime == "silent")

    def test_learned_memory_cannot_silently_degrade(self):
        for value in (None, True, 0, 1., "1", 2):
            self.assertFalse(writer._valid_opening_versions(
                dict(one_invitation=1, open_page=1, learned_memory=value)))
        self.assertFalse(writer._valid_opening_versions(dict(one_invitation=1, learned_memory=1)))

        def sequence(w, bridge, fed, sampler):
            with self.assertRaisesRegex(ValueError, "output crystal"):
                w.chat(dict(self.invitation_request(writer.OPEN_PAGE), open_page=1,
                            learned_memory=1, learned_attempt=1))
            self.assertEqual(fed, [])
        self.run_loop("Line.", commands=False, prompt="", sequence=sequence)

    def test_pending_token_and_real_note_after_eos(self):
        def sequence(w, bridge, fed, sampler):
            def request(message="", n=2, limit=10):
                return w.chat({"messages": [{"role": "user", "content": message}],
                               "options": {"num_predict": n, "num_ctx": limit, "seed": 44,
                                           "temperature": 1.0}})
            bridge.wall_ticks = 88
            # Consecutive calls with identical options are distinct opportunities.
            self.assertEqual(request()["message"]["content"], "Line.")
            self.assertEqual(fed, [1, 2])
            w.NM.locate.return_value = ([0, 0, 3, 1], 0, 2, 0, 0)
            bridge.wall_ticks += 55
            self.assertEqual(request("note")["message"]["content"], "No.")
            self.assertEqual(fed, [1, 2, 3, 1, 3])
            self.assertEqual(w.session["per_turn"][-1]["memory"]["gap_ticks"], 55)
            request()
            self.assertEqual(fed[-2:], [1, 3])
            request()
            self.assertEqual(fed[-2:], [1, 3])
            # At 10 IDs the next pending header forces a whole-slice roll.
            n = len(fed)
            request()
            self.assertEqual(fed[n:], [1, 3, 1, 3, 1, 3])
            self.assertEqual(w.session["window_rolls"], 1)
            self.assertEqual(w.session["kv_pos"], 6)
            self.assertEqual(sampler.call_args.kwargs, dict(temp=1.0, top_k=0, top_p=1.0))
            with self.assertRaises(ValueError):
                request("note", limit=2)
            self.assertIsNone(w.writing_turn)
            request()  # Retry from the accepted window, never from a partial note.
            bridge.execute_inline_gesture.assert_not_called()
        self.run_loop("Line.", commands=True, prompt="", sequence=sequence)

    def test_midflight_pending_id_is_consumed_once(self):
        def sequence(w, bridge, fed, sampler):
            req = {"messages": [{"role": "user", "content": ""}], "options": {"num_predict": 1}}
            w.chat(req)
            self.assertEqual(fed, [1])
            result = w.chat(req)
            self.assertEqual(fed, [1, 2])
            self.assertEqual(result["done_reason"], "scope_empty_stop")
            self.assertEqual(len(w.session["per_turn"]), 1)
            self.assertEqual(w.session["token_window"].blocks[0][-1], (2,))
        self.run_loop("Line.", commands=False, prompt="", sequence=sequence)

    def invitation_request(self, text="", *, note=False, session="run-1", budget=1024):
        return dict(one_invitation=1, invitation_session=session,
                    messages=[{"role": "user", "content": text}],
                    **({"human_note": True} if note else {}),
                    options={"temperature": 1., "num_predict": budget, "seed": 55})

    def test_open_page_once_then_only_the_assistant_bridge(self):
        from unittest.mock import Mock

        def sequence(w, bridge, fed, sampler):
            text = "This page is yours, Gemma. There's no need to address anyone or offer help."
            first = dict(self.invitation_request(text), open_page=1)
            later = dict(self.invitation_request(), open_page=1)
            w.NM.render = Mock(return_value=[0, 1])
            for bad in (self.invitation_request(text), dict(first, open_page=True),
                        dict(first, open_page=2), dict(first, open_page=None),
                        dict(self.invitation_request("This time is yours."), open_page=1)):
                with self.assertRaises(ValueError):
                    w.chat(bad)
            self.assertFalse(writer._valid_opening_versions({"open_page": 1}))
            self.assertEqual(fed, [])
            self.assertEqual(w.chat(first)["prompt_eval_count"], 2)
            self.assertEqual(w.chat(later)["prompt_eval_count"], 4)
            self.assertEqual(fed, [0, 1, 2, 1, 3])
            w.NM.render.assert_called_once_with(w.env, first["messages"])
            w.NM.locate.assert_not_called()
            for bad in (first, self.invitation_request(), dict(later, invitation_session="another")):
                with self.assertRaises(ValueError):
                    w.chat(bad)
            for row in w.session["per_turn"]:
                self.assertEqual(row["memory"]["open_page"], 1)
                self.assertFalse(row["memory"]["gestures_enabled"])
            bridge.execute_inline_gesture.assert_not_called()

        self.run_loop("Yes.", prompt="", commands=True, sequence=sequence)

    def test_one_invitation_then_no_words_until_a_real_note(self):
        from unittest.mock import Mock

        def sequence(w, bridge, fed, sampler):
            opening = self.invitation_request("This time is yours.")
            w.NM.render = Mock(return_value=[0, 1])
            got = w.chat(opening)
            self.assertEqual(got["message"]["content"], "[keep]")
            w.NM.render.assert_called_once_with(w.env, opening["messages"])
            w.NM.locate.assert_not_called()
            self.assertEqual(fed, [0, 1, 2])
            w.chat(self.invitation_request())
            self.assertEqual(fed, [0, 1, 2, 1, 3])
            self.assertEqual(sampler.call_args.kwargs, dict(temp=1., top_k=0, top_p=1.))
            self.assertEqual(w.session["per_turn"][1]["seed"], 55)
            self.assertEqual(w.session["per_turn"][1]["memory"]["prefix_tokens"], 4)
            self.assertEqual(w.session["token_window"].header, (0, 1))
            self.assertEqual(w.session["token_window"].blocks[-1], ((1,), False, (3,)))
            with self.assertRaises(ValueError):
                w.chat(opening)
            with self.assertRaises(ValueError):
                w.chat(self.invitation_request(session="run-2"))
            with self.assertRaises(ValueError):
                w.chat({"messages": [{"role": "user", "content": ""}]})
            self.assertEqual(len(w.session["token_window"].blocks), 2)
            w.NM.locate.return_value = ([0, 0, 3, 1], 0, 2, 0, 0)
            w.chat(self.invitation_request("This time is yours.", note=True))
            self.assertEqual(w.session["token_window"].blocks[-1], ((3, 1), True, (3,)))
            self.assertEqual(w.session["recent_human_notes"], ["This time is yours."])
            w.chat(self.invitation_request())
            self.assertEqual(w.session["token_window"].blocks[-1], ((1,), False, (3,)))
            for rec in w.session["per_turn"]:
                self.assertEqual(rec["memory"]["one_invitation"], 1)
                self.assertNotIn("open_page", rec["memory"])
                self.assertFalse(rec["memory"]["model_only_start"])
                self.assertFalse(rec["memory"]["gestures_enabled"])
            bridge.execute_inline_gesture.assert_not_called()

        self.run_loop("[keep]", prompt="", commands=True, sequence=sequence)

    def test_invitation_itself_can_end_silently_and_is_never_repeated(self):
        from unittest.mock import Mock

        def sequence(w, bridge, fed, sampler):
            w.NM.render = Mock(return_value=[0, 1])
            silent = w.chat(self.invitation_request("This time is yours."))
            self.assertEqual(silent["done_reason"], "scope_empty_stop")
            self.assertEqual(silent["prompt_eval_count"], 2)
            self.assertEqual(w.session["per_turn"], [])
            self.assertEqual(w.session["token_window"].blocks, [((), False, ())])
            bridge.absorb.assert_not_called()
            self.assertEqual(w.chat(self.invitation_request())["message"]["content"], "Yes.")
            self.assertEqual(fed, [0, 1, 1, 2])
            self.assertEqual(w.NM.render.call_count, 1)
            w.NM.locate.assert_not_called()

        self.run_loop("Yes.", prompt="", commands=False, silent_first=True, sequence=sequence)

    def test_failed_opening_or_roll_can_retry_without_losing_accepted_history(self):
        from unittest.mock import Mock

        def sequence(w, bridge, fed, sampler):
            w.NM.render = Mock(return_value=[0, 1])
            model = w.env.model
            opener = self.invitation_request("This time is yours.")
            w.env.model = Mock(side_effect=RuntimeError("prefill failed"))
            with self.assertRaisesRegex(RuntimeError, "prefill failed"):
                w.chat(opener)
            self.assertIsNone(w.writing_turn)
            self.assertEqual(w.session["token_window"].blocks, [])
            w.env.model = model
            w.chat(opener)
            self.assertEqual(fed, [0, 1, 2])

            small = self.invitation_request()
            small["options"]["num_ctx"] = 1027
            w.env.model = Mock(side_effect=RuntimeError("roll failed"))
            with self.assertRaisesRegex(RuntimeError, "roll failed"):
                w.chat(small)
            self.assertEqual(w.session["token_window"].blocks, [((), False, (2,))])
            self.assertEqual(w.session["token_window"].rolls, 0)
            w.env.model = model
            w.chat(self.invitation_request())
            self.assertEqual(fed[3:], [0, 1, 2, 1, 3])

        self.run_loop("Yes.", prompt="", commands=False, sequence=sequence)

    def test_invitation_cap_does_not_insert_a_boundary_or_lose_the_pending_token(self):
        def sequence(w, bridge, fed, sampler):
            # 1,024 tokens with no punctuation break, then an actual stop.
            # The old launcher's 190-token budget must not shorten this turn.
            w.a.breath_tokens = 190
            model = w.env.model
            def long_reply(ids, cache):
                scores = model(ids, cache)
                if len(fed) <= 1024:
                    scores[0, 0, 2] = 30.
                return scores
            w.env.model = long_reply
            bridge.inject_token_impulse = lambda *args, **kwargs: None
            result = w.chat(self.invitation_request("This time is yours.", budget=2048))
            self.assertEqual((result["done_reason"], result["eval_count"]), ("scope_turn_limit", 1024))
            self.assertEqual(w.session["per_turn"][-1]["memory"]["boundary"], "token_budget")
            self.assertEqual(len(w.session["token_window"].blocks[0][2]), 1024)
            self.assertEqual(w.chat(self.invitation_request())["done_reason"], "scope_empty_stop")
            self.assertEqual(fed, [1] + [2] * 1024)
            self.assertEqual(len(w.session["per_turn"]), 1)

        self.run_loop("word ", prompt="", commands=False, sequence=sequence)

    def test_invitation_rejects_foreign_context_and_missing_history_before_a_draw(self):
        def sequence(w, bridge, fed, sampler):
            opener = self.invitation_request("This time is yours.")
            for bad in (self.invitation_request(), self.invitation_request("hello", note=True),
                        self.invitation_request("This time is yours.", note=True),
                        {**opener, "one_invitation": True}, {**opener, "invitation_session": ""},
                        {**opener, "think": True},
                        {**opener, "messages": [{"role": "system", "content": "Hello"}] + opener["messages"]}):
                with self.assertRaises(ValueError):
                    w.chat(bad)
            self.assertEqual(fed, [])
            self.assertIsNone(w.session)
            w.chat({"messages": [{"role": "user", "content": ""}]})
            with self.assertRaises(ValueError):
                w.chat(opener)
            self.assertEqual(len(w.session["per_turn"]), 1)

        self.run_loop("Yes.", prompt="", commands=False, sequence=sequence)

    def run_loop(self, *replies, commands, prompt, silent_first=False, sequence=None):
        import json
        import tempfile
        import threading
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        import numpy as np

        # A deterministic stand-in for the GPU and sampler, leaving the real
        # writer loop, masks, trace builder, gestures, and boundary logic in place.
        mx = SimpleNamespace(**{k: getattr(np, k) for k in (
            "array", "float32", "int32", "exp", "argmax", "where", "sum")})
        mx.logsumexp = np.logaddexp.reduce
        mx.random = SimpleNamespace(seed=lambda _: None)
        mx.eval = lambda *args: None
        tokens = ["", "open", replies[0], "No.", "end"]
        tok = SimpleNamespace(encode=lambda text, **kw: [2] if "[" in text else [1] if text == "\n\n" else [],
                              decode=lambda ids: "".join(tokens[int(i)] for i in ids))
        w = writer.Writer.__new__(writer.Writer)
        w.NM = SimpleNamespace(TAPS={}, HIDE={}, render=lambda *args: [1],
                               locate=Mock(return_value=([1], 0, 1, 0, 0)))
        fed = []
        def model(ids, cache):
            fed.extend(ids[0].tolist())
            for tap in w.NM.TAPS.values():
                tap(np.ones((1, ids.shape[1], 2), dtype=np.float32))
            logits = np.zeros((1, 1, len(tokens)), np.float32)
            logits[0, 0, {1: 2 if not w.session["dirs"] else 3, 3: 4}.get(int(ids[0, -1]), 4)] = 10.
            if silent_first and not w.session.get("empty_stops"):
                logits[0, 0, 4] = 20.
            return logits
        w.env = SimpleNamespace(mx=mx, tokenizer=tok, model=model, kinds=[], stops={4},
                                never=np.zeros((1, len(tokens)), bool))
        w.session = w.lmhead_rt = None
        w.a = SimpleNamespace(engine="chronotope3d", allow_brief_turns=bool(prompt), torus_gestures=commands, source="none",
                              model="test", name="test", cap=.1, coupling="coupled", replicate=0)
        w.use_lmhead_crystal = False
        w.read_layer, w.push_layer = 1, 2
        w.passage_nu_read = w.nu = 1.
        w.chrono_r2p_16 = None
        w.mu_read = w.mu_push = np.zeros(2)
        w.read_pcs = w.push_pcs = np.zeros((16, 2))
        w.read_pc_sd = w.push_pc_sd = np.ones(16)
        w.abort_event = threading.Event()
        w.chat_lock = threading.Lock()
        w._build_status = lambda _: {}
        bridge = SimpleNamespace(fill=np.zeros(6), last_fills_6=np.zeros((6, 2)),
                                 last_telemetry=dict(winding_w=0, kuramoto_r=0, j_theta=0),
                                 compose_novelty_contrast=lambda **kw: {},
                                 execute_inline_gesture=Mock(return_value={"rest": {"rest_ticks": 2}}),
                                 decode_to_basis=lambda *a, **kw: np.zeros(2),
                                 advance=Mock(), absorb=Mock(return_value={}))
        w._make_bridge = lambda _: bridge
        sampler = Mock(return_value=lambda lp: lp.argmax(axis=1))
        modules = {"mlx_lm.models.cache": SimpleNamespace(make_prompt_cache=lambda _: []),
                   "mlx_lm.sample_utils": SimpleNamespace(make_sampler=sampler)}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, modules), \
                patch("thought_keepalive_31b.compute_selfturn_bridge_ids", return_value=[1]), \
                patch.object(writer, "compute_model_only_start_ids", return_value=[1]) as header:
            w.record = Path(tmp)
            if sequence:
                return sequence(w, bridge, fed, sampler)
            if silent_first:
                quiet = w._chat_torus3d_locked({"messages": [{"role": "user", "content": ""}],
                                                "options": {"seed": 99}})
                self.assertEqual(quiet["message"]["content"], "")
                self.assertEqual((quiet["done_reason"], quiet["eval_count"]), ("scope_empty_stop", 0))
                self.assertFalse(w.session["file"].exists())
                self.assertEqual(w.session["dirs"], [])
                self.assertEqual(w.session["per_turn"], [])
                self.assertEqual(w.session["empty_stops"], 1)
                bridge.absorb.assert_not_called()
                bridge.execute_inline_gesture.assert_not_called()
            for seed, text in enumerate(replies):
                body = {"messages": [{"role": "user", "content": prompt}], "options": {"seed": seed}}
                self.assertEqual(w._chat_torus3d_locked(body)["message"]["content"], text)
            rows = [json.loads(x) for x in w.session["file"].read_text().splitlines()]
            after = [r["underneath"]["after_response"] for r in rows]
            if prompt:
                header.assert_not_called()
                initial = w.NM.locate.call_args.args[1][0]["content"]
                self.assertEqual("Optional inline markers" in initial, commands)
            else:
                header.assert_called_once()
                w.NM.locate.assert_not_called()
            self.assertEqual(after[0]["model_only_start"], not prompt)
            self.assertEqual(after[0]["gestures_enabled"], commands and bool(prompt))
            self.assertTrue(after[0]["allow_brief_turns"])
            self.assertEqual(rows[0]["turn"], 1)
            if not prompt:
                self.assertEqual(after[0]["attempts"][0]["stop_mask_steps"], 0)
                self.assertEqual(w.session["turn_texts"], {})
                self.assertEqual(w.session["token_window"].blocks[-1][-1], (2,))
                self.assertTrue(w.session["last_ended_by_eos"])
            if commands and prompt:
                bridge.execute_inline_gesture.assert_called_once()
                self.assertEqual([a["attempts"][0]["boundary"] for a in after], ["rest_gesture", "sampled_stop"])
            else:
                bridge.execute_inline_gesture.assert_not_called()
                self.assertFalse(bridge.absorb.call_args.kwargs["explicit_keep"])
                self.assertEqual(rows[0]["geometry"]["inline_gestures"], [])
                self.assertEqual(after[0]["attempts"][0]["boundary"], "sampled_stop")
            self.assertTrue(all(a["reply_accepted"] and len(a["attempts"]) == 1 for a in after))
            self.assertEqual(rows[-1]["geometry"]["window_rolls"], 0)
