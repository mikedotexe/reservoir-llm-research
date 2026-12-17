"""research/arms/resend_turn.py: a stored turn sent again under three standing texts."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_open_time_arm as base

spec = importlib.util.spec_from_file_location('resend_turn', ROOT / 'research' / 'arms' / 'resend_turn.py')
rt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rt)


class StandingTexts(unittest.TestCase):
    def test_the_sentence_is_removed_once_and_only_if_it_stands_once(self):
        texts = rt.system_texts('Write plainly. Keep no secrets. Be brief.', 'Keep no secrets.')
        self.assertEqual(texts, {'whole': 'Write plainly. Keep no secrets. Be brief.', 'dropped': 'Write plainly. Be brief.', 'none': None})
        with self.assertRaises(SystemExit):
            rt.system_texts('Write plainly.', 'Keep no secrets.')
        with self.assertRaises(SystemExit):
            rt.system_texts(None, 'Keep no secrets.')

    def test_every_draw_is_made_under_all_three_texts_at_one_seed_the_arm_never_used(self):
        config = {'seed': 7}
        rows = [{'turn': 1, 'sampling_seed': rt.ot.sampling_seed(7, 1)}, {'turn': 2, 'sampling_seed': rt.ot.sampling_seed(7, 2)}]
        plan = rt.plan(config, rows, [2], 2, {'whole': 'A', 'dropped': 'B', 'none': None})
        self.assertEqual([(q['turn'], q['draw'], q['variant']) for q in plan],
                         [(2, 1, 'whole'), (2, 1, 'dropped'), (2, 1, 'none'), (2, 2, 'whole'), (2, 2, 'dropped'), (2, 2, 'none')])
        self.assertEqual(len({q['seed'] for q in plan}), 2)                         # one seed a draw, shared by its three variants
        self.assertFalse({q['seed'] for q in plan} & {r['sampling_seed'] for r in rows})
        with self.assertRaises(SystemExit):
            rt.plan(config, rows, [5], 1, {'whole': 'A', 'dropped': 'B', 'none': None})


class Resend(base.LoopTests):
    """Reuses the open-time loop tests' stand-in provider; only the test below runs here."""

    def test_a_stored_turn_is_sent_again_under_three_standing_texts_and_a_rerun_adds_none(self):
        provider, rows, _ = self.run_arm(lambda body, n: f'ENTRY {n}', 2, system='Write plainly. Keep no secrets. Be brief.',
                                         placement='own-turn', later='{invitation}')
        before = len(provider.calls)
        arm, out = str(self.root / 'arm'), str(self.root / 'again')
        argv = sys.argv
        sys.argv = ['resend_turn.py', arm, '--turns', '2', '--out', out, '--drop', 'Keep no secrets.', '--seeds', '2', '--parallel', '2']
        import contextlib
        import io
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rt.main()
            again = provider.calls[before:]
            self.assertEqual(len(again), 6)
            systems = sorted(str(c['messages'][0]['content']) if c['messages'][0]['role'] == 'system' else '' for c in again)
            self.assertEqual(systems, ['', '', 'Write plainly. Be brief.', 'Write plainly. Be brief.',
                                       'Write plainly. Keep no secrets. Be brief.', 'Write plainly. Keep no secrets. Be brief.'])
            for c in again:                                                         # the stored turn itself is unchanged
                tail = [m for m in c['messages'] if m['role'] != 'system']
                self.assertEqual(tail, [{'role': 'user', 'content': 'NOTE'}, {'role': 'assistant', 'content': 'ENTRY 1'}, {'role': 'user', 'content': 'NOTE'}])
                self.assertNotEqual(c['options']['seed'], rows[1]['sampling_seed'])
            kept = [json.loads(line) for line in (Path(out) / 'rows.jsonl').read_text(encoding='utf-8').splitlines()]
            self.assertEqual(sorted((r['draw'], r['variant']) for r in kept),
                             [(1, 'dropped'), (1, 'none'), (1, 'whole'), (2, 'dropped'), (2, 'none'), (2, 'whole')])
            with contextlib.redirect_stdout(io.StringIO()):
                rt.main()                                                           # nothing left to do
            self.assertEqual(len(provider.calls), before + 6)
        finally:
            sys.argv = argv


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(StandingTexts))
    suite.addTest(Resend('test_a_stored_turn_is_sent_again_under_three_standing_texts_and_a_rerun_adds_none'))
    return suite


if __name__ == '__main__':
    unittest.main()
