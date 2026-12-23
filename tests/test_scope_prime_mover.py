"""Pure CPU tests for the experimental reservoir, including counterfactuals."""
from copy import deepcopy
import unittest

import numpy as np

from desktop.ReservoirScope.layer_writer.learned_memory import History, Readout, MAX_PAGES
from desktop.ReservoirScope.layer_writer.prime_mover import PrimeMover, WINDOW, HOLD
from desktop.ReservoirScope.layer_writer.memory_flow import memory_snapshot


def page(token, count=30):
    return [(np.array([token, i % 3, 1.], dtype=np.float32), token) for i in range(count)]


class PrimeTests(unittest.TestCase):
    def test_quiet_does_not_expire_or_force_a_turn(self):
        m = PrimeMover(9)
        self.assertEqual(m.request(opening=True)["prime_event"], 1)
        self.assertEqual(m.request(note=True)["prime_event"], 4)
        self.assertEqual(m.request(continuation=True)["prime_event"], 3)
        self.assertEqual(m.request(note=True, continuation=True)["prime_event"], 4)
        for _ in range(20):
            self.assertEqual(m.request(), dict(prime_mover=1, prime_event=0, prime_ticks=WINDOW,
                                              prime_peak=0, prime_pages=0))
        self.assertFalse(m.pages)
        self.assertEqual(m.quiet, 20)

    def test_same_time_same_writing_needs_the_recurrence_and_an_excitation(self):
        m = PrimeMover(55)
        m.observe(page(2))
        blank, muted, control = (deepcopy(m) for _ in range(3))
        blank.g.fill(0)
        muted.trace.fill(0)
        self.assertEqual(m.request(), control.request())
        self.assertEqual(m.last["prime_event"], 2)
        np.testing.assert_array_equal(m.read, control.read)
        for changed in (blank, muted):
            for _ in range(6):
                self.assertEqual(changed.request()["prime_event"], 0)
        self.assertGreaterEqual(m.last["prime_ticks"], HOLD)
        self.assertGreaterEqual(m.last["prime_peak"], 24)
        self.assertFalse(m.armed)
        m.request()
        self.assertEqual(m.last["prime_event"], 0)

    def test_sustained_state_crosses_between_windows_and_a_note_never_ticks(self):
        m = PrimeMover(3)
        for i in range(4):
            m.observe(page(i, 15))
            self.assertEqual(m.request()["prime_event"], 2)
        m.observe(page(4, 15))
        self.assertEqual(m.request()["prime_event"], 0)
        self.assertTrue(m.sustained)
        staged = deepcopy(m)
        self.assertEqual(staged.request(note=True)["prime_ticks"], 0)
        np.testing.assert_array_equal(staged.state, m.state)
        self.assertEqual(m.request()["prime_event"], 2)
        self.assertLess(m.last["prime_ticks"], HOLD)

    def test_page_weights_only_at_a_crossing_and_held_during_continuations(self):
        m, bank = PrimeMover(0), History()
        mask = np.array([False, True, True, True, False])
        for i in [1, 2, 3]:
            rows = page(i)
            m.observe(rows)
            bank = bank.accept(rows, ended=True)
            self.assertEqual(m.request()["prime_event"], 2)
        ordinary = Readout.fit(np, bank.examples()[1], mask)
        head = m.fit(np, bank, mask)
        self.assertEqual(m.last["prime_pages"], 2)
        self.assertEqual(len(m.gains), 2)
        self.assertNotEqual(m.gains[0], m.gains[1])
        self.assertTrue(all(.25 <= v <= 1.75 for v in m.gains))
        self.assertFalse(np.array_equal(head.right, ordinary.right))
        self.assertEqual(head.lookup[3], 0)
        self.assertEqual(head.lookup[0], 0)
        self.assertEqual(head.lookup[4], 0)
        m.request(continuation=True)
        capped = bank.accept(page(3), ended=False, token_count=33)
        same = m.fit(np, capped, mask, retained_tokens=63)
        np.testing.assert_array_equal(same.right, head.right)
        m.fit(np, capped, mask, retained_tokens=33)
        self.assertEqual(m.last["prime_pages"], 3)
        m.request(note=True)
        np.testing.assert_array_equal(m.fit(np, bank, mask).right, ordinary.right)
        self.assertEqual(m.last["prime_pages"], 0)

    def test_no_unbounded_page_or_word_archive_or_weight_for_an_empty_page(self):
        m, bank = PrimeMover(7), History()
        for i in range(41):
            rows = page(2, 3) if i % 2 else []
            m.observe(rows)
            bank = bank.accept(rows, ended=True)
        self.assertEqual(len(m.pages), MAX_PAGES + 1)
        self.assertIsNone(m.pages[-1])
        m.request()
        self.assertEqual(m.last["prime_event"], 2)
        m.fit(np, bank, np.array([False, True, True]))
        self.assertEqual(len(m.gains), 8)
        with self.assertRaises(ValueError):
            m.fit(np, History().accept(page(1), ended=True).accept(page(2), ended=True),
                  np.array([False, True, True]))

    def test_receipts_exclude_private_and_out_of_range_data(self):
        def read(**override):
            data = dict(prime_event=2, prime_ticks=18, prime_peak=48, prime_pages=3,
                        prime_page_gains=[.5, 1.2, 1.3])
            data.update(override)
            return memory_snapshot(dict(underneath=dict(after_response=dict(
                one_invitation=1, open_page=1, learned_memory=1,
                prime_mover=1, prime_event=2, memory=data))))
        self.assertEqual(read()["prime_pages"], 3)
        self.assertNotIn("prime_page_gains", read())
        self.assertNotIn("prime_peak", read(prime_peak=97))
        self.assertNotIn("prime_ticks", read(prime_ticks=True))
        self.assertNotIn("prime_mover", read(prime_event=4))
