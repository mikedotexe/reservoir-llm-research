#!/usr/bin/env python3
"""Write the fixture that holds the core's beneath module to its Python twin.

Runs research/arms/beneath_reference.py through a short fixed script and writes
desktop/ReservoirScope/crates/reservoir-core/tests/fixtures/beneath-parity.json; the core's
tests/beneath_parity.rs replays the same inputs through crates/reservoir-core/src/beneath.rs and
compares.

Two scripts, each a coupled case (replicate 2) and an isolated one (replicate 3), four turns with
directions of width 8 (turn t: from turn 3 on, absorb the direction of entry t-2; compose;
advance with trace t):
  setCases  from set starts (`set_starts(31000)`, no burn-in), 30 steps a turn: the quick test;
  cases     from one 1200-step preparation, 60 steps a turn: the full test, run on request.
Directions and traces come from SplitMix64, so they are exact in both languages.

Recorded: the fixed matrices' checksums, each start's fill, x and v, and per turn the rates, the
composed push (amplitude, strength, direction, sources, weights) and every fifth fill; x and v
after the last turn. Numpy only; no model is loaded.

Usage: beneath_parity_fixture.py [--out PATH]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "research" / "arms"))

import numpy as np  # noqa: E402

import beneath_reference as B  # noqa: E402

OUT = ROOT / "desktop/ReservoirScope/crates/reservoir-core/tests/fixtures/beneath-parity.json"
WIDTH = 8
TURNS = 4
STEPS = 60
BURNIN = 1200
SET_SEED = 31_000
SET_STEPS = 30
NU = 264.549


def directions() -> list[list[float]]:
    out = []
    for t in range(1, TURNS + 1):
        rng = B.SplitMix64(9_000 + t)
        out.append([rng.signed() for _ in range(WIDTH)])
    return out


def traces() -> list[list[float]]:
    out = []
    for t in range(1, TURNS + 1):
        rng = B.SplitMix64(7_000 + t)
        tokens = 20 + 7 * t
        out.append([rng.normal() for _ in range(tokens * B.SENSORY_DIM)])
    return out


def floats(a) -> list[float]:
    return [float(v) for v in np.asarray(a, dtype=np.float64).ravel()]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=str(OUT))
    a = p.parse_args()

    dirs, trs = directions(), traces()
    starts = B.prepare(BURNIN)
    fixture = {
        "format": "beneath-parity-v1",
        "source": "probes/beneath_parity_fixture.py over research/arms/beneath_reference.py",
        "width": WIDTH,
        "nu": NU,
        "burninSteps": BURNIN,
        "directions": dirs,
        "traces": trs,
        "matrices": {
            "weightsSum": float(sum(float(B.weights_for(k).sum()) for k in range(B.RESERVOIRS))),
            "beamFastSum": float(B.beam(700_200)[0].sum()),
            "beamAxonSum": float(B.beam(700_200)[1].sum()),
            "sensorySum": float(np.abs(B.sensory_projection()).sum()),
        },
        "starts": [{"fill": float(s["fill"]), "x": floats(s["x"]), "v": floats(s["v"]),
                    "covTrace": float(np.trace(s["cov"]))} for s in starts],
        "cases": [],
    }
    fixture["setStartsSeed"] = SET_SEED
    fixture["setCases"] = [run_case(B.set_starts(SET_SEED), coupling, replicate, SET_STEPS, dirs, trs)
                           for coupling, replicate in ((B.COUPLED, 2), (B.ISOLATED, 3))]
    for coupling, replicate in ((B.COUPLED, 2), (B.ISOLATED, 3)):
        fixture["cases"].append(run_case(starts, coupling, replicate, STEPS, dirs, trs))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(fixture, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size} bytes)")


def run_case(starts, coupling, replicate, steps, dirs, trs) -> dict:
    """Four turns of one bridge: from turn 3, absorb entry t-2; compose; advance with trace t."""
    cfg = B.Config(coupling=coupling, replicate=replicate, steps_per_turn=steps, burnin_steps=BURNIN)
    bridge = B.Bridge(cfg, WIDTH, starts)
    turns = []
    for t in range(1, TURNS + 1):
        rates = bridge.absorb(t - 2, np.asarray(dirs[t - 3])) if t >= 3 else []
        composed = bridge.compose()
        push = B.vector(composed, NU)
        fills = bridge.advance(np.asarray(trs[t - 1]))
        turns.append({
            "turn": t,
            "rates": [float(r) for r in rates],
            "activeVessels": composed["activeVessels"],
            "weights": floats(composed["weights"]),
            "amplitude": float(composed["amplitude"]),
            "strength": float(composed["strength"]),
            "direction": floats(composed["direction"]),
            "sources": {str(k): float(v) for k, v in composed["sources"].items()},
            "push": floats(push) if push is not None else [],
            "fillsEveryFifth": [floats(row[::5]) for row in fills],
            "fillsLast": floats(fills[:, -1]),
            **({"x": floats(bridge.x), "v": floats(bridge.v)} if t == TURNS else {}),
        })
    return {"config": cfg.to_core(), "turns": turns}


if __name__ == "__main__":
    main()
