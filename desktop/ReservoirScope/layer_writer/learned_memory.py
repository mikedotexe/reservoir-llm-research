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


class SourceLedger:
    """First use of an ID in this session, kept separate from readout weights.

    A role marks a field, not ownership of the idea. Keep at most one location
    per vocabulary ID. Attempt IDs distinguish notes on otherwise silent turns.
    """

    def __init__(self):
        self.first = {}

    def observe(self, role, attempt, ids):
        if role not in ("opening", "note", "writer", "unresolved"):
            raise ValueError(role)
        for position, token in enumerate(ids):
            self.first.setdefault(int(token), (role, attempt, position))

    def stage(self, role, attempt, rendered, bare):
        """Match the supplied field against the actual frame, excluding role tokens.

        A tokenizer can merge across the boundary. In that case mark IDs in
        the frame unresolved so a later writer echo cannot claim priority.
        """
        if role not in ("opening", "note"):
            raise ValueError(role)
        staged = SourceLedger()
        staged.first = self.first.copy()
        body, frame = tuple(bare), tuple(rendered)
        if body and any(frame[i:i+len(body)] == body for i, t in enumerate(frame) if t == body[0]):
            staged.observe(role, attempt, body)
        else:
            staged.observe("unresolved", attempt, frame)
        return staged

    def written(self, attempt, ids, eligible):
        """Call only when publishing a successful segment. No raw IDs in the trace."""
        self.observe("writer", attempt, ids)
        return dict(attempt=attempt, locations=[
            (i, *self.first[int(t)]) for i, t in enumerate(ids) if eligible[t]
        ])


def unit(rows):
    return rows / np.maximum(1e-8, np.linalg.norm(rows, axis=-1, keepdims=True))


def ridge(rows, labels, *, shuffle_seed=None, weights=None):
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
    if weights is not None:
        weights = np.asarray(weights)
        if (weights.shape != labels.shape or not np.isfinite(weights).all()
                or weights.min() < 0.25 or weights.max() > 1.75):
            raise ValueError("Invalid page contributions")
        targets *= weights[:, None]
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

    def groups(self, *, retained_tokens=None):
        """Return bounded groups of examples without mixing reply boundaries."""
        # After trimming, only the newest complete reply and any subsequent
        # capped segments can remain. A hard rollover can evict the former.
        visible = retained_tokens is None or retained_tokens > self.partial_tokens
        older = self.completed[:-1] if visible else self.completed[-MAX_PAGES:]
        pages = [p for p in older if p]
        if not pages:
            return ()
        share = FIT_ROWS // len(pages)
        return tuple(spaced(p, share) for p in pages)

    def examples(self, *, retained_tokens=None):
        pages = self.groups(retained_tokens=retained_tokens)
        return len(pages), tuple(x for p in pages for x in p)


@dataclass(frozen=True)
class Readout:
    center: Any
    left: Any
    right: Any
    lookup: Any

    @classmethod
    def fit(cls, mx, examples, eligible, *, weights=None):
        if len(examples) < 2:
            return None
        rows = np.stack([row for row, _ in examples])
        labels = np.array([t for _, t in examples], dtype=np.int32)
        if labels.min() < 0 or labels.max() >= len(eligible) or not eligible[labels].all():
            raise ValueError("Ineligible learned target")
        center, left, right, columns = ridge(rows, labels, weights=weights)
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


@dataclass(frozen=True)
class PageReadout:
    """Experimental alternative for matched replays. No change to Studio's default.

    Keep the same pooled ridge fit but recover the contribution of each stored
    target before combining pages. Only the query changes at each token.
    Columns are sparse vocabulary IDs. Unseen IDs score zero.
    """
    center: Any
    keys: Any
    inverse: Any
    targets: Any
    membership: Any
    owner: Any
    lookup: Any
    columns: Any

    @classmethod
    def fit(cls, mx, groups, eligible):
        if len(groups) > MAX_PAGES or any(not g or len(g) > PER_PAGE for g in groups):
            raise ValueError("Invalid page boundaries")
        pairs = [pair for group in groups for pair in group]
        if len(pairs) > FIT_ROWS:
            raise ValueError("Too many fitted rows")
        if len(pairs) < 2:
            return None
        rows = np.stack([x for x, _ in pairs]).astype(np.float32)
        labels = np.asarray([t for _, t in pairs])
        if (rows.ndim != 2 or not rows.shape[1] or not np.isfinite(rows).all()
                or labels.ndim != 1 or labels.dtype.kind not in "iu" or labels.min() < 0
                or labels.max() >= len(eligible) or not eligible[labels].all()):
            raise ValueError("Invalid state or ineligible target")
        center = rows.mean(0)
        x = unit(rows - center)
        eye = np.eye(len(rows))
        inverse = np.linalg.solve(x @ x.T + eye, eye).astype(np.float32)
        columns, index = np.unique(labels, return_inverse=True)
        targets = np.eye(len(columns), dtype=np.float32)[index]
        sizes = [len(group) for group in groups]
        owner = np.repeat(np.arange(len(groups), dtype=np.int32), sizes)
        membership = np.eye(len(groups), dtype=np.float32)[owner]
        membership /= np.asarray(sizes, dtype=np.float32)
        lookup = np.zeros(len(eligible), dtype=np.int32)
        lookup[columns] = 1 + np.arange(len(columns))
        return cls(*map(mx.array, (center, x.T, inverse, targets, membership,
                                   owner, lookup, columns.astype(np.int32))))

    def read(self, mx, hidden):
        """Return pooled, routed and rotated scores plus unrotated page weights.

        The mean squared positive cosine favors pages with several nearby cues.
        A common floor damps weak evidence. Routing is applied AFTER the solve
        so each example votes only for its own observed token. Rotate the same
        weights one place for a control with no fixed pages (when n >= 2).
        """
        query = hidden - self.center
        direction = query / mx.maximum(mx.linalg.norm(query, axis=-1, keepdims=True), 1e-8)
        similarity = direction @ self.keys
        positive = mx.maximum(similarity, 0.)
        affinity = (positive * positive) @ self.membership + 0.01
        weights = affinity / mx.sum(affinity, axis=-1, keepdims=True)
        votes = similarity @ self.inverse
        pooled = votes @ self.targets
        baseline = mx.clip(pooled * GAIN, -1.5, 1.5)
        if weights.shape[-1] == 1:
            return baseline, baseline, baseline, weights
        length = mx.linalg.norm(pooled, axis=-1, keepdims=True)

        def weighted(w):
            moved = (votes * w[..., self.owner]) @ self.targets
            size = mx.linalg.norm(moved, axis=-1, keepdims=True)
            # Match L2 before clipping, not TV. Never amplify a cancelled read.
            flat = mx.max(w, axis=-1, keepdims=True) == mx.min(w, axis=-1, keepdims=True)
            normalized = moved * (length / mx.maximum(size, 1e-8))
            return mx.where(flat | (size < 1e-8), baseline,
                            mx.clip(normalized * GAIN, -1.5, 1.5))

        rotated = mx.concatenate((weights[..., -1:], weights[..., :-1]), axis=-1)
        return baseline, weighted(weights), weighted(rotated), weights

    def delta(self, mx, hidden):
        """Expand a single experimental routed read for redistribute_content."""
        _, routed, _, _ = self.read(mx, hidden)
        return mx.concatenate((mx.zeros_like(routed[:1]), routed))[self.lookup]
