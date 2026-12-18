#!/usr/bin/env python3
"""Two writers in one room: Gemma 4 12B writes two journals side by side, each pushed beneath its
words by six oscillating reservoirs, with the two sets of reservoirs kept apart or joined.

Neither writer is ever shown the other's text. Each sees the instrument's standing text, the open
note and its own previous entry whole under "Earlier you wrote:". Whatever passes between them
runs only through the reservoirs.

Arms (writer A samples from seed 20260921 and owns reservoir replicate 1; B, 20260922 and 2,
and B's reservoirs run 6% faster and start half a cycle later):
  none          no push: the two writers simply run side by side (the baseline for likeness).
  apart         each writer's six coupled reservoirs push with its own older entries; the two
                sets of six are not joined.
  room_rhythm   the twelve reservoirs are joined by one beam, so the two sets' tides can fall
                into step; each push is still made only of its own writer's older entries.
  room_content  joined as in room_rhythm, and each set's vessels take in the pair's entries from
                two turns back (the two directions summed), so the pushes share content too.

The reservoirs are the app's: research/arms/beneath_reference.py, the twin of the core's
beneath.rs. The writing and the clean readings are the instrument's (research/arms/
native_memory.py), as in the sub-verbal controls: push at layer 25, read at layer 34, the centres
from the bridge's first run, 280 tokens, temperature 0.7. Turns 1 and 2 carry no push and are
shared by every arm. Laptop apparatus; never evidence about Astrid or Minime.

One model process at a time: before loading the model and before each entry the runner waits
while another instrument process runs. A STOP file in --out halts it; it does not resume, so
start again in a fresh --out. Paths to the grounding files are arguments.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "research" / "arms", ROOT / "probes"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import beneath_reference as B  # noqa: E402

FORMAT = "two-writers-one-room-v1"
WRITERS = (("A", 20260921, 1), ("B", 20260922, 2))
ARMS = ("none", "apart", "room_rhythm", "room_content")
PUSH_LAYER, READ_LAYER = 25, 34
ROOM_BEAM_SEED = 710_000
# Two writers keep different natural rhythms: B's reservoirs run 6% faster. Without this, two
# copies of the same six reservoirs keep a fixed phase offset whether joined or not; with it,
# apart they drift and in one room the beam can pull them into step (reservoir-only check
# of December 18: phase locking 0.54 and 0.76 apart, 0.77 and 0.91 in a room).
TEMPO_SCALE = {"A": 1.0, "B": 1.06}
OTHER_MODEL_SCRIPTS = ("subverbal_reservoir_journal.py", "subverbal_controls.py", "native_memory.py",
                       "journal_notes.py", "fork_chain.py",
                       "ollama_beneath.py", "oscillatory-reservoirs/probes/")


def other_model_processes() -> list[str]:
    me, found = os.getpid(), []
    for script in OTHER_MODEL_SCRIPTS:
        out = subprocess.run(["pgrep", "-fl", script], capture_output=True, text=True).stdout
        for line in out.splitlines():
            head = line.split(maxsplit=1)
            if head and head[0].isdigit() and int(head[0]) != me:
                found.append(line[:160])
    return found


def wait_for_gpu(note) -> int:
    waited = 0
    while True:
        others = other_model_processes()
        if not others:
            return waited
        if waited % 600 == 0:
            note(f"waiting for the GPU ({len(others)} other process): {others[0]}")
        time.sleep(30)
        waited += 30


def beam_k(seed: int, k_count: int) -> tuple[np.ndarray, np.ndarray]:
    """The coupled substrate for k_count reservoirs, all to all, as the twin builds it for six."""
    n = B.NODES
    rng = B.SplitMix64(seed)
    fast = np.zeros((k_count, k_count, n, n))
    axon = np.zeros((k_count, k_count, n, n))
    scale = 1.0 / math.sqrt(max(B.BEAM_DENSITY * n * max(k_count - 1, 1), 1e-12))
    for k in range(k_count):
        for j in range(k_count):
            if k == j:
                continue
            for r in range(n):
                for c in range(n):
                    s_fast = rng.signed() if rng.unit() < B.BEAM_DENSITY else 0.0
                    v_exc = rng.unit() if rng.unit() < B.BEAM_DENSITY else 0.0
                    fast[k, j, r, c] = s_fast * scale
                    axon[k, j, r, c] = v_exc
        sums = axon[k].sum(axis=(0, 2), keepdims=True)
        axon[k] = axon[k] / np.maximum(sums, 1e-12)
    return fast, axon


class Room:
    """Two writers' bridges whose twelve reservoirs share one beam. Each keeps its own weights,
    noise, fatigue, vessels and ripple; only the beam's drive crosses between them."""

    def __init__(self, a: B.Bridge, b: B.Bridge):
        self.a, self.b = a, b
        self.strength = a.config.beam_strength
        self.fast, self.axon = beam_k(ROOM_BEAM_SEED, 2 * B.RESERVOIRS)
        x = np.vstack([a.x, b.x])
        self.axon_base = np.einsum("kjrc,jc->kr", self.axon, np.maximum(x, 0.0))
        a.theta = a.theta + self.strength * self.axon_base[: B.RESERVOIRS]
        b.theta = b.theta + self.strength * self.axon_base[B.RESERVOIRS:]

    def advance(self, trace_a, trace_b) -> tuple[np.ndarray, np.ndarray]:
        n_steps, n, six = int(self.a.config.steps_per_turn), B.NODES, B.RESERVOIRS
        ripples = (self.a.ripple(trace_a, n_steps), self.b.ripple(trace_b, n_steps))
        fills = np.zeros((2 * six, n_steps))
        for step in range(n_steps):
            x = np.vstack([self.a.x, self.b.x])
            ext = (0.35 * self.strength) * np.einsum("kjrc,jc->kr", self.fast, x)
            axonal = np.einsum("kjrc,jc->kr", self.axon, np.maximum(x, 0.0))
            self.axon_base = self.axon_base + (B.DT / 180.0) * (axonal - self.axon_base)
            ext[0] = ext[0] + ripples[0][step]
            ext[six] = ext[six] + ripples[1][step]
            for side, br in enumerate((self.a, self.b)):
                sl = slice(side * six, (side + 1) * six)
                tf = (np.asarray(B.TEMPO, dtype=np.float64) * br.config.tempo_scale)[:, None]
                eff = B.GAIN_LOW + (B.GAIN_HIGH - B.GAIN_LOW) * (1.0 - br.v)
                drive = np.einsum("kij,kj->ki", br.weights, eff * br.x)
                noise = np.vstack([br.rngs[k].normals(n, B.BASE_NOISE) for k in range(six)])
                br.x = np.clip((1.0 - B.LEAK) * br.x + B.LEAK * np.tanh(drive + ext[sl]) + noise, -1.0, 1.0)
                la = np.abs(br.x)
                ai = 0.20 * la + 0.80 * np.mean(la, axis=1, keepdims=True) + self.strength * axonal[sl]
                br.u1 = br.u1 + (tf * B.DT / 14.0) * (ai - br.u1)
                br.u2 = br.u2 + (tf * B.DT / 14.0) * (br.u1 - br.u2)
                br.theta = br.theta + (B.DT / 180.0) * (ai - br.theta)
                br.v = br.v + (tf * B.DT / 16.0) * (1.0 / (1.0 + np.exp(-90.0 * (br.u2 - br.theta))) - br.v)
                for k in range(six):
                    br.cov[k], br.fill[k] = B.observe_fill(br.cov[k], br.x[k], float(br.fill[k]))
                fills[sl, step] = 100.0 * br.fill
        self.a.total_steps += n_steps
        self.b.total_steps += n_steps
        return fills[:six], fills[six:]


def evaluate(env, NM, result, mu25, mu34, ground):
    """The kept text, its clean unit directions at the push and read layers, and the token trace."""
    kept = NM.kept_text(result)
    if not result.get("ended"):
        cleaned = re.sub(r"(?:\n+\s*[*_#-]*\d+\.\s*[*_]*)$", "", kept).rstrip()
        if cleaned:
            kept = NM.trim(cleaned)
    ids = list(env.tokenizer.encode(kept, add_special_tokens=False)) or list(result["ids"])
    got = NM.read_ids(env, ids, [PUSH_LAYER, READ_LAYER])
    d25 = B.unit(got[PUSH_LAYER].mean(axis=0) - mu25)
    d34 = B.unit(got[READ_LAYER].mean(axis=0) - mu34)
    if len(result["states"]) > 0:
        trace = NM.inputs(ground, result["states"], result["hesitation"], result["surprise"])
    else:
        trace = np.zeros((1, B.SENSORY_DIM))
    return kept, d25, d34, trace


class Journal:
    """One writer's entries in one arm, saved as they come."""

    def __init__(self, folder: Path):
        self.dir = folder
        self.dir.mkdir(parents=True, exist_ok=True)
        self.rows: list[dict] = []
        self.d25: list[np.ndarray] = []
        self.d34: list[np.ndarray] = []

    def add(self, row: dict, d25: np.ndarray, d34: np.ndarray) -> None:
        self.rows.append(row)
        self.d25.append(np.asarray(d25, dtype=np.float32))
        self.d34.append(np.asarray(d34, dtype=np.float32))
        with (self.dir / "entries.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        np.save(self.dir / "dirs_25.npy", np.stack(self.d25))
        np.save(self.dir / "dirs_34.npy", np.stack(self.d34))


def cmd_run(a: argparse.Namespace) -> None:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    import native_memory as NM

    out = Path(a.out)
    if (out / "experiment.json").exists():
        raise SystemExit(f"{out} already holds a run; this runner does not resume")
    out.mkdir(parents=True, exist_ok=True)
    log = out / "run.log"

    def note(msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        with log.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    ground = NM.load_ground(a.ground)
    with np.load(a.centres) as z:
        mu25, mu34, nu = np.asarray(z["mu_25"], np.float64), np.asarray(z["mu_34"], np.float64), float(z["nu_25"])
    note("preparing the reservoirs; B's six start half a cycle after A's")
    starts = {"A": B.prepare(a.burnin), "B": B.prepare(a.burnin, shift=0.5)}

    def bridge(arm: str, w: str, replicate: int) -> B.Bridge:
        # In a room the twelve share one beam, which replaces each set's own six-way beam.
        coupling = B.ISOLATED if arm.startswith("room") else B.COUPLED
        cfg = B.Config(coupling=coupling, replicate=replicate, steps_per_turn=a.steps, burnin_steps=a.burnin,
                       tempo_scale=TEMPO_SCALE[w])
        return B.Bridge(cfg, len(mu25), starts[w])

    bridges = {arm: {w: bridge(arm, w, rep) for w, _, rep in WRITERS} for arm in ARMS if arm != "none"}
    rooms = {arm: Room(bridges[arm]["A"], bridges[arm]["B"]) for arm in ("room_rhythm", "room_content")}
    journals = {(arm, w): Journal(out / arm / w) for arm in ARMS for w, _, _ in WRITERS}
    (out / "experiment.json").write_text(json.dumps({
        "format": FORMAT, "model": a.model, "push_layer": PUSH_LAYER, "read_layer": READ_LAYER,
        "nu_25": nu, "writers": {w: {"seed": s, "replicate": r} for w, s, r in WRITERS},
        "arms": list(ARMS), "turns": a.turns, "max_tokens": a.max_tokens, "temperature": a.temperature,
        "steps_per_turn": a.steps, "burnin_steps": a.burnin, "room_beam_seed": ROOM_BEAM_SEED, "tempo_scale": TEMPO_SCALE,
        "reservoirs": B.Config().__dict__ | {"horizons": list(B.HORIZONS)},
        "contract_sha256": NM.sha(NM.CONTRACT), "note": NM.NOTE, "started_at": NM.now(),
    }, indent=2), encoding="utf-8")
    wait_for_gpu(note)
    note(f"loading {a.model}")
    env = NM.load_model(a.model, READ_LAYER)

    shared: dict[tuple[str, int], tuple] = {}
    for turn in range(1, a.turns + 1):
        if (out / "STOP").exists():
            note("STOP file found; halting")
            return
        for arm in ARMS:
            traces = {}
            for w, seed, _ in WRITERS:
                j = journals[(arm, w)]
                if turn <= 2 and (w, turn) in shared:
                    kept, d25, d34, trace, row = shared[(w, turn)]
                    j.add({**row, "arm": arm, "shared_from": "none"}, d25, d34)
                    traces[w] = trace
                    continue
                push, composed = None, None
                if arm != "none":
                    br = bridges[arm][w]
                    if turn >= 3:
                        own = journals[(arm, w)].d25[turn - 3]
                        if arm == "room_content":
                            partner = journals[(arm, "B" if w == "A" else "A")].d25[turn - 3]
                            br.absorb(turn - 2, np.asarray(own, np.float64) + np.asarray(partner, np.float64))
                        else:
                            br.absorb(turn - 2, np.asarray(own, np.float64))
                    composed = br.compose()
                    push = B.vector(composed, nu)
                waited = wait_for_gpu(note)
                t0 = time.time()
                earlier = j.rows[-1]["text"] if j.rows else None
                ids = NM.render(env, NM.journal_messages(earlier))
                result = NM.write(env, ids, a.max_tokens, NM.turn_seed(seed, turn),
                                  lean=None if push is None else push.astype(np.float32),
                                  temperature=a.temperature, lean_layer=PUSH_LAYER)
                kept, d25, d34, trace = evaluate(env, NM, result, mu25, mu34, ground)
                partner_rows = journals[(arm, "B" if w == "A" else "A")]
                row = {
                    "format": FORMAT, "arm": arm, "writer": w, "turn": turn, "seed": seed,
                    "prompt_sha256": NM.sha(json.dumps(ids)), "text": kept, "raw_text": result["text"],
                    "tokens": result["tokens"], "ended": result["ended"],
                    "strength": float(composed["strength"]) if composed else 0.0,
                    "sources": {str(k): v for k, v in composed["sources"].items()} if composed else {},
                    "fills_pct": composed["fillsPct"] if composed else None,
                    "likeness_to_partner_same_turn_25": (float(d25 @ partner_rows.d25[turn - 1])
                                                         if len(partner_rows.d25) >= turn else None),
                    "waited_seconds": waited, "seconds": round(time.time() - t0, 2), "at": NM.now(),
                }
                j.add(row, d25, d34)
                traces[w] = trace
                if turn <= 2:
                    shared[(w, turn)] = (kept, d25, d34, trace, row)
                note(f"turn {turn:2d} | {arm:12s} | {w} | push {row['strength']:.3f} | "
                     f"{result['tokens']} tok {row['seconds']:.0f}s | {' '.join(kept.split())[:60]}")
            if arm == "apart":
                fa = bridges[arm]["A"].advance(traces["A"])
                fb = bridges[arm]["B"].advance(traces["B"])
            elif arm in rooms:
                fa, fb = rooms[arm].advance(traces["A"], traces["B"])
            else:
                continue
            with (out / arm / "fills.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"turn": turn, "A": np.round(fa, 3).tolist(), "B": np.round(fb, 3).tolist()}) + "\n")
    note("all turns written")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out", required=True)
    r.add_argument("--centres", required=True, help="centres_25_34.npz from the bridge's first run")
    r.add_argument("--ground", required=True)
    r.add_argument("--model", default="mlx-community/gemma-4-12B-it-bf16")
    r.add_argument("--turns", type=int, default=20)
    r.add_argument("--max-tokens", type=int, default=280)
    r.add_argument("--temperature", type=float, default=0.7)
    r.add_argument("--steps", type=int, default=155)
    r.add_argument("--burnin", type=int, default=3200)
    r.set_defaults(func=cmd_run)
    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
