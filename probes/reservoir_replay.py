#!/usr/bin/env python3
"""Play other reservoirs the streams one reservoir heard, and ask what each of them keeps.

Questions (Mike, December 16, 2026): "does some kind of dynamic leak rate make sense? does
leak rate even matter?" and, of a paper on reservoirs whose units adapt to their input
(Wardermann and Steil, ESANN 2007): "does this conjure ideas of more we can try?"

research/arms/native_memory.py `chains` keeps, for every arm, each token's 18 inputs as its
reservoir heard them (heard.npy: 16 coordinates of the model's state, its hesitation, its
surprise, in standard units) and where each entry ends (heard_ends.npy). Nothing here needs
the model: other reservoirs are played those same streams, never reset within an arm, and
each is scored by what a linear readout can give back from its state.

    reservoir_replay.py narma                      the paper's tenth-order benchmark, with and without adaptation
    reservoir_replay.py check  <chains folder>     the night's own reservoir, replayed, against its saved states
    reservoir_replay.py replay <chains folder>     hold, span and telling entries apart, for every candidate
    reservoir_replay.py ahead  <chains folder>     can a reservoir say how undecided the model will be k tokens on?
    reservoir_replay.py landscape <chains folder>  the slow band's path over the turns, arm by arm

Candidates
  ema        plain running averages of the 18 inputs, no network (the control for whether a
             reservoir adds anything to a leak)
  esn        leaky tanh units with random fixed weights, as in native_memory.py
  gated      the leak follows the model's hesitation token by token: leak x exp(beta x z),
             z the heard hesitation; beta above zero opens when the model is undecided
  ip         intrinsic plasticity: every unit adapts a gain and a bias so that its output
             is spread like a Gaussian of a set width (the rule for tanh units, derived in
             `Esn.adapt`), on the training arms only, then frozen

Scores (replay). The state at the end of entry t is given to a ridge readout fitted on the
other arms; both state and target are taken from their arm's own mean, so that knowing which
arm it is earns nothing.
  R2 lag k   share of the variance of entry t-k's mean coordinates that the readout returns
  first k    how often entry t-k is, of all that arm's entries, the one nearest the readout
             (chance is one in the number of entries of the arm)

NumPy is required: this is linear algebra over about two hundred thousand tokens. Read-only;
laptop apparatus; never evidence about Astrid or Minime.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "research", "arms"))
from native_memory import BANDS, PCS, SEED, Reservoir      # noqa: E402  one definition of the night's reservoir

HES = PCS            # column of the heard hesitation
SIX = ((16, 0.3), (16, 0.1), (16, 0.03), (16, 0.01), (16, 0.003), (16, 0.001))


# ---------------------------------------------------------------- candidates

class Ema:
    """Running averages of the inputs at one or more leaks; no network."""

    def __init__(self, leaks, n_in=PCS + 2, beta=0.0):
        self.leaks = np.repeat(np.asarray(leaks, dtype=float), n_in)
        self.n_in, self.copies, self.beta = n_in, len(leaks), beta
        self.size = len(self.leaks)

    def start(self):
        return np.zeros(self.size)

    def step(self, x, u):
        leak = self.leaks if not self.beta else np.clip(self.leaks * math.exp(self.beta * u[HES]), 1e-6, 1.0)
        return (1 - leak) * x + leak * np.tile(u, self.copies)


class Esn:
    """Leaky tanh units with fixed random weights: x <- (1 - leak) x + leak tanh(a (W x + W_in u + bias) + b)."""

    def __init__(self, bands=BANDS, n_in=PCS + 2, seed=SEED, radius=0.9, density=0.1, in_scale=0.6, beta=0.0, keep=None):
        rng = np.random.default_rng(seed)
        n = sum(k for k, _ in bands)
        w = rng.normal(size=(n, n)) * (rng.random((n, n)) < density)
        w *= radius / float(np.max(np.abs(np.linalg.eigvals(w))))
        self.w, self.w_in = w, rng.normal(size=(n, n_in)) * in_scale / math.sqrt(n_in)
        self.bias = rng.normal(size=n) * 0.1
        self.leak = np.concatenate([np.full(k, a) for k, a in bands])
        self.gain, self.shift = np.ones(n), np.zeros(n)      # a and b of intrinsic plasticity; 1 and 0 leave the unit as it was
        self.beta, self.size = beta, n
        self.keep = None if keep is None else np.asarray(keep, dtype=float)   # 1 for inputs it hears, 0 for those withheld

    def start(self):
        return np.zeros(self.size)

    def net(self, x, u):
        return self.w @ x + self.w_in @ (u if self.keep is None else u * self.keep) + self.bias

    def step(self, x, u):
        leak = self.leak if not self.beta else np.clip(self.leak * math.exp(self.beta * u[HES]), 1e-6, 1.0)
        return (1 - leak) * x + leak * np.tanh(self.gain * self.net(x, u) + self.shift)

    def adapt(self, streams, sigma=0.2, mu=0.0, eta=0.0005):
        """Intrinsic plasticity for tanh units. For y = tanh(a s + b) with s the unit's net
        input, the sample loss whose mean is the Kullback-Leibler distance from the output's
        distribution to a Gaussian N(mu, sigma^2) is, up to a constant,
            L = -log a - log(1 - y^2) + (y - mu)^2 / (2 sigma^2).
        With dy/db = 1 - y^2:  dL/db = 2 y + (y - mu)(1 - y^2) / sigma^2
                                     = -mu/sigma^2 + (y/sigma^2)(2 sigma^2 + 1 - y^2 + mu y),
        and dL/da = -1/a + s dL/db. One descent step per token: b -= eta dL/db and
        a += eta/a - eta s dL/db. The state is carried from one stream to the next."""
        x = self.start()
        for stream in streams:
            for u in stream:
                s = self.net(x, u)
                y = np.tanh(self.gain * s + self.shift)
                slope = -mu / sigma ** 2 + (y / sigma ** 2) * (2 * sigma ** 2 + 1 - y ** 2 + mu * y)
                self.shift -= eta * slope
                self.gain = np.clip(self.gain + eta / self.gain - eta * s * slope, 0.02, 50.0)
                leak = self.leak if not self.beta else np.clip(self.leak * math.exp(self.beta * u[HES]), 1e-6, 1.0)
                x = (1 - leak) * x + leak * y
        return self


def run(candidate, stream, ends, every=0):
    """The candidate's state at each entry's end, and (every > 0) at every `every`-th token."""
    x = candidate.start()
    at_ends, sampled, stops = [], [], set(int(e) - 1 for e in ends)
    for t, u in enumerate(stream):
        x = candidate.step(x, u)
        if t in stops:
            at_ends.append(x.copy())
        if every and t % every == 0:
            sampled.append(x.copy())
    return np.array(at_ends), np.array(sampled)


# ---------------------------------------------------------------- data

def load(directory, warm=2):
    """Per arm: the stream it heard, where its logged entries end, and each logged entry's
    mean coordinates. The first `warm` logged entries are heard and not scored."""
    arms = {}
    for name in sorted(os.listdir(directory)):
        heard, ends = os.path.join(directory, name, "heard.npy"), os.path.join(directory, name, "heard_ends.npy")
        if not (os.path.exists(heard) and os.path.exists(ends)):
            continue
        stream = np.load(heard).astype(float)
        marks = np.load(ends).astype(int)
        marks = marks[: np.searchsorted(marks, len(stream), side="right")]       # a row not yet matched by its array is left out
        starts = np.concatenate([[0], marks[:-1]])
        logged = [(int(a), int(b)) for a, b in zip(starts, marks) if b > a]
        if len(logged) <= warm + 3:
            continue
        first_turn = int(np.argmax(marks > 0)) + 1
        arms[name] = {"stream": stream[: logged[-1][1]], "ends": [b for _, b in logged], "first_turn": first_turn,
                      "targets": np.array([stream[a:b, :PCS].mean(axis=0) for a, b in logged]),
                      "hes": np.array([stream[a:b, HES].mean() for a, b in logged]), "warm": warm}
    return arms


# ---------------------------------------------------------------- scoring

def ridge(x, y, lam):
    return np.linalg.solve(x.T @ x + lam * np.eye(x.shape[1]), x.T @ y)


def centred(m):
    return m - m.mean(axis=0, keepdims=True)


def evaluate(folds, targets, lags=(0, 1, 2, 5), lams=(1.0, 10.0, 100.0, 1000.0), warm=2):
    """folds: [(arms held out, {arm: entries x D features})]; targets: {arm: entries x 16}.
    For each fold the readout is fitted on the arms not held out and tried on those that
    are, features and targets both taken from their arm's own mean. Returns
    {lag: (R2, first, n, chance)} at the ridge strength that does best for that lag (the
    same rule for every candidate)."""
    unit = lambda m: m / (np.linalg.norm(m, axis=1, keepdims=True) + 1e-12)
    out = {}
    for lag in lags:
        best = None
        for lam in lams:
            resid = total = 0.0
            firsts = n = 0
            chance = []
            for held, feats in folds:
                pairs = {}
                for a in feats:
                    f, y = feats[a][warm:], targets[a][warm:]
                    if len(f) - lag >= 4:
                        pairs[a] = (centred(f[lag:]), centred(y[: len(y) - lag] if lag else y))
                train = [a for a in pairs if a not in held]
                if len(train) < 2:
                    continue
                train_x = np.vstack([pairs[a][0] for a in train])
                train_y = np.vstack([pairs[a][1] for a in train])
                sd = train_x.std(axis=0) + 1e-9
                w = ridge(train_x / sd, train_y, lam * len(train_x) / 100.0)
                for a in held:
                    if a not in pairs:
                        continue
                    x, y = pairs[a]
                    p = (x / sd) @ w
                    resid += float(((y - p) ** 2).sum())
                    total += float((y ** 2).sum())
                    firsts += int((np.argmax(unit(p) @ unit(y).T, axis=1) == np.arange(len(y))).sum())
                    n += len(y)
                    chance.append(1.0 / len(y))
            if not n:
                continue
            found = (1 - resid / total, firsts / n, n, float(np.mean(chance)))
            if best is None or found[0] > best[0]:
                best = found
        out[lag] = best
    return out


def score(features, targets, lags=(0, 1, 2, 5), lams=(1.0, 10.0, 100.0, 1000.0), warm=2):
    """Leave one arm out, one set of features for every split."""
    return evaluate([([a], features) for a in sorted(features)], targets, lags, lams, warm)


def table(rows, lags):
    wide = max(28, max(len(name) for name, _, _ in rows))
    print(f"  {'candidate':{wide}} {'size':>5} " + " ".join(f"{'R2 lag ' + str(k):>9} {'first':>6}" for k in lags))
    for name, size, found in rows:
        cells = " ".join(f"{found[k][0]:>9.3f} {found[k][1]:>6.2f}" if k in found and found[k] else f"{'':>9} {'':>6}" for k in lags)
        print(f"  {name:{wide}} {size:>5} {cells}")


def candidates(quick=False):
    leaks = (1.0, 0.3, 0.1, 0.03, 0.01, 0.003, 0.001, 0.0003)
    out = [(f"ema {a:g}", lambda a=a: Ema([a])) for a in leaks]
    out += [("ema three bands", lambda: Ema([a for _, a in BANDS])), ("ema six bands", lambda: Ema([a for _, a in SIX])),
            ("ema three bands, opens", lambda: Ema([a for _, a in BANDS], beta=1.0))]
    out += [(f"esn {a:g}", lambda a=a: Esn(((96, a),))) for a in (leaks if not quick else (0.03, 0.003))]
    out += [("esn three bands (tonight's)", lambda: Esn()), ("esn six bands", lambda: Esn(SIX)),
            ("esn three bands, opens", lambda: Esn(beta=1.0)), ("esn three bands, closes", lambda: Esn(beta=-1.0)),
            ("esn six bands, opens", lambda: Esn(SIX, beta=1.0))]
    coords, signals = np.r_[np.ones(PCS), 0, 0], np.r_[np.zeros(PCS), 1, 1]
    out += [("esn three bands, coordinates only", lambda: Esn(keep=coords)),
            ("esn three bands, hesitation and surprise only", lambda: Esn(keep=signals))]
    if not quick:
        out += [(f"esn three bands, radius {r:g}", lambda r=r: Esn(radius=r)) for r in (0.5, 1.2)]
        out += [(f"esn three bands, {n * 3} units", lambda n=n: Esn(tuple((n, a) for _, a in BANDS))) for n in (16, 64)]
    return out


def replay(a):
    arms = load(a.directory, a.warm)
    if len(arms) < 4:
        raise SystemExit(f"{a.directory}: fewer than four arms have enough logged entries yet")
    lags = (0, 1, 2, 5)
    n_entries = {k: len(v["ends"]) for k, v in arms.items()}
    print(f"replay: {len(arms)} arms; logged entries per arm {min(n_entries.values())} to {max(n_entries.values())} "
          f"(from turn {min(v['first_turn'] for v in arms.values())}); {sum(len(v['stream']) for v in arms.values())} tokens; "
          f"the first {a.warm} logged entries of an arm are heard and not scored")
    targets = {k: v["targets"] for k, v in arms.items()}
    rows = []
    for name, make in candidates(a.quick):
        c = make()
        feats = {k: run(c, v["stream"], v["ends"])[0] for k, v in arms.items()}
        rows.append((name, c.size, score(feats, targets, lags, warm=a.warm)))
    table(rows, lags)
    if a.quick:
        return
    # intrinsic plasticity: adapted on the other arms, frozen, then heard and scored on the held-out arm's side of each split.
    # One adaptation per group of held-out arms keeps this to a few passes.
    print("\n  with intrinsic plasticity. Four groups of arms take turns being held out; each time every unit's gain and bias "
          "are adapted\n  on the other arms' streams and frozen, all arms are then heard by that reservoir, and the readout is "
          "fitted on the other arms:")
    names = sorted(arms)
    groups = [names[g::4] for g in range(4)]
    rows = []
    for label, kw in (("esn three bands", {}), ("esn six bands", {"bands": SIX}), ("esn three bands, radius 0.5", {"radius": 0.5}),
                      ("esn three bands, radius 1.2", {"radius": 1.2})):
        plain = Esn(**kw)
        same = {k: run(plain, v["stream"], v["ends"])[0] for k, v in arms.items()}
        rows.append((f"{label}, as drawn", plain.size, evaluate([(held, same) for held in groups], targets, lags, warm=a.warm)))
        for sigma in (0.1, 0.3):
            folds, gains = [], []
            for held in groups:
                c = Esn(**kw).adapt([arms[k]["stream"] for k in names if k not in held], sigma=sigma)
                gains.append(c.gain.copy())
                folds.append((held, {k: run(c, v["stream"], v["ends"])[0] for k, v in arms.items()}))
            rows.append((f"{label}, adapted to {sigma:g}", plain.size, evaluate(folds, targets, lags, warm=a.warm)))
            gains = np.array(gains)
            print(f"    {label}, target width {sigma:g}: gains after adaptation, median {np.median(gains):.2f}")
    table(rows, lags)


def levels(hesitation, ends, within):
    """The level a token's hesitation is measured from: its arm's mean, or (within) the mean
    of the entry it belongs to. Tokens after the last entry end keep the arm's mean."""
    hesitation = np.asarray(hesitation, dtype=float)
    out = np.full(len(hesitation), hesitation.mean() if len(hesitation) else 0.0)
    if within:
        a = 0
        for b in ends:
            b = min(int(b), len(hesitation))
            if b > a:
                out[a:b] = hesitation[a:b].mean()
            a = max(a, b)
    return out


def ahead(a):
    """A benchmark of our own, after the paper's: from the state at token t, how undecided
    will the model be k tokens on? Against the inputs at t alone. State and hesitation are
    both taken from their arm's own mean, so what is scored is the rise and fall within an
    arm, and knowing that an arm is a hesitant one earns nothing. A second table takes the
    hesitation from the mean of the entry the token belongs to: an arm whose text loops for
    whole entries is unhesitating for hundreds of tokens, and knowing that is not foresight."""
    arms = load(a.directory, a.warm)
    every = 4
    steps = (1, 5, 20, 60)
    makers = [("the inputs at t alone", None), ("ema three bands", lambda: Ema([x for _, x in BANDS])),
              ("esn three bands (tonight's)", lambda: Esn()), ("esn six bands", lambda: Esn(SIX)), ("esn 1 (no leak)", lambda: Esn(((96, 1.0),)))]
    feats = {}
    for name, make in makers:
        feats[name] = {k: centred(v["stream"][::every] if make is None else run(make(), v["stream"], v["ends"], every)[1])
                       for k, v in arms.items()}
    for within in (False, True):
        level = {k: levels(v["stream"][:, HES], v["ends"], within) for k, v in arms.items()}
        print(f"ahead: {len(arms)} arms; every {every}th token; R2 for the heard hesitation k tokens on, arm left out; hesitation taken from "
              + ("the mean of the entry it is in" if within else "its arm's mean"))
        print(f"  {'candidate':30} " + " ".join(f"{'k=' + str(k):>8}" for k in steps))
        for name, _ in makers:
            cells = []
            for step in steps:
                resid = total = 0.0
                for held in arms:
                    def pair(k):
                        idx = np.arange(0, len(arms[k]["stream"]), every)
                        ok = idx + step < len(arms[k]["stream"])
                        return feats[name][k][: len(idx)][ok], arms[k]["stream"][idx[ok] + step, HES] - level[k][idx[ok] + step]
                    xs, ys = zip(*[pair(k) for k in arms if k != held])
                    x, y = np.vstack(xs), np.concatenate(ys)
                    mean, sd = x.mean(axis=0), x.std(axis=0) + 1e-9
                    w = ridge(np.c_[(x - mean) / sd, np.ones(len(x))], y[:, None], max(10.0, len(x) / 50))
                    hx, hy = pair(held)
                    p = (np.c_[(hx - mean) / sd, np.ones(len(hx))] @ w)[:, 0]
                    resid += float(((hy - p) ** 2).sum())
                    total += float((hy ** 2).sum())
                cells.append(1 - resid / total)
            print(f"  {name:30} " + " ".join(f"{c:>8.3f}" for c in cells))


def check(a):
    """The night's own reservoir, replayed from its saved state, against the states it saved."""
    worst, n = 0.0, 0
    for name in sorted(os.listdir(a.directory)):
        paths = [os.path.join(a.directory, name, f) for f in ("heard.npy", "heard_ends.npy", "reservoir.npy")]
        if not all(os.path.exists(p) for p in paths):
            continue
        heard, ends, states = np.load(paths[0]).astype(float), np.load(paths[1]).astype(int), np.load(paths[2]).astype(float)
        count = min(len(ends), len(states))
        logged = [i for i in range(1, count) if ends[i] > ends[i - 1] and ends[i] <= len(heard)]
        if not logged:
            continue
        r = Reservoir(PCS + 2)
        r.x = states[logged[0] - 1].copy()
        for i in logged:
            for u in heard[ends[i - 1]:ends[i]]:
                r.step(u)
            worst = max(worst, float(np.max(np.abs(r.x - states[i]))))
            n += 1
    print(f"check: {n} entries replayed from the saved state before each arm's first logged entry; "
          f"largest difference from the saved states {worst:.2e}")


def landscape(a):
    """The run's own reservoir after each entry (reservoir.npy): how far each arm's slowest band travels."""
    slow = BANDS[-1][0]
    states = {}
    for name in sorted(os.listdir(a.directory)):
        path = os.path.join(a.directory, name, "reservoir.npy")
        if os.path.exists(path) and len(np.load(path)) >= 12:
            states[name] = np.load(path).astype(float)[1:, -slow:]          # after the shared first entry
    if not states:
        raise SystemExit("no arm has twelve entries yet")
    everything = np.vstack(list(states.values()))
    scale = float(np.sqrt(((everything - everything.mean(axis=0)) ** 2).sum(axis=1).mean()))
    print(f"landscape: the slowest band ({slow} units, leak {BANDS[-1][1]}) after each entry; distances in units of the "
          f"root-mean-square distance of all arms' entries from their common mean")
    print(f"  {'arm':12} {'n':>3} {'spread':>7} {'step':>6} {'drift':>6} {'thirds apart':>13} {'from none':>10}")
    none_mean = states["none"].mean(axis=0) if "none" in states else None
    for name, s in states.items():
        third = max(2, len(s) // 3)
        spread = float(np.sqrt(((s - s.mean(axis=0)) ** 2).sum(axis=1).mean()))
        step = float(np.linalg.norm(np.diff(s, axis=0), axis=1).mean())
        drift = float(np.linalg.norm(s[-third:].mean(axis=0) - s[:third].mean(axis=0)))
        within = float(np.sqrt((((s[:third] - s[:third].mean(axis=0)) ** 2).sum(axis=1).mean()
                                + ((s[-third:] - s[-third:].mean(axis=0)) ** 2).sum(axis=1).mean()) / 2))
        apart = drift / within if within else float("nan")
        away = float(np.linalg.norm(s.mean(axis=0) - none_mean)) / scale if none_mean is not None else float("nan")
        print(f"  {name:12} {len(s):>3} {spread / scale:>7.2f} {step / scale:>6.2f} {drift / scale:>6.2f} {apart:>13.2f} {away:>10.2f}")
    print("  spread: of an arm's entries about their own mean; step: between consecutive entries; drift: between the means of "
          "the first and last third;\n  thirds apart: that drift over the spread within a third; from none: the arm's mean from the none arm's")


# ---------------------------------------------------------------- the paper's benchmark

def narma10(n, rng):
    """y(k+1) = 0.3 y(k) + 0.05 y(k) sum_{i=0..9} y(k-i) + 1.5 u(k-9) u(k) + 0.1, u uniform on [0, 0.5]."""
    u = rng.uniform(0, 0.5, size=n)
    y = np.zeros(n)
    for k in range(9, n - 1):
        y[k + 1] = 0.3 * y[k] + 0.05 * y[k] * y[k - 9:k + 1].sum() + 1.5 * u[k - 9] * u[k] + 0.1
    return u, y


def narma(a):
    """Does letting units adapt help a reservoir on the task the paper used? Their setting was
    a Fermi unit with an exponential target and an online readout; this is the tanh unit with
    a Gaussian target and a ridge readout, so the comparison is of direction, not of numbers."""
    print("narma: tenth-order NARMA; 100 tanh units, no leak; 3,000 steps to fit, 2,000 to test; error is the root of the "
          "mean squared error over the target's standard deviation; five weight draws per cell")
    print(f"  {'spectral radius':>15} {'input scale':>12} {'as drawn':>10} {'adapted 0.1':>12} {'adapted 0.3':>12}")
    for radius in (0.3, 0.9, 1.5):
        for in_scale in (0.05, 0.5, 5.0):
            cells = []
            for sigma in (None, 0.1, 0.3):
                errors = []
                for draw in range(5):
                    rng = np.random.default_rng(1000 + draw)
                    u, y = narma10(5400, rng)
                    stream = (u[:, None] - 0.25) * 4                      # one input, about unit range
                    c = Esn(((100, 1.0),), n_in=1, seed=77 + draw, radius=radius, in_scale=in_scale)
                    if sigma is not None:
                        c.adapt([stream[:3000]], sigma=sigma, eta=0.0005)
                    x, states = c.start(), []
                    for row in stream:
                        x = c.step(x, row)
                        states.append(x.copy())
                    states = np.c_[np.array(states), np.ones(len(stream))]
                    if not (np.isfinite(states).all() and np.isfinite(y).all()):
                        continue
                    fit, test = slice(400, 3400), slice(3400, 5400)
                    w = ridge(states[fit], y[fit][:, None], 1e-6)
                    errors.append(float(np.sqrt(((states[test] @ w)[:, 0] - y[test]).var() + ((states[test] @ w)[:, 0] - y[test]).mean() ** 2)
                                        / y[test].std()))
                cells.append(float(np.mean(errors)) if errors else float("nan"))
            print(f"  {radius:>15g} {in_scale:>12g} {cells[0]:>10.3f} {cells[1]:>12.3f} {cells[2]:>12.3f}")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="what", required=True)
    sub.add_parser("narma").set_defaults(run=narma)
    for name, fn in (("check", check), ("replay", replay), ("ahead", ahead), ("landscape", landscape)):
        s = sub.add_parser(name)
        s.add_argument("directory")
        s.add_argument("--warm", type=int, default=2, help="logged entries heard before any is scored")
        s.add_argument("--quick", action="store_true", help="fewer candidates, no adaptation")
        s.set_defaults(run=fn)
    a = p.parse_args()
    a.run(a)


if __name__ == "__main__":
    main()
