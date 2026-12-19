#!/usr/bin/env python3
"""A local writer that speaks Ollama's chat API and writes with six reservoirs beneath the words.

Reservoir Scope talks to any loopback Ollama endpoint. Point it at this server (for example
http://127.0.0.1:11435, model "gemma4-beneath:12b") and every entry is written by Gemma 4 12B
through MLX while the six oscillating reservoirs of research/arms/beneath_reference.py (the
Python twin of the core's crates/reservoir-core/src/beneath.rs, equal to it to 1e-14) blend the
writer's own older entries and add that blend at layer 25. The app records the prompts, the
entries and its Progression as usual; this server records, per session, what the reservoirs did
(push strength, sources, the six fills) under --record.

What the model is shown is exactly what the app sends. A session starts when a request carries no
"Earlier you wrote:" (the first entry of an Open time run). A repeated request (the app retrying
a turn) gets the same reply and changes nothing. One request at a time.

  --source own    the push is made of the writer's own entries from two or more turns back
  --source none   the push is composed and recorded but never applied (the placebo)
  --coupling      coupled (the six fall into step) or isolated

Gemma 4 12B only, through the instrument's layer hook (research/arms/native_memory.py); a first
slice of the plan in desktop/ReservoirScope/PLAN-0.58.0.md, before the app launches it itself.
Laptop apparatus; never evidence about Astrid or Minime.

  HF_HUB_OFFLINE=1 <mlx python> ollama_beneath.py --centres FILE --ground FILE --record DIR
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "research" / "arms"))

import beneath_reference as B  # noqa: E402

PUSH_LAYER, READ_LAYER = 25, 34
MAX_BODY = 4 * 1024 * 1024


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Writer:
    def __init__(self, a: argparse.Namespace):
        import native_memory as NM

        self.NM, self.a = NM, a
        self.env = NM.load_model(a.model, READ_LAYER)
        self.ground = NM.load_ground(a.ground)
        with np.load(a.centres) as z:
            self.mu25, self.mu34 = np.asarray(z["mu_25"], np.float64), np.asarray(z["mu_34"], np.float64)
            self.nu = float(z["nu_25"])
        self.starts = B.prepare(a.burnin)
        self.record = Path(a.record)
        self.record.mkdir(parents=True, exist_ok=True)
        self.session = None

    def new_session(self) -> None:
        cfg = B.Config(coupling=self.a.coupling, replicate=self.a.replicate, max_strength=self.a.cap)
        name = datetime.now().strftime("session-%Y%m%d-%H%M%S")
        self.session = {"bridge": B.Bridge(cfg, len(self.mu25), self.starts), "dirs": [], "cache": {},
                        "file": self.record / f"{name}.jsonl", "name": name, "strengths": [], "fills": None,
                        "latest_sources": {}, "per_turn": []}

    def chat(self, body: dict) -> dict:
        NM, msgs = self.NM, body.get("messages") or []
        user = next((m.get("content", "") for m in reversed(msgs) if m.get("role") == "user"), "")
        opts = body.get("options") or {}
        max_tokens = int(opts.get("num_predict", 1024))
        temperature = float(opts.get("temperature", 0.7))
        seed = int(opts.get("seed", 0)) % 2**31
        key = hashlib.sha256(json.dumps([msgs, max_tokens, temperature, seed], sort_keys=True).encode()).hexdigest()
        if self.session is None or "Earlier you wrote:" not in user:
            if self.session is None or key not in self.session["cache"]:
                self.new_session()
        s = self.session
        if key in s["cache"]:
            return s["cache"][key]
        bridge, turn = s["bridge"], len(s["dirs"]) + 1
        if turn >= 3:
            bridge.absorb(turn - 2, s["dirs"][turn - 3])
        composed = bridge.compose()
        push = B.vector(composed, self.nu)
        applied = push is not None and self.a.source == "own"
        t0 = time.time()
        ids = NM.render(self.env, [{"role": m["role"], "content": m["content"]} for m in msgs])
        result = NM.write(self.env, ids, max_tokens, seed, lean=push.astype(np.float32) if applied else None,
                          temperature=temperature, lean_layer=PUSH_LAYER)
        kept = NM.kept_text(result)
        body_ids = list(self.env.tokenizer.encode(kept, add_special_tokens=False)) or list(result["ids"])
        got = NM.read_ids(self.env, body_ids, [PUSH_LAYER, READ_LAYER])
        d25 = B.unit(got[PUSH_LAYER].mean(axis=0) - self.mu25)
        closeness = max((float(d25 @ d) for d in s["dirs"][:-1]), default=None)
        trace = (NM.inputs(self.ground, result["states"], result["hesitation"], result["surprise"])
                 if len(result["states"]) else np.zeros((1, B.SENSORY_DIM)))
        fills = bridge.advance(trace)
        sources_rounded = {str(k): round(v, 4) for k, v in composed["sources"].items()}
        s["dirs"].append(d25)
        s["strengths"].append(float(composed["strength"]) if applied else 0.0)
        s["fills"] = fills
        s["latest_sources"] = sources_rounded
        s["per_turn"].append({
            "turn": turn,
            "applied": applied,
            "strength": round(float(composed["strength"]), 5),
            "amplitude": round(float(composed["amplitude"]), 5),
            "sources": sources_rounded,
            "fills_at_compose": [round(v, 2) for v in composed["fillsPct"]],
            "closeness_to_older": None if closeness is None else round(closeness, 4),
        })
        with s["file"].open("a", encoding="utf-8") as f:
            f.write(json.dumps({
                "turn": turn, "at": now(), "seed": seed, "prompt_sha256": key, "tokens": result["tokens"],
                "ended": result["ended"], "applied": applied, "source": self.a.source, "coupling": self.a.coupling,
                "strength": round(float(composed["strength"]), 5), "amplitude": round(float(composed["amplitude"]), 5),
                "sources": sources_rounded,
                "fills_at_compose": [round(v, 2) for v in composed["fillsPct"]],
                "fills_every_fifth": np.round(fills[:, ::5], 2).tolist(),
                "closeness_to_older": None if closeness is None else round(closeness, 4),
                "seconds": round(time.time() - t0, 1),
            }) + "\n")
        reply = {"model": body.get("model"), "created_at": now(),
                 "message": {"role": "assistant", "content": result["text"].strip()},
                 "done": True, "done_reason": "stop" if result["ended"] else "length",
                 "eval_count": int(result["tokens"]), "prompt_eval_count": len(ids),
                 "total_duration": int((time.time() - t0) * 1e9)}
        s["cache"][key] = reply
        print(f"{time.strftime('%H:%M:%S')} {s['name']} turn {turn:3d} | push {'on ' if applied else 'off'} "
              f"{composed['strength']:.3f} | {result['tokens']} tok {time.time() - t0:.0f}s", flush=True)
        return reply

    def status(self) -> dict:
        s = self.session
        if s is None:
            return {"session": None, "turns": 0, "strengths": [], "fills_last_turn_every_fifth": None,
                    "source": self.a.source, "coupling": self.a.coupling, "max_strength": self.a.cap,
                    "latest_sources": {}, "per_turn": []}
        return {"session": s["name"], "turns": len(s["dirs"]), "strengths": s["strengths"],
                "fills_last_turn_every_fifth": None if s["fills"] is None else np.round(s["fills"][:, ::5], 2).tolist(),
                "source": self.a.source, "coupling": self.a.coupling, "max_strength": self.a.cap,
                "latest_sources": s["latest_sources"], "per_turn": s["per_turn"]}


def serve(a: argparse.Namespace) -> None:
    writer = Writer(a)

    class Handler(BaseHTTPRequestHandler):
        def send(self, code: int, payload) -> None:
            data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json" if not isinstance(payload, bytes) else "text/plain")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/api/tags":
                self.send(200, {"models": [{"name": a.name, "model": a.name, "modified_at": now(), "size": 0,
                                            "digest": "", "details": {"family": "gemma4", "parameter_size": "12B",
                                                                      "quantization_level": "BF16"}}]})
            elif self.path == "/api/version":
                self.send(200, {"version": "beneath-0.1"})
            elif self.path == "/beneath/status":
                self.send(200, writer.status())
            elif self.path == "/":
                self.send(200, b"Ollama is running")
            else:
                self.send(404, {"error": "not found"})

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if self.path != "/api/chat" or n <= 0 or n > MAX_BODY:
                return self.send(404 if self.path != "/api/chat" else 400, {"error": "unsupported request"})
            body = json.loads(self.rfile.read(n))
            if body.get("model") != a.name or body.get("stream", True):
                return self.send(400, {"error": f"this writer serves model {a.name}, without streaming"})
            try:
                self.send(200, writer.chat(body))
            except Exception as e:  # report, keep serving
                print(f"error: {e!r}", flush=True)
                self.send(500, {"error": str(e)})

        def log_message(self, *args):
            return

    print(f"serving {a.name} on 127.0.0.1:{a.port} (source {a.source}, {a.coupling})", flush=True)
    HTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--centres", required=True, help="centres_25_34.npz (mu_25, mu_34, nu_25) for this model")
    p.add_argument("--ground", required=True, help="the instrument's ground.npz for this model")
    p.add_argument("--record", required=True, help="folder for each session's reservoir record")
    p.add_argument("--model", default="mlx-community/gemma-4-12B-it-bf16")
    p.add_argument("--name", default="gemma4-beneath:12b")
    p.add_argument("--port", type=int, default=11435)
    p.add_argument("--source", choices=("own", "none"), default="own")
    p.add_argument("--coupling", choices=(B.COUPLED, B.ISOLATED), default=B.COUPLED)
    p.add_argument("--cap", type=float, default=0.145)
    p.add_argument("--replicate", type=int, default=1)
    p.add_argument("--burnin", type=int, default=3200)
    serve(p.parse_args())


if __name__ == "__main__":
    main()
