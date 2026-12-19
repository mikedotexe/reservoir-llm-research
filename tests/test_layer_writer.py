from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
LW_PARENT = ROOT / "desktop" / "ReservoirScope"
if str(LW_PARENT) not in sys.path:
    sys.path.insert(0, str(LW_PARENT))

from layer_writer import PROTOCOL_VERSION, SENSORY_DIM  # noqa: E402
from layer_writer.engine import LayerWriterEngine, WorkerError  # noqa: E402
from layer_writer.worker import Server, parse_request  # noqa: E402


class FakeLayerBackend:
    """Deterministic MLX-free stand-in backend for CI protocol and push arithmetic tests."""

    def __init__(self, model_path: str, grounding: dict, read_layer: int):
        self.model_path = model_path
        self.grounding = grounding
        self.read_layer = read_layer
        self.closed = False

    def write_and_read(self, messages, max_tokens, seed, temperature, push_layer, push_vec, read_layer, cancel):
        if cancel.is_set():
            raise WorkerError("cancelled", "cancelled in fake backend")
        # Third-party print must never leak onto protocol stdout.
        print("noisy third-party progress line")
        width = self.grounding["width"]
        base25 = self.grounding["mu25"] + np.linspace(0.1, 1.0, width)
        if push_vec is not None:
            base25 = base25 + 0.5 * np.asarray(push_vec, dtype=np.float64)
        base34 = self.grounding["mu34"] + np.linspace(1.0, 0.2, width)
        tok_count = min(max_tokens, 12)
        trace = np.tile(np.linspace(-0.2, 0.2, SENSORY_DIM), (tok_count, 1))
        user_msg = messages[-1]["content"]
        reply = f"Entry (seed={seed}): reflecting on {user_msg[:24]}"
        return {
            "promptTokenCount": 18,
            "text": reply,
            "keptText": reply,
            "tokens": tok_count,
            "ended": True,
            "mean25": base25,
            "mean34": base34,
            "trace": trace,
            "signals": {"hesitation_mean": 1.25, "surprise_mean": 1.10, "sink_steps": 0, "sink_max": 0.001},
        }

    def read_clean(self, text: str, push_layer: int, read_layer: int, cancel):
        width = self.grounding["width"]
        return {
            "tokens": len(text.split()),
            "mean25": self.grounding["mu25"] + np.ones(width) * 0.25,
            "mean34": self.grounding["mu34"] - np.ones(width) * 0.25,
        }

    def close(self) -> None:
        self.closed = True


class TestLayerWriterProtocol(unittest.TestCase):
    def _make_centres(self, folder: Path, width: int = 8) -> Path:
        p = folder / "centres_25_34.npz"
        np.savez(
            p,
            mu_25=np.zeros(width, dtype=np.float64),
            mu_34=np.ones(width, dtype=np.float64),
            nu_25=np.float64(264.549),
        )
        return p

    def test_parse_request_rejects_nan_duplicates_and_unknown_fields(self) -> None:
        with self.assertRaises(WorkerError):
            parse_request('{"id":"1","command":"inspect","modelPath":NaN}')
        with self.assertRaises(WorkerError):
            parse_request('{"id":"1","id":"2","command":"shutdown"}')
        with self.assertRaises(WorkerError):
            parse_request('{"id":"1","command":"shutdown","extra":true}')

    def test_full_jsonl_lifecycle_and_push_arithmetic_without_mlx(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            centres = self._make_centres(Path(tmp), width=8)
            requests = [
                {"id": "req-1", "command": "inspect", "centresPath": str(centres)},
                {"id": "req-2", "command": "write", "messages": [{"role": "user", "content": "Too early."}]},
                {
                    "id": "req-3",
                    "command": "initialize",
                    "modelPath": "/fake/gemma-4-12b",
                    "centresPath": str(centres),
                },
                {
                    "id": "req-4",
                    "command": "write",
                    "messages": [{"role": "user", "content": "There is no work to do right now."}],
                    "maxTokens": 64,
                    "seed": 20260909,
                    "temperature": 0.7,
                },
                {
                    "id": "req-5",
                    "command": "write",
                    "messages": [{"role": "user", "content": "Earlier you wrote:\n\nFirst entry."}],
                    "maxTokens": 64,
                    "seed": 20260910,
                    "temperature": 0.7,
                    "push": {"layer": 25, "vector": [2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], "scale": 0.5},
                },
                {"id": "req-6", "command": "read", "text": "Clean post-hoc reading check"},
                {"id": "req-7", "command": "cancel", "targetId": "nonexistent"},
                {"id": "req-8", "command": "shutdown"},
            ]
            in_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
            out_buf = io.StringIO()
            engine = LayerWriterEngine(backend_factory=FakeLayerBackend)
            Server(engine=engine, input_stream=in_buf, output_stream=out_buf).run()

            replies = [json.loads(line) for line in out_buf.getvalue().splitlines() if line.strip()]
            by_id = {r["id"]: r for r in replies}
            self.assertEqual(set(by_id), {f"req-{i}" for i in range(1, 9)})
            self.assertTrue(all(r["protocolVersion"] == PROTOCOL_VERSION for r in replies))

            # req-1: inspect before initialize
            self.assertFalse(by_id["req-1"]["result"]["initialized"])
            self.assertEqual(by_id["req-1"]["result"]["grounding"]["width"], 8)

            # req-2: write before initialize fails closed
            self.assertEqual(by_id["req-2"]["type"], "error")
            self.assertEqual(by_id["req-2"]["error"]["code"], "not_initialized")

            # req-3: initialize succeeds
            self.assertEqual(by_id["req-3"]["type"], "result")
            self.assertAlmostEqual(by_id["req-3"]["result"]["nu25"], 264.549)

            # req-4 vs req-5: unpushed vs pushed write; push shifts d25 toward axis 0 and records L2=1.0
            unpushed = by_id["req-4"]["result"]
            pushed = by_id["req-5"]["result"]
            self.assertFalse(unpushed["receipt"]["pushApplied"])
            self.assertTrue(pushed["receipt"]["pushApplied"])
            self.assertAlmostEqual(pushed["receipt"]["pushL2"], 1.0, places=5)
            self.assertGreater(pushed["d25"][0], unpushed["d25"][0])
            self.assertAlmostEqual(float(np.linalg.norm(pushed["d25"])), 1.0, places=6)
            self.assertEqual(len(pushed["trace"][0]), SENSORY_DIM)

            # req-6: clean read returns unit directions
            read_res = by_id["req-6"]["result"]
            self.assertEqual(read_res["tokens"], 4)
            self.assertAlmostEqual(float(np.linalg.norm(read_res["d25"])), 1.0, places=6)

            # req-7: out-of-band cancel reply
            self.assertFalse(by_id["req-7"]["result"]["cancellationRequested"])

            # req-8: shutdown closes backend cleanly
            self.assertTrue(by_id["req-8"]["result"]["shutdown"])
            self.assertTrue(engine.backend.closed)


if __name__ == "__main__":
    unittest.main()
