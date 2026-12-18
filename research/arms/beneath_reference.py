#!/usr/bin/env python3
"""Six oscillating reservoirs that blend a writer's own older entries beneath its words.

The Python twin of Reservoir Scope's core module `crates/reservoir-core/src/beneath.rs`, held
equal to it by a parity fixture (`probes/beneath_parity_fixture.py` writes
`desktop/ReservoirScope/crates/reservoir-core/tests/fixtures/beneath-parity.json`, which the
core's `tests/beneath_parity.rs` replays).

Adapted, with credit, from the bridge another agent working in this repository built on
December 17 (branch `oscillatory-reservoirs`, commit 6c1c088: oscillatory_reservoirs/core.py,
ensemble.py and subverbal.py). The dynamics are that bridge's: mechanism A (intrinsic fatigue),
with its isolated and coupled ("wooden beam", all to all) substrates. What differs:

  - noise comes from SplitMix64 through Box–Muller (two draws per normal, cosine branch), so the
    app's core and this file share one generator; the first bridge drew from numpy's;
  - the six weight matrices use shipped critical gains (computed with numpy, checked against the
    core's nalgebra), so both build them bit for bit;
  - the period that spaces the six reservoirs apart is read with a direct discrete Fourier sum,
    and a period that leaves no room to search falls back to 190 steps;
  - only what the bridge used is here: mechanism A, isolated and coupled, all to all.

Between two entries of a writer:
  1. `absorb(turn, direction)` offers the unit direction of the entry from two turns back to six
     vessels; each takes it in at its own pace times how open its reservoir is now.
  2. `compose()` sums the six vessels, weighted by openness, into one push; `vector(c, nu)` is
     that push at the layer, `direction * strength * nu`, strength at most `max_strength`.
  3. `advance(trace)` runs the six reservoirs for `steps_per_turn` steps, the writer's own token
     trace rippling into reservoir 0.

Numpy only; no model is loaded here. Laptop apparatus; never evidence about Astrid or Minime.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import math

import numpy as np

MASK64 = (1 << 64) - 1
RESERVOIRS = 6
NODES = 64
SENSORY_DIM = 18
SEEDS = (101, 202, 303, 404, 505, 606)
TEMPO = (0.955, 0.973, 0.991, 1.009, 1.027, 1.045)
HORIZONS = (0.55, 0.44, 0.35, 0.27, 0.21, 0.16)
CRITICAL_GAINS = (0.507707010302816, 0.5683704694275271, 0.5659359103915329,
                  0.5171149792500997, 0.4732294974466389, 0.5117491783799308)
DENSITY = 0.18
LEAK = 0.65
DT = 1.0 / 3.0
BASE_NOISE = 0.091
RETENTION = 0.9819
GAIN_LOW = 0.64
GAIN_HIGH = 1.60
ACTIVE_THRESHOLD = 0.12
BEAM_DENSITY = 0.15
SENSORY_SEED = 880_101
FALLBACK_PERIOD = 190.0
ISOLATED = "isolated"
COUPLED = "coupled"


class SplitMix64:
    """The generator of reservoir-core/src/math.rs, bit for bit."""

    def __init__(self, seed: int):
        self.state = int(seed) & MASK64

    def next_u64(self) -> int:
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)

    def unit(self) -> float:
        return (self.next_u64() >> 11) * (1.0 / 9007199254740992.0)

    def signed(self) -> float:
        return 2.0 * self.unit() - 1.0

    def normal(self) -> float:
        """One standard normal from two draws (Box–Muller, cosine branch)."""
        u1 = self.unit()
        u2 = self.unit()
        return math.sqrt(-2.0 * math.log(1.0 - u1)) * math.cos(2.0 * math.pi * u2)

    def normals(self, n: int, sd: float) -> np.ndarray:
        return np.array([sd * self.normal() for _ in range(n)], dtype=np.float64)


@dataclass
class Config:
    coupling: str = COUPLED
    replicate: int = 1
    steps_per_turn: int = 155
    burnin_steps: int = 3200
    beam_strength: float = 0.28
    max_strength: float = 0.145
    tail: float = 0.30
    ripple_scale: float = 0.030
    fill_floor_pct: float = 54.0
    fill_ceil_pct: float = 74.5
    aperture_exponent: float = 1.4
    horizons: tuple[float, ...] = HORIZONS
    # Research only (the core has no such setting): every tempo times this, so two sets of
    # reservoirs can run at different natural rates. 1.0 leaves the twin equal to the core.
    tempo_scale: float = 1.0

    def to_core(self) -> dict:
        """The core's camelCase settings object."""
        d = asdict(self)
        return {"coupling": d["coupling"], "replicate": d["replicate"],
                "stepsPerTurn": d["steps_per_turn"], "burninSteps": d["burnin_steps"],
                "beamStrength": d["beam_strength"], "maxStrength": d["max_strength"],
                "tail": d["tail"], "rippleScale": d["ripple_scale"],
                "fillFloorPct": d["fill_floor_pct"], "fillCeilPct": d["fill_ceil_pct"],
                "apertureExponent": d["aperture_exponent"], "horizons": list(d["horizons"])}

    def validate(self) -> None:
        if self.coupling not in (ISOLATED, COUPLED):
            raise ValueError(f"coupling is {ISOLATED} or {COUPLED}")
        if not 1200 <= self.burnin_steps <= 20000:
            raise ValueError("burnin_steps must be 1200..20000")
        if len(self.horizons) != RESERVOIRS or not all(0.0 < h <= 1.0 for h in self.horizons):
            raise ValueError("six horizons, each in (0, 1]")
        if not 0.0 <= self.max_strength <= 0.5:
            raise ValueError("max_strength must be 0..0.5")


def raw_weights(seed: int) -> np.ndarray:
    rng = SplitMix64(seed)
    w = np.zeros(NODES * NODES, dtype=np.float64)
    for i in range(NODES * NODES):
        if rng.unit() < DENSITY:
            w[i] = rng.signed()
    return w.reshape(NODES, NODES)


def critical_gain(raw: np.ndarray, leak: float = LEAK) -> float:
    """The smallest positive gain g at which (1-leak)I + leak*g*W reaches the unit circle."""
    c_term = (1.0 - leak) ** 2 - 1.0
    gains = []
    for lam in np.linalg.eigvals(raw):
        rx, iy = float(lam.real), float(lam.imag)
        r2 = rx * rx + iy * iy
        if r2 < 1e-15:
            continue
        qa = leak * leak * r2
        qb = 2.0 * leak * (1.0 - leak) * rx
        disc = qb * qb - 4.0 * qa * c_term
        g = (-qb + math.sqrt(max(disc, 0.0))) / (2.0 * qa)
        if g > 0.0:
            gains.append(g)
    if not gains:
        raise ValueError("no critical gain")
    return min(gains)


def weights_for(k: int) -> np.ndarray:
    return raw_weights(SEEDS[k]) * CRITICAL_GAINS[k]


def beam(seed: int) -> tuple[np.ndarray, np.ndarray]:
    """The coupled substrate's fast synapses and excitatory axons, all to all, zero self blocks."""
    k_count, n = RESERVOIRS, NODES
    rng = SplitMix64(seed)
    fast = np.zeros((k_count, k_count, n, n), dtype=np.float64)
    axon = np.zeros((k_count, k_count, n, n), dtype=np.float64)
    fast_scale = 1.0 / math.sqrt(max(BEAM_DENSITY * n * max(k_count - 1, 1), 1e-12))
    for k in range(k_count):
        for j in range(k_count):
            if k == j:
                continue
            for r in range(n):
                for c in range(n):
                    s_fast = rng.signed() if rng.unit() < BEAM_DENSITY else 0.0
                    v_exc = rng.unit() if rng.unit() < BEAM_DENSITY else 0.0
                    fast[k, j, r, c] = s_fast * fast_scale
                    axon[k, j, r, c] = v_exc
        # Each receiving unit's incoming axons, summed in the core's order (peers, then units).
        for r in range(n):
            total = 0.0
            for j in range(k_count):
                for c in range(n):
                    total += float(axon[k, j, r, c])
            axon[k, :, r, :] = axon[k, :, r, :] / max(total, 1e-12)
    return fast, axon


def sensory_projection() -> np.ndarray:
    rng = SplitMix64(SENSORY_SEED)
    scale = 1.0 / math.sqrt(SENSORY_DIM)
    w = np.array([[rng.signed() * scale for _ in range(SENSORY_DIM)] for _ in range(NODES)])
    for c in range(SENSORY_DIM):
        total = 0.0
        for r in range(NODES):
            total += float(w[r, c])
        w[:, c] = w[:, c] - total / NODES
    return w


def observe_fill(cov: np.ndarray, x: np.ndarray, fill: float) -> tuple[np.ndarray, float]:
    """One step of the trace-normalised covariance and the reduced fill (a passive reading)."""
    n = len(x)
    rms = math.sqrt(float(x @ x) / n)
    z = x / rms if rms > 1e-12 else np.zeros(n, dtype=np.float64)
    nxt = RETENTION * cov + (1.0 - RETENTION) * np.outer(z, z)
    tr = float(np.trace(nxt))
    if rms > 1e-12 and tr > 1e-12:
        nxt = nxt * min(n / tr, 2.0)
    ev = np.clip(np.linalg.eigvalsh(nxt), 0.0, None)
    active = int((ev > ACTIVE_THRESHOLD * float(ev.mean())).sum())
    inst = max(active / n, 0.04) if active > 0 else 0.0
    return nxt, min(max(0.10 * inst + 0.90 * (1.0 - min(0.006 * DT, 0.15)) * fill, 0.0), 1.0)


def dominant_period(series: list[float]) -> float:
    """Steps per cycle at the strongest nonzero frequency of a direct discrete Fourier sum."""
    n = len(series)
    if n < 4:
        return 0.0
    arr = np.asarray(series, dtype=np.float64)
    c = arr - arr.mean()
    t = np.arange(n, dtype=np.float64)
    best_f, best_p = 0, -1.0
    for f in range(1, n // 2 + 1):
        ang = 2.0 * math.pi * f * t / n
        re = float(np.sum(c * np.cos(ang)))
        im = float(np.sum(c * np.sin(ang)))
        p = re * re + im * im
        if p > best_p:
            best_f, best_p = f, p
    return n / best_f if best_f > 0 else 0.0


def spread_index(fills: list[float], k: int, shift: float = 0.0) -> int:
    """The snapshot where reservoir k starts: a clean peak, then k sixths of a cycle on (plus
    `shift` whole cycles, for research only; the core has no shift)."""
    n = len(fills)
    period = dominant_period(fills)
    if period <= 10.0 or period > n // 2:
        period = FALLBACK_PERIOD
    hi = min(n - int(math.floor(period)) - 10, max(260, n // 2))
    lo = min(160, max(0, hi - 120))
    if hi <= lo:
        hi = lo + 1
    hi = min(hi, n)
    peak = lo + int(np.argmax(np.asarray(fills[lo:hi])))
    offset = int(round(k * period / RESERVOIRS + shift * period))  # halves to even, as the core rounds
    return max(min(peak + offset, n - 1), 0)


def prepare(burnin_steps: int = 3200, shift: float = 0.0) -> list[dict]:
    """Run each reservoir alone onto its cycle, then start the six spread across it; `shift`
    (research only) starts all six that many cycles later."""
    if burnin_steps < 1200:
        raise ValueError("burn-in must be at least 1200 steps")
    n = NODES
    tail_len = min(900, burnin_steps // 2)
    starts = []
    for k in range(RESERVOIRS):
        tf = TEMPO[k]
        w = weights_for(k)
        rng = SplitMix64(SEEDS[k] + 5_000)
        x = rng.normals(n, 0.10)
        u1, u2, theta, v = np.full(n, 0.125), np.full(n, 0.125), np.full(n, 0.125), np.full(n, 0.50)
        cov = np.eye(n)
        fill = 0.68
        snaps, fills = [], []
        for step in range(burnin_steps):
            eff = GAIN_LOW + (GAIN_HIGH - GAIN_LOW) * (1.0 - v)
            drive = w @ (eff * x)
            noise = rng.normals(n, BASE_NOISE)
            x = np.clip((1.0 - LEAK) * x + LEAK * np.tanh(drive) + noise, -1.0, 1.0)
            la = np.abs(x)
            ai = 0.20 * la + 0.80 * float(np.mean(la))
            u1 = u1 + (tf * DT / 14.0) * (ai - u1)
            u2 = u2 + (tf * DT / 14.0) * (u1 - u2)
            theta = theta + (DT / 180.0) * (ai - theta)
            v = v + (tf * DT / 16.0) * (1.0 / (1.0 + np.exp(-90.0 * (u2 - theta))) - v)
            cov, fill = observe_fill(cov, x, fill)
            if step >= burnin_steps - tail_len:
                fills.append(100.0 * fill)
                snaps.append({"x": x.copy(), "u1": u1.copy(), "u2": u2.copy(), "theta": theta.copy(),
                              "v": v.copy(), "cov": cov.copy(), "fill": fill})
        starts.append(snaps[spread_index(fills, k, shift)])
    return starts


def set_starts(seed: int) -> list[dict]:
    """Starting states drawn from SplitMix64, without the burn-in: for parity tests and quick
    demonstrations only (sessions start from `prepare`)."""
    starts = []
    for k in range(RESERVOIRS):
        rng = SplitMix64(seed + k)
        starts.append({"x": rng.normals(NODES, 0.3), "u1": np.full(NODES, 0.125), "u2": np.full(NODES, 0.125),
                       "theta": np.full(NODES, 0.125), "v": np.full(NODES, 0.50), "cov": np.eye(NODES),
                       "fill": 0.68})
    return starts


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    norm = math.sqrt(float(np.sum(arr * arr)))
    return arr / norm if norm > 1e-12 else np.zeros_like(arr)


def vector(composed: dict, nu: float) -> np.ndarray | None:
    """The push to add at the layer: direction * strength * nu; None when there is none."""
    if not len(composed["direction"]) or composed["strength"] <= 0.0:
        return None
    return np.asarray(composed["direction"]) * (composed["strength"] * nu)


@dataclass
class Bridge:
    config: Config
    width: int
    starts: list[dict]
    x: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        cfg = self.config
        cfg.validate()
        self.weights = np.stack([weights_for(k) for k in range(RESERVOIRS)])
        self.fast, self.axon = beam(700_000 + 100 * cfg.replicate)
        self.w_sensory = sensory_projection()
        self.x = np.vstack([s["x"] for s in self.starts])
        self.u1 = np.vstack([s["u1"] for s in self.starts])
        self.u2 = np.vstack([s["u2"] for s in self.starts])
        self.theta = np.vstack([s["theta"] for s in self.starts])
        self.v = np.vstack([s["v"] for s in self.starts])
        self.cov = np.stack([s["cov"] for s in self.starts])
        self.fill = np.array([s["fill"] for s in self.starts], dtype=np.float64)
        self.axon_base = np.einsum("kjrc,jc->kr", self.axon, np.maximum(self.x, 0.0))
        if cfg.coupling == COUPLED:
            self.theta = self.theta + cfg.beam_strength * self.axon_base
        self.rngs = [SplitMix64(SEEDS[k] + 50_000 * cfg.replicate) for k in range(RESERVOIRS)]
        self.vessels = np.zeros((RESERVOIRS, self.width), dtype=np.float64)
        self.active = [False] * RESERVOIRS
        self.provenance: list[dict[int, float]] = [{} for _ in range(RESERVOIRS)]
        self.prev_chord: np.ndarray | None = None
        self.total_steps = 0

    def fills_pct(self) -> np.ndarray:
        return 100.0 * self.fill

    def apertures(self) -> np.ndarray:
        span = max(self.config.fill_ceil_pct - self.config.fill_floor_pct, 1e-6)
        return np.clip((self.fills_pct() - self.config.fill_floor_pct) / span, 0.0, 1.0)

    def weights_now(self) -> np.ndarray:
        return np.power(self.apertures(), self.config.aperture_exponent)

    def absorb(self, entry_turn: int, direction: np.ndarray) -> list[float]:
        d = unit(direction)
        if not np.any(d):
            return [0.0] * RESERVOIRS
        openings = self.apertures()
        rates = []
        for k in range(RESERVOIRS):
            floor = 0.0 if self.active[k] else 0.04
            alpha = min(self.config.horizons[k] * max(float(openings[k]), floor), 1.0)
            rates.append(alpha)
            if alpha <= 0.0:
                continue
            if not self.active[k]:
                self.vessels[k] = d.copy()
                self.active[k] = True
                self.provenance[k] = {int(entry_turn): 1.0}
            else:
                self.vessels[k] = (1.0 - alpha) * self.vessels[k] + alpha * d
                held = {t: (1.0 - alpha) * s for t, s in self.provenance[k].items() if (1.0 - alpha) * s > 1e-3}
                held[int(entry_turn)] = held.get(int(entry_turn), 0.0) + alpha
                self.provenance[k] = dict(sorted(held.items()))
        return rates

    def compose(self) -> dict:
        active = [k for k in range(RESERVOIRS) if self.active[k]]
        w = self.weights_now()
        out = {"activeVessels": len(active), "fillsPct": self.fills_pct().tolist(),
               "weights": w.tolist(), "amplitude": 0.0, "strength": 0.0, "direction": [], "sources": {}}
        if not active:
            return out
        raw = np.zeros(self.width, dtype=np.float64)
        for k in active:
            raw = raw + w[k] * unit(self.vessels[k])
        raw = raw / float(RESERVOIRS)
        amp = min(1.0, math.sqrt(float(np.sum(raw * raw))))
        if amp <= 1e-8:
            return out
        direction = raw / amp
        if self.prev_chord is not None and self.config.tail > 0.0:
            direction = unit(direction + self.config.tail * self.prev_chord)
        self.prev_chord = direction.copy()
        sources: dict[int, float] = {}
        for k in active:
            for t, share in self.provenance[k].items():
                sources[t] = sources.get(t, 0.0) + float(w[k]) * share / float(RESERVOIRS)
        total = sum(sources[t] for t in sorted(sources)) or 1.0
        out.update({"amplitude": amp, "strength": self.config.max_strength * amp,
                    "direction": direction.tolist(),
                    "sources": {t: sources[t] / total for t in sorted(sources)}})
        return out

    def ripple(self, trace: np.ndarray | None, n_steps: int) -> np.ndarray:
        """The writer's token trace, centred, stretched over the steps and projected for
        reservoir 0; n_steps rows of NODES (zeros without a trace)."""
        out = np.zeros((n_steps, NODES), dtype=np.float64)
        if trace is None or self.config.ripple_scale <= 0.0:
            return out
        arr = np.asarray(trace, dtype=np.float64).reshape(-1, SENSORY_DIM)
        if len(arr) == 0:
            return out
        centred = arr - arr.mean(axis=0, keepdims=True)
        idx = np.linspace(0, len(centred) - 1, n_steps)
        lo = np.floor(idx).astype(int)
        hi = np.minimum(lo + 1, len(centred) - 1)
        frac = (idx - lo)[:, None]
        interp = (1.0 - frac) * centred[lo] + frac * centred[hi]
        return self.config.ripple_scale * np.tanh(interp @ self.w_sensory.T)

    def advance(self, trace: np.ndarray | None = None) -> np.ndarray:
        """Run the six reservoirs between entries; returns their fills (percent), six by steps."""
        cfg = self.config
        n_steps = int(cfg.steps_per_turn)
        n = NODES
        tf = (np.asarray(TEMPO, dtype=np.float64) * cfg.tempo_scale)[:, None]
        ripple = self.ripple(trace, n_steps)
        fills = np.zeros((RESERVOIRS, n_steps), dtype=np.float64)
        coupled = cfg.coupling == COUPLED
        for step in range(n_steps):
            ext = np.zeros((RESERVOIRS, n), dtype=np.float64)
            axonal = np.zeros((RESERVOIRS, n), dtype=np.float64)
            if coupled:
                ext = (0.35 * cfg.beam_strength) * np.einsum("kjrc,jc->kr", self.fast, self.x)
                axonal = np.einsum("kjrc,jc->kr", self.axon, np.maximum(self.x, 0.0))
                self.axon_base = self.axon_base + (DT / 180.0) * (axonal - self.axon_base)
            ext[0] = ext[0] + ripple[step]
            eff = GAIN_LOW + (GAIN_HIGH - GAIN_LOW) * (1.0 - self.v)
            drive = np.einsum("kij,kj->ki", self.weights, eff * self.x)
            noise = np.vstack([self.rngs[k].normals(n, BASE_NOISE) for k in range(RESERVOIRS)])
            self.x = np.clip((1.0 - LEAK) * self.x + LEAK * np.tanh(drive + ext) + noise, -1.0, 1.0)
            la = np.abs(self.x)
            beam_in = cfg.beam_strength * axonal if coupled else 0.0
            ai = 0.20 * la + 0.80 * np.mean(la, axis=1, keepdims=True) + beam_in
            self.u1 = self.u1 + (tf * DT / 14.0) * (ai - self.u1)
            self.u2 = self.u2 + (tf * DT / 14.0) * (self.u1 - self.u2)
            self.theta = self.theta + (DT / 180.0) * (ai - self.theta)
            self.v = self.v + (tf * DT / 16.0) * (1.0 / (1.0 + np.exp(-90.0 * (self.u2 - self.theta))) - self.v)
            for k in range(RESERVOIRS):
                self.cov[k], self.fill[k] = observe_fill(self.cov[k], self.x[k], float(self.fill[k]))
            fills[:, step] = 100.0 * self.fill
        self.total_steps += n_steps
        return fills


def phase_order(fills: np.ndarray, trim: int = 0) -> float:
    """Mean Kuramoto order of the six fill series, phases from the analytic signal."""
    phases = []
    for series in np.asarray(fills, dtype=np.float64):
        c = series - series.mean()
        n = len(c)
        h = np.zeros(n)
        if n % 2 == 0:
            h[0] = h[n // 2] = 1.0
            h[1:n // 2] = 2.0
        else:
            h[0] = 1.0
            h[1:(n + 1) // 2] = 2.0
        phases.append(np.angle(np.fft.ifft(np.fft.fft(c) * h)))
    ph = np.asarray(phases)
    if trim:
        ph = ph[:, trim:ph.shape[1] - trim]
    return float(np.mean(np.abs(np.mean(np.exp(1j * ph), axis=0))))
