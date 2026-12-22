#!/usr/bin/env python3
"""A room of tiny coupled reservoirs on a designed graph, and readers of their locked phases.

The reservoirs are the fatigue reservoirs of the six-reservoir bridge that another agent working
in this repository built on December 17 (branch `oscillatory-reservoirs`, mechanism A): leaky tanh
units, sparse random weights at the leaky-Jacobian critical gain, and slow fatigue variables (u1,
u2, theta, v) that make each reservoir breathe on its own. Here they have no fill observer, they
all share one weight matrix (so their natural rhythms match), and they are linked only as a wiring
matrix says: `a[i, j]` is how strongly reservoir i hears reservoir j (0 for not at all; it need not
equal `a[j, i]`). The links are the bridge's two kinds: fast signed synapses between units, and
excitatory axons that feed the fatigue input. Both are shared out per receiving reservoir, so a
reservoir with five equal peers hears each at a fifth of the weight a one-peer reservoir gives its
peer.

Each reservoir's tempo (the rate of its fatigue) can be changed while the room runs; that is the
input. The phase of each reservoir is read from the band-passed analytic signal of its mean
fatigue variable.

Used by solve.py, time_bounds.py, flex.py and fast.py in this directory (README.md; the dated
account is ACCOUNT-2026-12-18.md). Self-contained: numpy only, no language model, no file output.
Laptop apparatus; never evidence about Astrid or Minime.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np

DT, LEAK, G_LOW, G_HIGH = 1.0 / 3.0, 0.65, 0.64, 1.60
MASK64 = (1 << 64) - 1
GRAPHS = ("path", "ring", "star", "all")
BLOCK = 100  # steps per block of the block-wise places (about half a cycle)


def graph(name: str, k: int = 6) -> np.ndarray:
    a = np.zeros((k, k))
    if name == "path":
        for i in range(k - 1):
            a[i, i + 1] = a[i + 1, i] = 1.0
    elif name == "ring":
        for i in range(k):
            a[i, (i + 1) % k] = a[(i + 1) % k, i] = 1.0
    elif name == "star":
        a[0, 1:] = a[1:, 0] = 1.0
    elif name == "all":
        a[:] = 1.0
        np.fill_diagonal(a, 0.0)
    else:
        raise ValueError(name)
    return a


class SplitMix64:
    """The generator the app's reservoir core uses, so the weight matrix is the bridge's own."""

    def __init__(self, seed: int):
        self.state = int(seed) & MASK64

    def unit(self) -> float:
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return ((z ^ (z >> 31)) >> 11) * (1.0 / 9007199254740992.0)

    def signed(self) -> float:
        return 2.0 * self.unit() - 1.0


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
        g = (-qb + math.sqrt(max(qb * qb - 4.0 * qa * c_term, 0.0))) / (2.0 * qa)
        if g > 0.0:
            gains.append(g)
    if not gains:
        raise ValueError("no critical gain")
    return min(gains)


def model(a: np.ndarray) -> dict:
    """The ideal phase model for any wiring, weighted or one-way: `a[i, j]` is how strongly i hears j.

    Each reservoir's incoming links share one unit of strength, so its pull is toward the weighted
    mean phase of those it hears: `J = I - P`, with `P` the rows of `a` scaled to sum to one (a
    reservoir that hears no one has a zero row and leads). A locked room then sits where
    `J theta = b - (vote . b) 1`. Returns `vote`, each reservoir's share of the common tempo (the
    stationary weights of `P`), `solve`, the matrix taking pushes to centred gaps (up to one
    scale), and `J`.
    """
    k = len(a)
    heard = a.sum(axis=1)
    p = a / np.where(heard > 0, heard, 1.0)[:, None]
    j = np.diag((heard > 0).astype(float)) - p
    values, vectors = np.linalg.eig(j.T)
    order = np.argsort(np.abs(values))
    if abs(values[order[1]]) < 1e-9:
        raise ValueError("this wiring does not make one room: more than one group or leader")
    vote = np.real(vectors[:, order[0]])
    vote = vote / vote.sum()
    rhs = np.vstack([np.eye(k) - np.outer(np.ones(k), vote), np.zeros((1, k))])
    solve = np.linalg.lstsq(np.vstack([j, np.ones((1, k))]), rhs, rcond=None)[0]
    return {"vote": vote, "solve": solve, "J": j}


def theory(a: np.ndarray) -> dict:
    """What an ideal phase model says a room on this graph computes.

    `even`: every link equally strong (the Laplacian's pseudoinverse). `shared`: each reservoir's
    incoming links share one unit of strength, as this room's links do. `vote`: each reservoir's
    share of the room's common tempo under `shared` (its share of the links; `even` gives 1/k).
    `resistance`: the graph's resistance distance.
    """
    k = len(a)
    d = a.sum(axis=1)
    lp = np.linalg.pinv(np.diag(d) - a)
    vote = d / d.sum()
    shared = lp @ np.diag(d) @ (np.eye(k) - np.outer(np.ones(k), vote))
    diag = np.diag(lp)
    return {"even": lp, "shared": shared, "vote": vote,
            "resistance": diag[:, None] + diag[None, :] - 2.0 * lp}


def weights(seed: int, n: int, density: float = 0.18) -> np.ndarray:
    rng = SplitMix64(seed)
    raw = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            if rng.unit() < density:
                raw[i, j] = rng.signed()
    return raw * critical_gain(raw, LEAK)


def links(adj: np.ndarray, n: int, seed: int, density: float = 0.15) -> tuple[np.ndarray, np.ndarray]:
    k = len(adj)
    rng = np.random.default_rng(seed)
    fast = np.zeros((k, k, n, n))
    axon = np.zeros((k, k, n, n))
    for i in range(k):
        peers = [j for j in range(k) if adj[i, j] > 0]
        if not peers:
            continue
        scale = 1.0 / math.sqrt(density * n * len(peers))
        mean_weight = float(sum(adj[i, j] for j in peers)) / len(peers)
        for j in peers:
            share = float(adj[i, j]) / mean_weight    # exactly 1 when a reservoir's links are equal
            fast[i, j] = (rng.random((n, n)) < density) * rng.uniform(-1.0, 1.0, (n, n)) * (scale * math.sqrt(share))
            axon[i, j] = (rng.random((n, n)) < density) * rng.random((n, n)) * share
        axon[i] /= np.maximum(axon[i].sum(axis=(0, 2), keepdims=True), 1e-12)
    return fast, axon


@dataclass(frozen=True)
class Spec:
    graph: str = "all"
    n: int = 64
    strength: float = 0.4
    noise: float = 0.091
    weight_seed: int = 101
    link_seed: int = 7
    k: int = 6


def wiring(spec: Spec, adj=None) -> np.ndarray:
    """The wiring matrix of a room: one you give, or the named graph of its spec."""
    return graph(spec.graph, spec.k) if adj is None else np.asarray(adj, dtype=np.float64)


class Room:
    def __init__(self, spec: Spec, seed: int, adj=None):
        adj = wiring(spec, adj)
        k, n = len(adj), spec.n
        self.spec, self.k, self.n = spec, k, n
        self.Wb = np.kron(np.eye(k), weights(spec.weight_seed, n))
        fast, axon = links(adj, n, spec.link_seed)
        self.F = np.ascontiguousarray(fast.transpose(0, 2, 1, 3).reshape(k * n, k * n)) * (0.35 * spec.strength)
        self.A = np.ascontiguousarray(axon.transpose(0, 2, 1, 3).reshape(k * n, k * n))
        self.rng = np.random.default_rng(seed)
        self.x = self.rng.normal(0.0, 0.3, (k, n))
        self.u1, self.u2 = np.full((k, n), 0.125), np.full((k, n), 0.125)
        self.theta, self.v = np.full((k, n), 0.125), np.full((k, n), 0.50)
        self.coupled = False
        self.set_tempo(np.zeros(k))

    def set_tempo(self, b) -> None:
        """The input: reservoir i's fatigue runs at 1 + b[i] times the usual rate."""
        tf = (1.0 + np.asarray(b, dtype=np.float64))[:, None]
        self.r14, self.r16 = tf * (DT / 14.0), tf * (DT / 16.0)

    def step(self) -> None:
        k, n, x = self.k, self.n, self.x
        eff = G_LOW + (G_HIGH - G_LOW) * (1.0 - self.v)
        drive = self.Wb @ (eff * x).reshape(-1)
        s = self.spec.strength if self.coupled else 0.0
        if s > 0.0:
            xr = x.reshape(-1)
            drive += self.F @ xr
            axonal = (self.A @ np.maximum(xr, 0.0)).reshape(k, n)
        x = (1.0 - LEAK) * x + LEAK * np.tanh(drive).reshape(k, n) + self.rng.normal(0.0, self.spec.noise, (k, n))
        np.clip(x, -1.0, 1.0, out=x)
        la = np.abs(x)
        ai = 0.20 * la + 0.80 * la.mean(axis=1, keepdims=True)
        if s > 0.0:
            ai += s * axonal
        self.u1 += self.r14 * (ai - self.u1)
        self.u2 += self.r14 * (self.u1 - self.u2)
        self.theta += (DT / 180.0) * (ai - self.theta)
        self.v += self.r16 * (1.0 / (1.0 + np.exp(-90.0 * (self.u2 - self.theta))) - self.v)
        self.x = x

    def solo(self, steps: int, stagger=None) -> None:
        """Each reservoir alone; reservoir i runs `steps + stagger[i]` steps, so it ends that far ahead."""
        ends = steps + (np.zeros(self.k, dtype=int) if stagger is None else np.asarray(stagger, dtype=int))
        state = (self.x, self.u1, self.u2, self.theta, self.v)
        kept = {}
        for t in range(int(ends.max())):
            self.step()
            state = (self.x, self.u1, self.u2, self.theta, self.v)
            for i in np.nonzero(ends == t + 1)[0]:
                kept[int(i)] = [a[i].copy() for a in state]
        for i, rows in kept.items():
            for a, row in zip(state, rows):
                a[i] = row

    def lay_out(self, steps: int, ahead=None) -> None:
        """Start every reservoir from one reservoir's own cycle: reservoir 0 runs alone, and reservoir
        i takes the state it had `ahead[i]` steps after `steps`. With no `ahead` all start in step.
        (Run alone from equal starts with `solo`, they scatter round the cycle within a few cycles.)"""
        ahead = np.zeros(self.k, dtype=int) if ahead is None else np.asarray(ahead, dtype=int)
        kept = {}
        for t in range(steps + int(ahead.max())):
            self.step()
            for i in np.nonzero(steps + ahead == t + 1)[0]:
                kept[int(i)] = [a[0].copy() for a in (self.x, self.u1, self.u2, self.theta, self.v)]
        for i, rows in kept.items():
            for a, row in zip((self.x, self.u1, self.u2, self.theta, self.v), rows):
                a[i] = row

    def couple(self) -> None:
        self.coupled = True
        s = self.spec.strength
        if s > 0.0:
            self.theta += s * (self.A @ np.maximum(self.x.reshape(-1), 0.0)).reshape(self.k, self.n)

    def run(self, steps: int) -> np.ndarray:
        out = np.empty((steps, self.k))
        for t in range(steps):
            self.step()
            out[t] = self.v.mean(axis=1)
        return out


def analytic(sig: np.ndarray, shortest: int = 60, longest: int = 600) -> tuple[np.ndarray, float]:
    """The band around the shared rhythm as a complex signal (T x K), and that rhythm (cycles a step)."""
    t = len(sig)
    f = np.fft.fft(sig - sig.mean(axis=0), axis=0)
    freqs = np.fft.fftfreq(t)
    power = (np.abs(f) ** 2).mean(axis=1)
    ok = (freqs >= 1.0 / longest) & (freqs <= 1.0 / shortest)
    f0 = float(freqs[ok][np.argmax(power[ok])])
    h = np.zeros(t, dtype=np.float32 if f.dtype == np.complex64 else np.float64)
    h[(freqs > 0.5 * f0) & (freqs < 1.5 * f0)] = 2.0
    return np.fft.ifft(f * h[:, None], axis=0), f0


def window(z: np.ndarray, a: int, b: int) -> dict:
    """What a locked room shows over samples a..b: each reservoir's place against reservoir 0 (a
    complex mean, whose angle is the offset), the pairwise locking, each one's frequency and swing."""
    seg = z[a:b]
    u = seg / np.maximum(np.abs(seg), 1e-12)
    place = (u * np.conj(u[:, :1])).mean(axis=0)
    plv = np.abs(np.einsum("ta,tb->ab", u, np.conj(u)) / len(u))
    ph = np.unwrap(np.angle(seg), axis=0)
    return {"place": place, "plv": plv, "freq": (ph[-1] - ph[0]) / (2.0 * np.pi * (len(seg) - 1)),
            "swing": np.abs(seg).mean(axis=0)}


def blocks(z: np.ndarray, a: int, b: int) -> np.ndarray:
    """The same places, block by block (BLOCK steps each), to see the room settle."""
    count = (b - a) // BLOCK
    seg = z[a:a + count * BLOCK]
    u = seg / np.maximum(np.abs(seg), 1e-12)
    return (u * np.conj(u[:, :1])).reshape(count, BLOCK, -1).mean(axis=1)


def mean_locking(plv: np.ndarray) -> float:
    k = len(plv)
    return float(plv[np.triu_indices(k, 1)].mean())


def centred(angles: np.ndarray) -> np.ndarray:
    return angles - angles.mean(axis=-1, keepdims=True)


def shift(place: np.ndarray, base: np.ndarray) -> np.ndarray:
    """How far each reservoir moved against `base`, in radians, centred over the room."""
    return centred(np.angle(place * np.conj(base)))


def winding(place: np.ndarray) -> int:
    """How many times the phase wraps going once round the reservoirs in order."""
    th = np.angle(place)
    return int(round(float(np.angle(np.exp(1j * (np.roll(th, -1) - th))).sum()) / (2.0 * np.pi)))
