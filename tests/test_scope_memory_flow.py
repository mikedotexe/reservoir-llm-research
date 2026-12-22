"""Prose-free turn evidence and counters for the continuous writer."""
import json
import unittest

from desktop.ReservoirScope.layer_writer.memory_flow import memory_snapshot, output_counts, SubjectWindow
from probes.scope_flow_audit import audit


def record(head, *, geometry=None, after=None):
    return dict(turn=1, engine="chronotope3d", tokens=2, ended=False,
                geometry=geometry or {}, underneath={"lmhead_crystal": head, "after_response": after or {}})


class MemoryFlowTests(unittest.TestCase):
    def test_legacy_snapshots_are_not_totals_or_missing_zeros(self):
        early = record({"enabled": True, "episodic_writes": 0, "habit_writes": 9},
                       geometry={"crystal_episodes": 4, "kerr_landmarks_count": 1})
        self.assertEqual(memory_snapshot(early), {
            "enabled": True, "spatial": 4, "landmarks": 1, "before": 0, "habit_before": 9})
        result = audit([early, record({"enabled": False}), record({"enabled": True})])
        self.assertEqual(result["enabled_snapshots"], 2)
        self.assertEqual(result["observed_episodic_snapshots"], 1)
        self.assertEqual(result["zero_episodic_snapshots"], 1)
        self.assertIsNone(result["total_measured_queries"])
        self.assertIsNone(result["retries_on_logged_turns"])
        self.assertIsNone(memory_snapshot({}))

    def test_aggregate_only_verified_numbers(self):
        r = record({"enabled": True, "episodic_writes": 3}, after={
            "memory": {"after": 5, "queries": 9, "boosts": 1, "sampled_matches": 0,
                       "private": "private", "note_writes": "private", "reply_writes": 2},
            "attempts": [{"screen": "private"}, {"screen": "ok", "boundary": "private"}]})
        snapshot = memory_snapshot(r)
        self.assertEqual(snapshot["after"], 5)
        self.assertEqual(snapshot["attempts"], 2)
        self.assertNotIn("private", json.dumps(snapshot))
        fields = audit([r])
        self.assertEqual(fields["total_measured_queries"], 9)
        self.assertEqual(fields["retries_on_logged_turns"], 1)
        self.assertNotIn("private", json.dumps(fields))

    def test_h6_hits_count_token_ids_not_string_equality(self):
        result = output_counts(3, [
            {"leader_id": 2, "chosen_id": 1, "chosen": "token", "bragg_top1": "token"},
            {"leader_id": 4, "chosen_id": 4},
        ])
        self.assertEqual(result, {"queries": 3, "boosts": 2, "sampled_matches": 1})

    def test_subject_history_is_bounded_and_survives_only_physical_continuations(self):
        win = SubjectWindow()
        for i in range(12):
            win.observe("word", i, True)
        self.assertEqual(win.states, list(range(4, 12)))
        win.observe(" **", 12, False)
        for reset in (False, True):
            nxt = SubjectWindow.continue_from(win, reset=reset)
            self.assertEqual(nxt.in_bold, not reset)
            self.assertEqual(nxt.states, [] if reset else list(range(4, 12)))
            nxt.observe("later", 13, True)
            nxt.observe("\n", 14, False)
            self.assertFalse(nxt.in_bold)
            self.assertEqual(nxt.states, [])
        self.assertEqual(win.states, list(range(4, 12)))
        self.assertTrue(win.in_bold)


class OpenWindowTests(unittest.TestCase):
    def test_window_keeps_a_suffix_in_original_token_order(self):
        from desktop.ReservoirScope.layer_writer.memory_flow import TokenWindow
        w = TokenWindow((8, 9))
        for frame, body, note in (([], [10, 11], False), ([12, 13], [14, 15], True),
                                  ([], [16, 17], False)):
            _, rolled = w.begin(frame, note=note, limit=12, reserve=2)
            self.assertFalse(rolled)
            w.accept(body)
        ids, rolled = w.begin([], note=False, limit=12, reserve=3)
        self.assertTrue(rolled)
        self.assertEqual(ids, [8, 9, 12, 13, 14, 15, 16, 17])
        w.accept([18, 19, 20])
        ids, rolled = w.begin([81, 82], note=False, limit=12, reserve=2)
        self.assertTrue(rolled)
        self.assertEqual(ids, [8, 9, 16, 17, 18, 19, 20, 81, 82])
        self.assertEqual(w.rolls, 2)

    def test_uninterrupted_roll_does_not_depend_on_transport_chunk_size(self):
        from desktop.ReservoirScope.layer_writer.memory_flow import TokenWindow
        header = tuple(range(8))
        body = list(range(1000, 9000))
        for n in (64, 100, 128, 150, 180, 190):
            with self.subTest(n=n):
                window = TokenWindow(header)
                for start in range(0, len(body), n):
                    chunk = body[start:start+n]
                    _, rolled = window.begin([], note=False, limit=8192, reserve=len(chunk))
                    self.assertFalse(rolled)
                    window.accept(chunk)
                prefix, rolled = window.begin([], note=False, limit=8192, reserve=190)
                self.assertTrue(rolled)
                self.assertEqual(prefix, list(header) + body[-4096:])
                window.accept([12345])
                following, rolled = window.begin([], note=False, limit=8192, reserve=190)
                self.assertFalse(rolled)
                self.assertEqual(following, prefix + [12345])

    def test_roll_reaches_through_a_cut_and_keeps_both_sampled_endings(self):
        from desktop.ReservoirScope.layer_writer.memory_flow import TokenWindow
        header, end = tuple(range(8)), list(range(8, 17))
        start, rest, request = list(range(100,228)), list(range(300,326)), list(range(400,409))
        window = TokenWindow(header)
        for frame, body in (([],start), ([],rest), (end,request)):
            window.begin(frame, note=False, limit=8192, reserve=190)
            window.accept(body)
        prefix, rolled = window.begin(end, note=False, limit=116, reserve=30)
        self.assertTrue(rolled)
        self.assertEqual(prefix, list(header) + start[-14:] + rest + end + request + end)

    def test_partial_carry_does_not_slice_a_note_or_open_a_completed_turn(self):
        from desktop.ReservoirScope.layer_writer.memory_flow import TokenWindow
        for initial, human, following in (([19,20],True,[]), ([],False,[21,22])):
            window = TokenWindow((1,))
            window.begin(initial, note=human, limit=20, reserve=8)
            window.accept(list(range(2,10)))
            window.begin(following, note=False, limit=20, reserve=2)
            window.accept([10,11])
            prefix, rolled = window.begin([], note=False, limit=12, reserve=4)
            self.assertTrue(rolled)
            self.assertEqual(prefix, [1,10,11])

    def test_single_long_chunk_retains_only_the_available_suffix(self):
        from desktop.ReservoirScope.layer_writer.memory_flow import TokenWindow
        window = TokenWindow((1,2))
        window.begin([], note=False, limit=10, reserve=8)
        window.accept(list(range(3,11)))
        prefix, rolled = window.begin([], note=False, limit=10, reserve=6)
        self.assertTrue(rolled)
        self.assertEqual(prefix,[1,2,9,10])

    def test_silent_frames_stay_bounded_and_a_note_is_never_cut(self):
        from desktop.ReservoirScope.layer_writer.memory_flow import TokenWindow
        w = TokenWindow((1,))
        for i in range(60):
            ids, _ = w.begin([2, 3] if i else [], note=False, limit=10, reserve=2)
            self.assertLessEqual(len(ids), 8)
            self.assertEqual(ids, [1] + [2, 3] * (len(ids) // 2))
            w.accept([])
        prev = list(w.blocks)
        with self.assertRaises(ValueError):
            w.begin(list(range(10)), note=True, limit=10, reserve=2)
        self.assertEqual(prev, w.blocks)

    def test_telemetry_separates_automatic_writes_and_identifier_boosts(self):
        row = record({"enabled": True, "episodic_writes": 4}, after={
            "memory": {"read_steps": 20, "transition_writes": 2, "after": 6,
                       "gap_ticks": 193, "rolls": 1, "peak_shift_ppm": 334,
                       "leader_changes": 0, "kv_misses": -1, "queries": 0}})
        m = memory_snapshot(row)
        self.assertEqual(m["transition_writes"], 2)
        self.assertEqual(m["gap_ticks"], 193)
        self.assertNotIn("kv_misses", m)
        result = audit([row])
        self.assertEqual(result["final_transition_writes"], 6)
        self.assertEqual(result["transition_read_steps"], 20)
        self.assertIsNone(result["final_identifier_token_writes"])


class SignedReadTests(unittest.TestCase):
    def test_conditional_mass_at_sampling_temperature(self):
        from desktop.ReservoirScope.layer_writer.memory_flow import redistribute_content
        from types import SimpleNamespace
        import numpy as np
        mx = SimpleNamespace(**{k: getattr(np, k) for k in ("argmax", "float32", "exp", "abs", "sum", "where")})
        mx.logsumexp = np.logaddexp.reduce
        def softmax(x):
            return np.exp(x - np.logaddexp.reduce(x))
        mask = np.array([False, True, False, True, False])
        scores = np.array([0., .2, .1, .1, -1e9])
        delta = np.array([20., -.4, 1., .2, 7.])
        for t in (.08, .7, 1., 1.9):
            adjusted, tv = redistribute_content(mx, scores, delta, mask, t)
            a, b = softmax(scores / t), softmax(adjusted / t)
            np.testing.assert_allclose(a[~mask], b[~mask], rtol=1e-10)
            self.assertAlmostEqual(tv, np.abs(a-b).sum() / 2)
            self.assertGreater(tv, 0)
            self.assertEqual(np.argmax(adjusted), 3)
        adjusted, tv = redistribute_content(mx, scores, delta, mask, 0)
        self.assertEqual(tv, 1.)
        self.assertEqual(np.argmax(adjusted), 3)

    def test_room_input_disappears_with_the_memory_trace(self):
        from desktop.ReservoirScope.layer_writer.memory_flow import contextual_read
        from types import SimpleNamespace
        import numpy as np
        runtime = SimpleNamespace(project_direction_to_logits=lambda x: x)
        crystal = SimpleNamespace(query_episodic_h6=lambda x: (x, float(np.linalg.norm(x))))
        room = np.array([0., -1.])
        for norm in (0., 1e-9, .5, 1., 2.):
            d = contextual_read(np, runtime, crystal, np.array([norm, 0.]), room, 1.15)
            np.testing.assert_allclose(d, np.array([1., -1.]) * min(1, norm) * 1.15 / 2)
