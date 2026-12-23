"""Session-local six-sector dynamics for Studio's experimental Reservoir-led preset.

This is a reduced model inspired by the ejection study at 5b40fbd0, not a
reproduction of its 64-node rings. Only accepted writer content excites it.
No timer fallback, retrieval decision, phase injection or language cues.
"""
from collections import deque

import numpy as np

if __package__:
    from .learned_memory import MAX_PAGES, Readout
else:
    from learned_memory import MAX_PAGES, Readout


UNITS, SECTORS = 96, 6
WINDOW = 32
ON, OFF, HOLD = 24, 12, 12
OPENING, EVENT, CONTINUE, NOTE = 1, 2, 3, 4


class PrimeMover:
    """Stage a copy with the token window. Publish only on successful attempts."""

    def __init__(self, seed):
        self.seed = int(seed) % 2**32
        self.state = np.zeros((UNITS, SECTORS))
        self.trace = np.zeros_like(self.state)
        self.adaptation = np.zeros_like(self.state)
        self.g = np.zeros((UNITS, SECTORS, SECTORS))
        self.pages = deque(maxlen=MAX_PAGES + 1)
        self.sustained = deque(maxlen=HOLD)
        self.armed = True
        self.read = None
        self.quiet = 0
        self.last = {}
        self.gains = ()

    def _pattern(self, rows):
        # A stable random projection of the page's content IDs, with diminishing
        # returns for repeated pieces. No language-specific vocabulary or text.
        field = np.zeros_like(self.state)
        ids, counts = np.unique([int(token) for _, token in rows], return_counts=True)
        for token, n in zip(ids, counts):
            rng = np.random.default_rng([self.seed, int(token), 21])
            field += np.sqrt(n) * rng.standard_normal(field.shape)
        field -= field.mean(axis=1, keepdims=True)
        return field / np.sqrt(SECTORS * (len(rows) + 3))

    def observe(self, rows):
        """Mirror each completed page, including an empty content sample."""
        page = self._pattern(rows)
        self.pages.append(page if rows else None)
        if rows:
            self.g *= .65
            self.g += page[:, :, None] * page[:, None, :]
            self.trace += .052 * page

    def _step(self):
        # G and a fading direction from recent writing supply the drive.
        # Adaptation lags the faster state. Neither sees an elapsed-step count.
        energy = np.trace(self.g, axis1=1, axis2=2)[:, None]
        projection = (self.g @ (self.state + self.trace)[..., None])[..., 0]
        drive = .038 * np.tanh(1.5 * projection / ((energy + .15) * .038))
        self.state += (drive - self.adaptation - self.state) / 20.
        self.adaptation += (3. * self.state - self.adaptation) / 100.
        self.trace *= .98
        active = int(np.count_nonzero(np.mean(self.state**2, axis=1) >= .010**2))
        if active < OFF:
            self.armed = True
        if self.armed and active >= ON:
            self.sustained.append(self.state.copy())
        else:
            self.sustained.clear()
        return active

    def request(self, *, opening=False, note=False, continuation=False):
        """At most one opportunity. A window boundary never forces a call."""
        ticks = peak = 0
        event = OPENING if opening else NOTE if note else CONTINUE if continuation else 0
        if event != CONTINUE:
            self.read = None
            self.gains = ()
        if not event:
            for ticks in range(1, WINDOW + 1):
                peak = max(peak, self._step())
                if len(self.sustained) == HOLD:
                    self.read = np.mean(self.sustained, axis=0)
                    self.sustained.clear()
                    self.armed = False
                    # Consume a burst once. Keep the slower adaptation and matrix.
                    self.state *= .15
                    self.trace *= .25
                    event = EVENT
                    break
            if not event:
                self.quiet += 1
        self.last = dict(prime_mover=1, prime_event=event, prime_ticks=ticks,
                         prime_peak=peak, prime_pages=0)
        return self.last

    def _alignment(self, pattern):
        denom = np.linalg.norm(self.read) * np.linalg.norm(pattern)
        return float(np.sum(self.read * pattern)) / max(denom, 1e-12)

    def fit(self, mx, history, eligible, retained_tokens=None):
        """Modulate the existing ridge targets by each older page's alignment.

        All eligible pages keep a vote. The writer's changing predecessor
        state still determines the learned score for each next token.
        """
        groups = history.groups(retained_tokens=retained_tokens)
        examples = [e for page in groups for e in page]
        weights = None
        if self.read is not None and len(examples) >= 2:
            patterns = tuple(self.pages)
            if len(history.completed) != len(patterns):
                raise ValueError("Reservoir page history is out of step")
            visible = retained_tokens is None or retained_tokens > history.partial_tokens
            older = patterns[:-1] if visible else patterns[-MAX_PAGES:]
            scores = np.array([self._alignment(p) for p in older if p is not None])
            if len(scores) != len(groups):
                raise ValueError("Missing reservoir page")
            if len(scores) > 1:
                scores -= scores.mean()
            self.gains = tuple(map(float, 1. + .75 * np.tanh(4. * scores)))
            weights = np.repeat(self.gains, [len(page) for page in groups])
            self.last["prime_pages"] = len(groups)
        return Readout.fit(mx, examples, eligible, weights=weights)
