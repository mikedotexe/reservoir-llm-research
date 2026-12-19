#!/usr/bin/env python3
"""Tidal silence: between-turn crest/ebb gating and within-turn clause-pause breathing.

Runs on the app's canonical six-reservoir reference (research/arms/beneath_reference.py) and
Gemma 4 12B layer hook (research/arms/native_memory.py) at push layer 25, clean read layer 34,
280 tokens, temperature 0.7, seeds 20260909 / 20260910 / 20260911 (replicates 1 / 2 / 3).

Arms per seed:
  intact_shadow  no push on any turn (reused from --intact-from after verifying turns 1-2 match
                 bit-for-bit, or generated fresh when --intact-from is omitted).
  own_coupled    coupled six reservoirs, push applied on every token of turns 3..T.
  tidal_ebbs     coupled six reservoirs, push applied ONLY on crest turns (amplitude >= 0.50)
                 and exact 0.0 on ebb turns (amplitude < 0.50).
  pause_tide     coupled six reservoirs, push applied ONLY on a 3-token decaying envelope
                 (1.00, 0.65, 0.35) at entry start and right after sentence/clause/line pauses
                 (., ?, !, :, ;, or newline), exact 0.0 on all mid-sentence tokens.

One model process at a time: checks other instrument processes before loading the model and
before every generated entry. Halts cleanly if a STOP file appears in --out; resumes per seed/arm.
Laptop apparatus only; never evidence about Astrid or Minime.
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

FORMAT = "tidal-silence-v1"
REPLICATE_FOR_SEED = {20260909: 1, 20260910: 2, 20260911: 3, 20260912: 4}
ARMS = ("intact_shadow", "own_coupled", "tidal_ebbs", "pause_tide")
PUSH_LAYER, READ_LAYER = 25, 34
CREST_AMPLITUDE_GATE = 0.50
PAUSE_ENVELOPE = (1.00, 0.65, 0.35)
PAUSE_BOUNDARY = re.compile(r"(?:[.?!:;][\"')\]\s]*|\n\s*)$")

OTHER_MODEL_SCRIPTS = (
    "subverbal_reservoir_journal.py",
    "subverbal_controls.py",
    "native_memory.py",
    "journal_notes.py",
    "fork_chain.py",
    "two_writers_one_room.py",
    "ollama_beneath.py",
    "oscillatory-reservoirs/probes/",
)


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
        if waited % 300 == 0:
            note(f"waiting for the GPU ({len(others)} other process): {others[0]}")
        time.sleep(20)
        waited += 20


def is_pause_trigger(piece: str) -> bool:
    return bool(PAUSE_BOUNDARY.search(piece or ""))


def write_breathing(
    env,
    NM,
    ids: list[int],
    max_tokens: int,
    seed: int,
    lean: np.ndarray | None,
    temperature: float,
    lean_layer: int,
    pause_gated: bool,
) -> dict:
    """When pause_gated is False, delegates directly to NM.write so non-pause arms execute the
    exact same code path bit-for-bit. When pause_gated is True, scales `lean` at each generated
    step by PAUSE_ENVELOPE at entry opening and after punctuation/newline boundaries, and 0.0
    on all mid-sentence tokens."""
    if not pause_gated or lean is None:
        res = NM.write(
            env,
            ids,
            max_tokens,
            seed,
            lean=None if lean is None else lean.astype(np.float32),
            temperature=temperature,
            lean_layer=lean_layer,
        )
        tok_n = int(res["tokens"])
        pushed = tok_n if lean is not None else 0
        res["pushed_tokens"] = pushed
        res["untouched_tokens"] = tok_n - pushed
        res["mean_token_scale"] = 1.0 if lean is not None else 0.0
        return res

    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler

    mx, model = env.mx, env.model
    sampler = make_sampler(temp=temperature, top_p=0.95, top_k=64) if temperature > 0 else make_sampler(temp=0.0)
    n = len(ids)
    first = n - 1
    cache = make_prompt_cache(model)
    tokens = mx.array(ids)
    vec = mx.array(lean.astype(np.float32))
    box = {"adding": False, "scale": 0.0}
    add_at = int(lean_layer)

    def tap(h):
        box["h"] = h[0, -1, :]
        if box["adding"] and add_at == env.layer and box["scale"] > 0.0:
            return h + (vec * box["scale"]).astype(h.dtype)
        return h

    def push(h):
        if box["adding"] and box["scale"] > 0.0:
            return h + (vec * box["scale"]).astype(h.dtype)
        return h

    hesitation, surprise, states, out, sinks, scales = [], [], [], [], [], []
    ended = False
    NM.TAPS.clear()
    NM.HIDE["sliding"] = NM.HIDE["global"] = None
    try:
        if first > 0:
            model(tokens[None, :first], cache=cache)
            mx.eval([c.state for c in cache])
        NM.TAPS[env.layer] = tap
        if add_at != env.layer:
            NM.TAPS[add_at] = push

        mx.random.seed(int(seed))
        y = tokens[n - 1 : n]
        box["adding"] = True
        env_idx: int | None = 0  # open entry with the 3-token breathing envelope
        for i in range(max_tokens):
            scale = PAUSE_ENVELOPE[env_idx] if (env_idx is not None and env_idx < len(PAUSE_ENVELOPE)) else 0.0
            box["scale"] = float(scale)
            logits = model(y[None], cache=cache)[:, -1, :].astype(mx.float32)
            sink = mx.exp(mx.logsumexp(mx.where(env.never, logits, -1e9), axis=-1) - mx.logsumexp(logits, axis=-1))
            logits = mx.where(env.never, -1e9, logits)
            logp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
            y = sampler(logp)
            token = int(y.item())
            if token in env.stops:
                ended = True
                break
            scales.append(scale)
            sinks.append(float(sink.item()))
            hesitation.append(float((-(mx.exp(logp) * logp).sum()).item()) / math.log(2))
            surprise.append(float(-logp[0, token].item()) / math.log(2))
            states.append(np.array(box["h"].astype(mx.float32)))
            out.append(token)
            piece = env.tokenizer.decode([token])
            if is_pause_trigger(piece):
                env_idx = 0
            elif env_idx is not None:
                env_idx = env_idx + 1 if (env_idx + 1) < len(PAUSE_ENVELOPE) else None
    finally:
        NM.TAPS.clear()
        NM.HIDE["sliding"] = NM.HIDE["global"] = None

    text = env.tokenizer.decode(out)
    pushed = sum(1 for sc in scales if sc > 0.0)
    return {
        "text": text,
        "ids": out,
        "tokens": len(out),
        "ended": ended,
        "states": np.stack(states) if states else np.zeros((0, len(lean)), dtype=np.float32),
        "hesitation": np.array(hesitation, dtype=np.float32),
        "surprise": np.array(surprise, dtype=np.float32),
        "sinks": np.array(sinks, dtype=np.float32),
        "pushed_tokens": pushed,
        "untouched_tokens": len(scales) - pushed,
        "mean_token_scale": float(np.mean(scales)) if scales else 0.0,
    }


def evaluate(env, NM, result: dict, mu25: np.ndarray, mu34: np.ndarray, ground: dict):
    kept = NM.kept_text(result)
    if not result.get("ended"):
        cleaned = re.sub(r"(?:\n+\s*[*_#-]*\d+\.\s*[*_]*)$", "", kept).rstrip()
        if cleaned:
            kept = NM.trim(cleaned)
    body_ids = list(env.tokenizer.encode(kept, add_special_tokens=False)) or list(result["ids"])
    got = NM.read_ids(env, body_ids, [PUSH_LAYER, READ_LAYER])
    d25 = B.unit(got[PUSH_LAYER].mean(axis=0) - mu25)
    d34 = B.unit(got[READ_LAYER].mean(axis=0) - mu34)
    trace = (
        NM.inputs(ground, result["states"], result["hesitation"], result["surprise"])
        if len(result["states"]) > 0
        else np.zeros((1, B.SENSORY_DIM))
    )
    sig = NM.signals(result)
    return kept, d25, d34, trace, sig


class ArmStore:
    def __init__(self, folder: Path):
        self.dir = folder
        self.dir.mkdir(parents=True, exist_ok=True)
        self.rows: list[dict] = []
        self.d25: list[np.ndarray] = []
        self.d34: list[np.ndarray] = []
        self.c25: list[np.ndarray] = []

    def add(self, row: dict, d25: np.ndarray, d34: np.ndarray, c25: np.ndarray) -> None:
        self.rows.append(row)
        self.d25.append(np.asarray(d25, dtype=np.float32))
        self.d34.append(np.asarray(d34, dtype=np.float32))
        self.c25.append(np.asarray(c25, dtype=np.float32))
        with (self.dir / "entries.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        np.save(self.dir / "dirs_25.npy", np.stack(self.d25))
        np.save(self.dir / "dirs_34.npy", np.stack(self.d34))
        np.save(self.dir / "leans_25.npy", np.stack(self.c25))


def copy_verified_intact(src_seed_dir: Path, dst_arm_dir: Path, shared_turns: dict[int, dict]) -> bool:
    """Copy intact_shadow from subverbal-controls-2026-12-18 if turns 1 and 2 match bit-for-bit."""
    src = src_seed_dir / "intact_shadow"
    entries_path = src / "entries.jsonl"
    dirs25_path = src / "dirs_25.npy"
    if not (entries_path.exists() and dirs25_path.exists()):
        return False
    rows = [json.loads(l) for l in entries_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if len(rows) < 2:
        return False
    for t in (1, 2):
        if rows[t - 1]["text"] != shared_turns[t]["row"]["text"]:
            return False
    d25 = np.load(dirs25_path)
    d34_path = src / "dirs_34.npy"
    d34 = np.load(d34_path) if d34_path.exists() else np.zeros_like(d25)
    store = ArmStore(dst_arm_dir)
    width = d25.shape[1]
    for idx, r in enumerate(rows):
        turn = idx + 1
        out_row = {
            "format": FORMAT,
            "arm": "intact_shadow",
            "seed": r["seed"],
            "turn": turn,
            "turn_seed": r["turn_seed"],
            "replicate_id": r["replicate_id"],
            "applied": False,
            "tide_phase": "baseline",
            "amplitude": 0.0,
            "composed_strength": 0.0,
            "strength": 0.0,
            "pushed_tokens": 0,
            "untouched_tokens": int(r["tokens"]),
            "mean_token_scale": 0.0,
            "prompt_sha256": r["prompt_sha256"],
            "text": r["text"],
            "tokens": r["tokens"],
            "ended": r["ended"],
            "sink_steps": r.get("sink_steps", 0),
            "hesitation_mean": r.get("hesitation_mean"),
            "surprise_mean": r.get("surprise_mean"),
            "sources": {},
            "reused_from_controls": True,
        }
        store.add(out_row, d25[idx], d34[idx], np.zeros(width, dtype=np.float32))
    return True


def run_seed(a, NM, env, ground, mu25, mu34, nu, starts, seed: int, note) -> bool:
    out = Path(a.out)
    seed_dir = out / f"seed-{seed}"
    rid = REPLICATE_FOR_SEED[seed]
    width = len(mu25)

    # Generate shared turns 1 and 2 once per seed (no push in any arm).
    shared: dict[int, dict] = {}
    earlier_text = None
    for turn in (1, 2):
        if (out / "STOP").exists():
            note("STOP file found; halting")
            return False
        waited = wait_for_gpu(note)
        t0 = time.time()
        ids = NM.render(env, NM.journal_messages(earlier_text))
        t_seed = NM.turn_seed(seed, turn)
        res = write_breathing(env, NM, ids, a.max_tokens, t_seed, None, a.temperature, PUSH_LAYER, False)
        kept, d25, d34, trace, sig = evaluate(env, NM, res, mu25, mu34, ground)
        earlier_text = kept
        shared[turn] = {
            "kept": kept,
            "d25": d25,
            "d34": d34,
            "trace": trace,
            "row": {
                "format": FORMAT,
                "seed": seed,
                "turn": turn,
                "turn_seed": t_seed,
                "replicate_id": rid,
                "applied": False,
                "tide_phase": "warmup",
                "amplitude": 0.0,
                "composed_strength": 0.0,
                "strength": 0.0,
                "pushed_tokens": 0,
                "untouched_tokens": int(res["tokens"]),
                "mean_token_scale": 0.0,
                "prompt_sha256": NM.sha(json.dumps(ids)),
                "text": kept,
                "tokens": res["tokens"],
                "ended": res["ended"],
                "sink_steps": sig["sink_steps"],
                "hesitation_mean": sig["hesitation_mean"],
                "surprise_mean": sig["surprise_mean"],
                "sources": {},
                "waited_seconds": waited,
                "seconds": round(time.time() - t0, 2),
                "at": NM.now(),
            },
        }
        note(f"seed {seed} shared turn {turn} | {res['tokens']} tok {time.time() - t0:.0f}s | {' '.join(kept.split())[:58]}")

    for arm in a.arms:
        arm_dir = seed_dir / arm
        if (arm_dir / "entries.jsonl").exists():
            existing = [l for l in (arm_dir / "entries.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            if len(existing) >= a.turns:
                note(f"seed {seed} {arm}: already complete ({len(existing)} entries), skipping")
                continue

        if arm == "intact_shadow" and a.intact_from:
            src_seed = Path(a.intact_from) / f"seed-{seed}"
            if copy_verified_intact(src_seed, arm_dir, shared):
                note(f"seed {seed} intact_shadow: verified bit-for-bit on turns 1-2 and copied 20 entries from controls")
                continue
            note(f"seed {seed} intact_shadow: controls mismatch or absent; generating fresh")

        cfg = B.Config(
            coupling=B.COUPLED,
            replicate=rid,
            steps_per_turn=a.steps,
            burnin_steps=a.burnin,
            max_strength=a.max_strength,
        )
        bridge = B.Bridge(cfg, width, starts)
        store = ArmStore(arm_dir)

        for turn in range(1, a.turns + 1):
            if (out / "STOP").exists():
                note("STOP file found; halting")
                return False
            if turn in (1, 2):
                sh = shared[turn]
                _ = bridge.compose()
                fills = bridge.advance(sh["trace"])
                row = {**sh["row"], "arm": arm, "fills_mean_pct": round(float(np.mean(fills[:, -1])), 2)}
                store.add(row, sh["d25"], sh["d34"], np.zeros(width, dtype=np.float32))
                continue

            bridge.absorb(turn - 2, np.asarray(store.d25[turn - 3], dtype=np.float64))
            composed = bridge.compose()
            amp = float(composed["amplitude"])
            comp_str = float(composed["strength"])
            c_dir = np.asarray(composed["direction"], dtype=np.float32) if composed["direction"] is not None else np.zeros(width, dtype=np.float32)
            raw_push = B.vector(composed, nu)

            if arm == "intact_shadow":
                applied = False
                tide_phase = "baseline"
                eff_push = None
                pause_gated = False
            elif arm == "own_coupled":
                applied = raw_push is not None and comp_str > 0.0
                tide_phase = "continuous"
                eff_push = raw_push if applied else None
                pause_gated = False
            elif arm == "tidal_ebbs":
                is_crest = amp >= a.crest_gate
                applied = is_crest and raw_push is not None and comp_str > 0.0
                tide_phase = "crest" if is_crest else "ebb"
                eff_push = raw_push if applied else None
                pause_gated = False
            elif arm == "pause_tide":
                applied = raw_push is not None and comp_str > 0.0
                tide_phase = "pause_breathing"
                eff_push = raw_push if applied else None
                pause_gated = True
            else:
                raise ValueError(f"unknown arm {arm}")

            waited = wait_for_gpu(note)
            t0 = time.time()
            earlier = store.rows[-1]["text"]
            ids = NM.render(env, NM.journal_messages(earlier))
            t_seed = NM.turn_seed(seed, turn)
            res = write_breathing(
                env, NM, ids, a.max_tokens, t_seed, eff_push, a.temperature, PUSH_LAYER, pause_gated
            )
            kept, d25, d34, trace, sig = evaluate(env, NM, res, mu25, mu34, ground)
            fills = bridge.advance(trace)
            deep = [float(d25 @ store.d25[j]) for j in range(turn - 2)]
            eff_strength = comp_str if applied else 0.0
            row = {
                "format": FORMAT,
                "arm": arm,
                "seed": seed,
                "turn": turn,
                "turn_seed": t_seed,
                "replicate_id": rid,
                "applied": applied,
                "tide_phase": tide_phase,
                "amplitude": round(amp, 5),
                "composed_strength": round(comp_str, 5),
                "strength": round(eff_strength, 5),
                "pushed_tokens": int(res["pushed_tokens"]),
                "untouched_tokens": int(res["untouched_tokens"]),
                "mean_token_scale": round(float(res["mean_token_scale"]), 4),
                "prompt_sha256": NM.sha(json.dumps(ids)),
                "text": kept,
                "tokens": int(res["tokens"]),
                "ended": bool(res["ended"]),
                "sink_steps": int(sig["sink_steps"]),
                "hesitation_mean": sig["hesitation_mean"],
                "surprise_mean": sig["surprise_mean"],
                "max_deep_past_cos_25": round(max(deep), 4) if deep else None,
                "sources": {str(k): round(v, 4) for k, v in composed["sources"].items()},
                "fills_at_compose": [round(v, 2) for v in composed["fillsPct"]],
                "fills_mean_pct": round(float(np.mean(fills[:, -1])), 2),
                "waited_seconds": waited,
                "seconds": round(time.time() - t0, 2),
                "at": NM.now(),
            }
            store.add(row, d25, d34, c_dir)
            untouched_pct = 100.0 * row["untouched_tokens"] / max(1, row["tokens"])
            note(
                f"seed {seed} turn {turn:2d} | {arm:13s} ({tide_phase:15s}) | "
                f"amp {amp:.2f} str {eff_strength:.3f} | zero-tok {untouched_pct:4.0f}% | "
                f"deep {row['max_deep_past_cos_25']} | {res['tokens']} tok {row['seconds']:.0f}s"
            )
    return True


def cmd_run(a: argparse.Namespace) -> None:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    import native_memory as NM

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    log = out / "run.log"

    def note(msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        with log.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    ground = NM.load_ground(a.ground)
    with np.load(a.centres) as z:
        mu25 = np.asarray(z["mu_25"], np.float64)
        mu34 = np.asarray(z["mu_34"], np.float64)
        nu = float(z["nu_25"])

    note("preparing the six reservoirs on CPU")
    starts = B.prepare(a.burnin)
    (out / "experiment.json").write_text(
        json.dumps(
            {
                "format": FORMAT,
                "model": a.model,
                "push_layer": PUSH_LAYER,
                "read_layer": READ_LAYER,
                "nu_25": nu,
                "seeds": list(a.seeds),
                "arms": list(a.arms),
                "turns": a.turns,
                "max_tokens": a.max_tokens,
                "temperature": a.temperature,
                "steps_per_turn": a.steps,
                "burnin_steps": a.burnin,
                "max_strength": a.max_strength,
                "crest_gate": a.crest_gate,
                "pause_envelope": list(PAUSE_ENVELOPE),
                "intact_from": str(a.intact_from) if a.intact_from else None,
                "started_at": NM.now(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    wait_for_gpu(note)
    note(f"loading {a.model}")
    env = NM.load_model(a.model, READ_LAYER)
    for seed in a.seeds:
        if not run_seed(a, NM, env, ground, mu25, mu34, nu, starts, seed, note):
            return
    note("all seeds and arms finished")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out", required=True)
    r.add_argument("--centres", required=True)
    r.add_argument("--ground", required=True)
    r.add_argument("--intact-from", default=None, help="optional subverbal-controls folder to reuse verified intact_shadow")
    r.add_argument("--model", default="mlx-community/gemma-4-12B-it-bf16")
    r.add_argument("--seeds", nargs="+", type=int, default=[20260909, 20260910, 20260911])
    r.add_argument("--arms", nargs="+", default=list(ARMS), choices=list(ARMS))
    r.add_argument("--turns", type=int, default=20)
    r.add_argument("--max-tokens", type=int, default=280)
    r.add_argument("--temperature", type=float, default=0.7)
    r.add_argument("--steps", type=int, default=155)
    r.add_argument("--burnin", type=int, default=3200)
    r.add_argument("--max-strength", type=float, default=0.145)
    r.add_argument("--crest-gate", type=float, default=CREST_AMPLITUDE_GATE)
    r.set_defaults(func=cmd_run)
    return p


def main() -> None:
    a = build_parser().parse_args()
    for s in a.seeds:
        if s not in REPLICATE_FOR_SEED:
            raise SystemExit(f"seed {s} must be in {list(REPLICATE_FOR_SEED)}")
    a.func(a)


if __name__ == "__main__":
    main()
