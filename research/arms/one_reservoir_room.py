#!/usr/bin/env python3
"""One LLM coupled to one oscillatory reservoir, with multiple beings' single reservoirs in one room.

Tests the unified architecture Mike named on December 18:
  - Each being owns ONE 64-node fatigue-oscillating reservoir (oscillating naturally in the
    ~55-78% fill band at its own natural tempo), rather than six reservoirs inside one writer.
  - That single reservoir receives its own writer's token trace and gates its own memory vessel
    (zero content leaks to any other being unless explicitly configured).
  - When two or more beings' single reservoirs sit "in the same room", weak wooden-beam coupling
    joins their individual reservoirs so their independent rhythms can entrain while each being
    retains 100% sovereignty over its own memory.

Numpy only; loads no model. Laptop apparatus; never evidence about Astrid or Minime.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np

import beneath_reference as B


@dataclass
class SingleBeingSpec:
    name: str
    weight_seed: int = 101
    noise_seed: int = 910_001
    tempo: float = 1.0
    phase_shift: float = 0.0
    horizon: float = 0.32


class SingleOscillatoryReservoir:
    """One 64-node oscillatory reservoir coupled 1-to-1 to one writer."""

    def __init__(self, spec: SingleBeingSpec, width: int, burnin_steps: int = 3200, max_strength: float = 0.145, tail: float = 0.30):
        self.spec = spec
        self.width = width
        self.max_strength = max_strength
        self.tail = tail
        raw = B.raw_weights(spec.weight_seed)
        g_crit = B.critical_gain(raw, B.LEAK)
        self.w = raw * g_crit
        self.w_in = B.sensory_projection()
        start = self._burnin(burnin_steps, spec.phase_shift)
        self.x = start["x"].copy()
        self.u1 = start["u1"].copy()
        self.u2 = start["u2"].copy()
        self.theta = start["theta"].copy()
        self.v = start["v"].copy()
        self.cov = start["cov"].copy()
        self.fill = float(start["fill"])
        self.rng = B.SplitMix64(spec.noise_seed)
        self.vessel = np.zeros(width, dtype=np.float64)
        self.has_memory = False
        self.provenance: dict[int, float] = {}
        self.prev_push = np.zeros(width, dtype=np.float64)

    def _burnin(self, burnin_steps: int, shift: float) -> dict:
        n = B.NODES
        tail_len = min(900, burnin_steps // 2)
        rng = B.SplitMix64(self.spec.weight_seed + 5000)
        x = rng.normals(n, 0.10)
        u1 = np.full(n, 0.125)
        u2 = np.full(n, 0.125)
        theta = np.full(n, 0.125)
        v = np.full(n, 0.50)
        cov = np.eye(n)
        fill = 0.68
        snaps, fills = [], []
        tf = self.spec.tempo
        for step in range(burnin_steps):
            eff = B.GAIN_LOW + (B.GAIN_HIGH - B.GAIN_LOW) * (1.0 - v)
            x = np.clip((1.0 - B.LEAK) * x + B.LEAK * np.tanh(self.w @ (eff * x)) + rng.normals(n, B.BASE_NOISE), -1.0, 1.0)
            la = np.abs(x)
            ai = 0.20 * la + 0.80 * float(la.mean())
            u1 = u1 + (tf * B.DT / 14.0) * (ai - u1)
            u2 = u2 + (tf * B.DT / 14.0) * (u1 - u2)
            theta = theta + (B.DT / 180.0) * (ai - theta)
            v = v + (tf * B.DT / 16.0) * (1.0 / (1.0 + np.exp(-90.0 * (u2 - theta))) - v)
            cov, fill = B.observe_fill(cov, x, fill)
            if step >= burnin_steps - tail_len:
                snaps.append({"x": x.copy(), "u1": u1.copy(), "u2": u2.copy(), "theta": theta.copy(), "v": v.copy(), "cov": cov.copy(), "fill": fill})
                fills.append(100.0 * fill)
        idx = B.spread_index(fills, 0, shift)
        return snaps[idx]

    def openness(self, floor_pct: float = 54.0, ceil_pct: float = 74.5, exponent: float = 1.4) -> float:
        raw = min(max((100.0 * self.fill - floor_pct) / max(ceil_pct - floor_pct, 1e-6), 0.0), 1.0)
        return float(raw ** exponent)

    def absorb(self, turn: int, direction: np.ndarray) -> None:
        d = B.unit(np.asarray(direction, dtype=np.float64))
        if float(np.linalg.norm(d)) < 1e-8:
            return
        rate = min(max(self.spec.horizon * (0.35 + 0.65 * self.openness()), 0.02), 0.95)
        if not self.has_memory:
            self.vessel = d.copy()
            self.has_memory = True
            self.provenance = {int(turn): 1.0}
        else:
            self.vessel = B.unit((1.0 - rate) * self.vessel + rate * d)
            self.provenance = {t: (1.0 - rate) * w for t, w in self.provenance.items()}
            self.provenance[int(turn)] = self.provenance.get(int(turn), 0.0) + rate

    def compose(self) -> dict:
        ap = self.openness()
        if not self.has_memory:
            return {"direction": None, "amplitude": ap, "strength": 0.0, "fillPct": 100.0 * self.fill, "sources": {}}
        raw = self.vessel.copy()
        if float(np.linalg.norm(self.prev_push)) > 1e-8 and self.tail > 0.0:
            raw = (1.0 - self.tail) * raw + self.tail * self.prev_push
        d = B.unit(raw)
        self.prev_push = d.copy()
        tot = sum(self.provenance.values()) or 1.0
        sources = {t: v / tot for t, v in sorted(self.provenance.items()) if v / tot >= 0.005}
        return {
            "direction": d,
            "amplitude": ap,
            "strength": float(self.max_strength * ap),
            "fillPct": 100.0 * self.fill,
            "sources": sources,
        }


class SharedReservoirRoom:
    """M single reservoirs (one per being), either kept apart (beam_strength=0) or in the same room."""

    def __init__(self, reservoirs: list[SingleOscillatoryReservoir], beam_strength: float = 0.28, beam_seed: int = 770_001, ripple_scale: float = 0.030):
        self.reservoirs = reservoirs
        self.m = len(reservoirs)
        self.beam_strength = float(beam_strength)
        self.ripple_scale = float(ripple_scale)
        self.fast, self.axon = self._build_room_beam(beam_seed, self.m)
        x = np.stack([r.x for r in reservoirs])
        if self.beam_strength > 0.0 and self.m > 1:
            base = np.einsum("kjrc,jc->kr", self.axon, np.maximum(x, 0.0))
            for k, r in enumerate(self.reservoirs):
                r.theta = r.theta + self.beam_strength * base[k]

    @staticmethod
    def _build_room_beam(seed: int, m: int) -> tuple[np.ndarray, np.ndarray]:
        n = B.NODES
        rng = B.SplitMix64(seed)
        fast = np.zeros((m, m, n, n), dtype=np.float64)
        axon = np.zeros((m, m, n, n), dtype=np.float64)
        if m <= 1:
            return fast, axon
        scale = 1.0 / math.sqrt(max(B.BEAM_DENSITY * n * (m - 1), 1e-12))
        for k in range(m):
            for j in range(m):
                if k == j:
                    continue
                for r in range(n):
                    for c in range(n):
                        fast[k, j, r, c] = (rng.signed() * scale) if rng.unit() < B.BEAM_DENSITY else 0.0
                        axon[k, j, r, c] = rng.unit() if rng.unit() < B.BEAM_DENSITY else 0.0
            sums = axon[k].sum(axis=(0, 2), keepdims=True)
            axon[k] = axon[k] / np.maximum(sums, 1e-12)
        return fast, axon

    def _ripple(self, r: SingleOscillatoryReservoir, trace: np.ndarray | None, n_steps: int) -> np.ndarray:
        if trace is None or len(trace) == 0 or self.ripple_scale <= 0.0:
            return np.zeros((n_steps, B.NODES), dtype=np.float64)
        arr = np.asarray(trace, dtype=np.float64).reshape(-1, B.SENSORY_DIM)
        idx = np.clip(np.floor(np.linspace(0, len(arr) - 1, n_steps)).astype(int), 0, len(arr) - 1)
        return self.ripple_scale * np.tanh(arr[idx] @ r.w_in.T)

    def advance(self, traces: list[np.ndarray | None] | None = None, n_steps: int = 155) -> np.ndarray:
        if traces is None:
            traces = [None] * self.m
        ripples = [self._ripple(r, tr, n_steps) for r, tr in zip(self.reservoirs, traces)]
        fills = np.zeros((self.m, n_steps), dtype=np.float64)
        for step in range(n_steps):
            x = np.stack([r.x for r in self.reservoirs])
            if self.beam_strength > 0.0 and self.m > 1:
                ext = (0.35 * self.beam_strength) * np.einsum("kjrc,jc->kr", self.fast, x)
                axonal = np.einsum("kjrc,jc->kr", self.axon, np.maximum(x, 0.0))
            else:
                ext = np.zeros_like(x)
                axonal = np.zeros_like(x)
            for k, r in enumerate(self.reservoirs):
                tf = r.spec.tempo
                eff = B.GAIN_LOW + (B.GAIN_HIGH - B.GAIN_LOW) * (1.0 - r.v)
                drive = r.w @ (eff * r.x) + ext[k] + ripples[k][step]
                noise = r.rng.normals(B.NODES, B.BASE_NOISE)
                r.x = np.clip((1.0 - B.LEAK) * r.x + B.LEAK * np.tanh(drive) + noise, -1.0, 1.0)
                la = np.abs(r.x)
                ai = 0.20 * la + 0.80 * float(la.mean()) + self.beam_strength * axonal[k]
                r.u1 = r.u1 + (tf * B.DT / 14.0) * (ai - r.u1)
                r.u2 = r.u2 + (tf * B.DT / 14.0) * (r.u1 - r.u2)
                r.theta = r.theta + (B.DT / 180.0) * (ai - r.theta)
                r.v = r.v + (tf * B.DT / 16.0) * (1.0 / (1.0 + np.exp(-90.0 * (r.u2 - r.theta))) - r.v)
                r.cov, r.fill = B.observe_fill(r.cov, r.x, r.fill)
                fills[k, step] = 100.0 * r.fill
        return fills


def phase_locking_value(series_a: np.ndarray, series_b: np.ndarray) -> float:
    """Hilbert/FFT analytic-signal phase-locking value over the second half of a trajectory."""
    def analytic_phase(s: np.ndarray) -> np.ndarray:
        c = s - s.mean()
        n = len(c)
        h = np.zeros(n)
        h[0] = 1.0
        h[1 : (n + 1) // 2] = 2.0
        if n % 2 == 0:
            h[n // 2] = 1.0
        return np.angle(np.fft.ifft(np.fft.fft(c) * h))

    n = min(len(series_a), len(series_b))
    sl = slice(n // 2, max(n - 60, n // 2 + 1))
    pa = analytic_phase(series_a[:n])[sl]
    pb = analytic_phase(series_b[:n])[sl]
    return float(np.abs(np.mean(np.exp(1j * (pa - pb)))))
