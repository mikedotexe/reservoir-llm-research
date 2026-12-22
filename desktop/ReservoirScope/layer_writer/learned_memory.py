"""Temporary content readout for Studio's opt-in Learned memory writer.

A page holds only (pre-token state, sampled content ID) pairs.  No archived
text enters attention.  The caller stages a new history per request, then
publishes it only with an accepted reply. Nothing is fitted to a human note.
"""
from dataclasses import dataclass
from typing import Any

import numpy as np


GAIN = 3.0
MAX_PAGES = 16
PER_PAGE = 256
FIT_ROWS = 1536


def unit(rows):
    return rows / np.maximum(1e-8, np.linalg.norm(rows, axis=-1, keepdims=True))


def ridge(rows, labels, *, shuffle_seed=None):
    """Fit normalized predecessor states to content columns with unit ridge.

    The optional second block is a control used only by the offline study.
    """
    if (rows.ndim != 2 or labels.ndim != 1 or len(rows) != len(labels)
            or not np.isfinite(rows).all() or len(rows) < 2):
        raise ValueError("Invalid feature/label pairs")
    center = rows.mean(0)
    x = unit(rows - center)
    cols, index = np.unique(labels, return_inverse=True)
    targets = np.eye(len(cols))[index]
    gram = x @ x.T + np.eye(len(rows))
    if shuffle_seed is not None:
        order = np.random.default_rng(shuffle_seed).permutation(len(rows))
        targets = np.hstack((targets, targets[order]))
    solution = np.linalg.solve(gram, targets)
    return center, x.T, solution.astype(np.float32), cols


def spaced(rows, limit):
    """Keep temporal coverage without sorting by word, novelty or likelihood."""
    if len(rows) <= limit:
        return tuple(rows)
    return tuple(rows[i] for i in np.linspace(0, len(rows) - 1, limit, dtype=int))


@dataclass(frozen=True)
class History:
    # Hold out the latest complete reply as long as its IDs are in context.
    # Track all partial tokens, including non-content tokens and punctuation.
    completed: tuple = ()
    partial: tuple | None = None
    partial_tokens: int = 0

    def accept(self, rows, *, ended, token_count=0):
        page = spaced((self.partial or ()) + tuple(rows), PER_PAGE)
        if not ended:
            return History(self.completed, page, self.partial_tokens + token_count)
        return History((self.completed + (page,))[-(MAX_PAGES + 1):])

    def close_partial(self):
        # A human turn can interrupt a long answer. A stop may also be the
        # very first draw after a cap. Neither case adds an empty page.
        return self if self.partial is None else self.accept((), ended=True)

    def examples(self, *, retained_tokens=None):
        # After trimming, only the newest complete reply and any subsequent
        # capped segments can remain. A hard rollover can evict the former.
        visible = retained_tokens is None or retained_tokens > self.partial_tokens
        older = self.completed[:-1] if visible else self.completed[-MAX_PAGES:]
        pages = [p for p in older if p]
        if not pages:
            return 0, ()
        share = FIT_ROWS // len(pages)
        return len(pages), tuple(x for p in pages for x in spaced(p, share))


@dataclass(frozen=True)
class Readout:
    center: Any
    left: Any
    right: Any
    lookup: Any

    @classmethod
    def fit(cls, mx, examples, eligible):
        if len(examples) < 2:
            return None
        rows = np.stack([row for row, _ in examples])
        labels = np.array([t for _, t in examples], dtype=np.int32)
        if labels.min() < 0 or labels.max() >= len(eligible) or not eligible[labels].all():
            raise ValueError("Ineligible learned target")
        center, left, right, columns = ridge(rows, labels)
        # Column zero gives every unseen word a zero direct adjustment.
        # Store only the small factors, never a hidden x vocabulary matrix.
        lookup = np.zeros(len(eligible), dtype=np.int32)
        lookup[columns] = np.arange(1, len(columns) + 1)
        right = np.pad(right, ((0, 0), (1, 0)))
        return cls(*map(mx.array, (center, left, right, lookup)))

    def delta(self, mx, hidden):
        cue = hidden - self.center
        direction = cue / mx.maximum(1e-8, mx.linalg.norm(cue))
        scores = (direction @ self.left) @ self.right
        return mx.clip(scores * GAIN, -1.5, 1.5)[self.lookup]
