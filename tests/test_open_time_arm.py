"""The open-time loop's lossy memories: eroded entries, a kept line, a returning drawing."""
import base64
import hashlib
import importlib.util
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ARMS = Path(__file__).resolve().parents[1] / 'research' / 'arms'
spec = importlib.util.spec_from_file_location('open_time', ARMS / 'open_time.py')
ot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ot)

ENTRY = ('I keep returning to the lighthouse. It stands on quartz, above a ledger of tides.\n\n'
         'Nothing asks anything of me here. Is that rest? I think it might be.')
DRAWING = ('```xml\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600">\n'
           '<!-- The Lighthouse On Quartz -->\n<defs><linearGradient id="sea-glow"><stop offset="0" stop-color="#113355"/>'
           '</linearGradient><style>.tower { stroke: #222222; }</style></defs>\n'
           '<rect width="800" height="600" fill="url(#sea-glow)"/>\n'
           '<rect class="tower" x="380" y="200" width="40" height="300" fill="#ffcc00"/>\n'
           '<text x="20" y="40">ledger of tides</text>\n</svg>\n```')


class Provider:
    """A loopback stand-in for the model service. `script` maps a request to reply text."""

    def __init__(self, script):
        self.calls = []
        provider = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def send(self, obj):
                body = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self.send({'models': [{'name': 'stub:1', 'digest': 'abc', 'size': 1}]} if self.path == '/api/tags'
                          else {'version': '0.0-stub'})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                provider.calls.append(body)
                self.send({'model': 'stub:1', 'message': {'content': script(body, len(provider.calls))},
                           'done_reason': 'stop', 'eval_count': 5, 'prompt_eval_count': 9,
                           'eval_duration': 1e6, 'total_duration': 2e6})

        self.server = HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.endpoint = f'http://127.0.0.1:{self.server.server_port}'

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class Arguments:
    arm = model = seed = max_turns = max_hours = pace = num_predict = None
    quiet = True


class LossyFormTests(unittest.TestCase):
    def test_drop_and_gaps_leave_out_the_same_words(self):
        dropped = ot.shown_form({'kind': 'drop', 'share': 0.4}, ENTRY, [], 7, 3)
        gapped = ot.shown_form({'kind': 'gaps', 'share': 0.4}, ENTRY, [], 7, 3)
        self.assertEqual(dropped, ot.shown_form({'kind': 'drop', 'share': 0.4}, ENTRY, [], 7, 3))
        self.assertNotEqual(dropped, ot.shown_form({'kind': 'drop', 'share': 0.4}, ENTRY, [], 7, 4))
        self.assertEqual(dropped.split(), [w for w in gapped.split() if w != '___'])
        self.assertEqual(len(gapped.split()), len(ENTRY.split()))
        self.assertLess(len(dropped.split()), len(ENTRY.split()))
        self.assertEqual(dropped.count('\n'), ENTRY.count('\n'), 'paragraph breaks stay')
        words = iter(ENTRY.split())
        self.assertTrue(all(w in words for w in dropped.split()), 'what is left keeps its order')

    def test_shuffles_keep_every_piece(self):
        by_word = ot.shown_form({'kind': 'shuffle-words'}, ENTRY, [], 7, 2)
        self.assertEqual(sorted(by_word.split()), sorted(ENTRY.split()))
        self.assertNotEqual(by_word.split(), ENTRY.split())
        by_sentence = ot.shown_form({'kind': 'shuffle-sentences'}, ENTRY, [], 7, 2)
        self.assertEqual(sorted(ot.SENTENCE_END.split(by_sentence)), sorted(ot.SENTENCE_END.split(' '.join(ENTRY.split()))))

    def test_particular_words_are_the_ones_earlier_entries_did_not_use(self):
        earlier = ['I keep returning to rest and nothing asks anything', 'It stands above; I think it might be here']
        shown = ot.shown_form({'kind': 'particular-words', 'count': 4}, ENTRY, earlier, 7, 2)
        self.assertEqual(shown, 'lighthouse quartz ledger tides')
        first = ot.shown_form({'kind': 'particular-words', 'count': 3}, ENTRY, [], 7, 2)
        self.assertEqual(first, 'returning lighthouse anything', 'with no earlier entries the longest come first')


class KeptLineTests(unittest.TestCase):
    def test_the_last_marked_line_is_kept(self):
        self.assertEqual(ot.kept_line('A thought.\nKeep: the tide ledger', 'Keep:'), 'the tide ledger')
        self.assertEqual(ot.kept_line('A.\n**Keep:** *the tide ledger*', 'Keep:'), 'the tide ledger')
        self.assertEqual(ot.kept_line('keep: one\nmore\nKEEP: two', 'Keep:'), 'two')
        self.assertEqual(ot.kept_line('A.\nKeep:\n\n> the tide ledger\n', 'Keep:'), 'the tide ledger')
        self.assertIsNone(ot.kept_line('I would like to keep: nothing at all.', 'Keep:'))
        self.assertIsNone(ot.kept_line('A thought with no marked line.', 'Keep:'))


class DrawingTests(unittest.TestCase):
    def test_words_leave_the_drawing_and_references_still_resolve(self):
        svg, note = ot.drawing_tools().extract(DRAWING)
        self.assertIsNotNone(svg, note)
        bare, removed = ot.wordless(svg, rename=True)
        self.assertEqual(removed, 1)
        for word in ('ledger', 'Lighthouse', 'sea-glow', 'tower'):
            self.assertNotIn(word, bare)
        self.assertIn('id="n1"', bare)
        self.assertIn('url(#n1)', bare)
        self.assertIn('class="c1"', bare)
        self.assertIn('.c1 {', bare)
        self.assertIn('#ffcc00', bare, 'colours are not ids')
        kept, _ = ot.wordless(svg, rename=False)
        self.assertIn('sea-glow', kept)
        self.assertNotIn('ledger', kept)

    def test_a_mistyped_namespace_is_put_right_before_anything_is_rendered(self):
        # As written by the 31B on December 16, 2026: a space where the address has a slash. A browser refuses it and
        # draws an error page, which was then shown as the drawing.
        reply = ('<svg xmlns="http://www.w3.org/2000 svg" viewBox="0 0 800 600"><defs><filter id="blur">'
                 '<feGaussianBlur stdDeviation="15"/></filter></defs><circle cx="350" cy="300" r="120" filter="url(#blur)"/></svg>')
        svg, note = ot.drawing_tools().extract(reply)
        self.assertIsNotNone(svg, note)
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg)
        self.assertNotIn('2000 svg', svg)
        self.assertNotIn('ns0', svg)
        self.assertIn('namespace corrected', note)
        self.assertIn('url(#blur)', svg)
        bare, _ = ot.wordless(svg, rename=False)
        self.assertNotIn('ns0', bare)
        good, note = ot.drawing_tools().extract(DRAWING)
        self.assertNotIn('namespace corrected', note)


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.sleep, ot.time.sleep = ot.time.sleep, lambda seconds: None
        self.render = ot.render_svg
        self.providers = []

    def tearDown(self):
        ot.time.sleep, ot.render_svg = self.sleep, self.render
        for provider in self.providers:
            provider.close()
        self.folder.cleanup()

    def run_arm(self, script, turns, **settings):
        provider = Provider(script)
        self.providers.append(provider)
        config = {'format': 'open-time-arm-v0', 'arm': 'stub', 'model': 'stub:1', 'endpoint': provider.endpoint,
                  'seed': 7, 'options': {'temperature': 0.7}, 'memory': 'latest', 'invitation': 'NOTE',
                  'first': '{invitation}', 'later': 'E:{earlier}|{invitation}', 'pace_seconds': 0,
                  'max_turns': turns, 'max_hours': 1, 'deadline_seconds': 5}
        config.update(settings)
        path = self.root / 'config.json'
        path.write_text(json.dumps(config), encoding='utf-8')
        arguments = Arguments()
        arguments.config, arguments.out = str(path), str(self.root / 'arm')
        ot.run(arguments)
        rows = [json.loads(line) for line in (self.root / 'arm' / 'entries.jsonl').read_text(encoding='utf-8').splitlines()]
        events = [json.loads(line) for line in (self.root / 'arm' / 'events.jsonl').read_text(encoding='utf-8').splitlines()]
        return provider, rows, events

    def test_an_eroded_entry_is_what_the_next_turn_sees(self):
        _, rows, _ = self.run_arm(lambda body, n: ENTRY, 2, returned={'kind': 'drop', 'share': 0.5})
        shown = ot.shown_form({'kind': 'drop', 'share': 0.5}, ENTRY, [], 7, 2)
        self.assertEqual(rows[1]['prompt'], f'E:{shown}|NOTE')
        self.assertEqual(rows[1]['returned_shown'], shown)
        self.assertEqual(rows[1]['returned_form'], {'kind': 'drop', 'share': 0.5})
        self.assertEqual(rows[1]['returned_turn'], 1)
        self.assertIsNone(rows[0]['returned_form'])

    def test_only_the_kept_line_returns_and_no_line_returns_nothing(self):
        replies = {1: 'Long thoughts.\nKeep: the tide ledger', 2: 'More thoughts, and nothing marked.', 3: 'Again.\nKeep: quartz'}
        _, rows, _ = self.run_arm(lambda body, n: replies[n], 3, memory='kept-line', keep={'marker': 'Keep:'},
                                  later='K:{earlier}|{invitation}')
        self.assertEqual([row['kept'] for row in rows], ['the tide ledger', None, 'quartz'])
        self.assertEqual(rows[1]['prompt'], 'K:the tide ledger|NOTE')
        self.assertNotIn('Long thoughts', rows[1]['prompt'])
        self.assertEqual(rows[2]['prompt'], 'NOTE', 'nothing was kept, so nothing returns')
        self.assertIsNone(rows[2]['returned_turn'])

    def test_a_drawing_returns_as_code_after_an_unusable_reply_is_retried(self):
        def script(body, n):
            if 'Draw what this describes' in body['messages'][0]['content']:
                return 'I cannot draw.' if sum('Draw what' in c['messages'][0]['content'] for c in provider_calls) == 1 else DRAWING
            return ENTRY
        provider_calls = []
        provider, rows, events = self.run_arm(lambda body, n: (provider_calls.append(body), script(body, n))[1], 2,
                                              memory='drawing', drawing={'mode': 'code'}, later='D:{earlier}|{invitation}')
        self.assertEqual([e['event'] for e in events], ['start', 'drawing_unusable', 'stop'])
        draws = [c for c in provider.calls if 'Draw what' in c['messages'][0]['content']]
        self.assertEqual(len(draws), 2)
        self.assertNotEqual(draws[0]['options']['seed'], draws[1]['options']['seed'], 'an unusable drawing moves the seed')
        self.assertEqual(len(draws[0]['messages']), 1, 'the drawing request carries no system message')
        self.assertTrue(rows[1]['prompt'].startswith('D:<svg'))
        self.assertNotIn('ledger', rows[1]['prompt'])
        self.assertNotIn('lighthouse', rows[1]['prompt'].lower())
        log = [json.loads(line) for line in (self.root / 'arm' / 'drawings.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual([row['usable'] for row in log], [False, True])
        self.assertEqual(log[1]['source'], 'stub')

    def test_a_drawing_returns_as_an_attached_image(self):
        picture = b'\x89PNG stand-in bytes'

        def fake_render(svg_text, png_path):
            self.assertNotIn('ledger', svg_text)
            Path(png_path).write_bytes(picture)
        ot.render_svg = fake_render
        provider, rows, _ = self.run_arm(lambda body, n: DRAWING if 'Draw what' in body['messages'][0]['content'] else ENTRY, 2,
                                         memory='drawing', drawing={'mode': 'image'}, later='Only your drawing is here.|{invitation}',
                                         system='STANDING')
        writes = [c for c in provider.calls if 'Draw what' not in c['messages'][-1]['content']]
        self.assertNotIn('images', writes[0]['messages'][1])
        self.assertEqual(writes[1]['messages'][1]['images'], [base64.b64encode(picture).decode('ascii')])
        self.assertEqual(writes[1]['messages'][0], {'role': 'system', 'content': 'STANDING'})
        self.assertEqual(rows[1]['image_sha256'], hashlib.sha256(picture).hexdigest())
        self.assertEqual(rows[1]['prompt'], 'Only your drawing is here.|NOTE')

    def test_an_entry_can_return_as_the_models_own_turn(self):
        provider, rows, _ = self.run_arm(lambda body, n: f'ENTRY {n}', 3, placement='own-turn', later='{invitation}',
                                         system='STANDING')
        self.assertEqual(provider.calls[0]['messages'], [{'role': 'system', 'content': 'STANDING'}, {'role': 'user', 'content': 'NOTE'}])
        self.assertEqual(provider.calls[2]['messages'], [{'role': 'system', 'content': 'STANDING'}, {'role': 'user', 'content': 'NOTE'},
                                                         {'role': 'assistant', 'content': 'ENTRY 2'}, {'role': 'user', 'content': 'NOTE'}])
        self.assertIsNone(rows[0]['before'])
        self.assertEqual(rows[2]['before'], [{'role': 'user', 'content': 'NOTE'}, {'role': 'assistant', 'content': 'ENTRY 2'}])
        self.assertEqual(rows[2]['prompt'], 'NOTE')                 # the entry is not in the user's message
        self.assertEqual(rows[2]['returned_turn'], 2)

    def test_configurations_that_do_not_fit_together_are_refused(self):
        base = {'format': 'open-time-arm-v0', 'arm': 'stub', 'model': 'stub:1', 'endpoint': 'http://127.0.0.1:1',
                'seed': 7, 'options': {}, 'memory': 'latest', 'invitation': 'NOTE', 'first': '{invitation}',
                'later': 'E:{earlier}|{invitation}'}
        cases = (
            (dict(base, memory='none', later='{invitation}', returned={'kind': 'drop', 'share': 0.3}), 'needs memory latest'),
            (dict(base, returned={'kind': 'melt'}), 'returned.kind'),
            (dict(base, returned={'kind': 'drop', 'share': 3}), 'returned.share'),
            (dict(base, memory='kept-line'), 'go together'),
            (dict(base, keep={'marker': 'Keep:'}), 'go together'),
            (dict(base, memory='drawing', drawing={'mode': 'image'}), 'cannot use {earlier}'),
            (dict(base, memory='drawing', drawing={'mode': 'paint'}), 'drawing.mode'),
            (dict(base, placement='own-turn'), 'cannot use {earlier}'),
            (dict(base, placement='elsewhere', later='{invitation}'), 'must be own-turn'),
            (dict(base, placement='own-turn', memory='none', later='{invitation}'), 'needs memory latest'),
        )
        for config, why in cases:
            path = self.root / 'bad.json'
            path.write_text(json.dumps(config), encoding='utf-8')
            with self.assertRaises(SystemExit) as refused:
                ot.load_config(str(path))
            self.assertIn(why, str(refused.exception))


if __name__ == '__main__':
    unittest.main()
