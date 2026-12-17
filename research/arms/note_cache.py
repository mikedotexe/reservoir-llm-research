#!/usr/bin/env python3
"""A record that can forget: the model's attention record with each row's own position.

Question (Mike, December 16, 2026): could a context hold the model's own notes on a page,
with the page itself kept outside as text and brought back when it is called upon?
Account: analyses/2026-12-17-notes-in-context.md.

What this is
  While a model reads, every layer keeps a key and a value for each position, and every
  later token looks back over them. mlx_lm's caches count the rows they hold and the
  position of the next token with one number, so a row can only ever be dropped from the
  end. Here each row carries its own position and the two counts are separate, so rows
  can be

    deleted    a page cut down to a few of its positions; the rest is gone, not hidden
    cut back   everything from a position on forgotten, and reading taken up from there
               (how a question is asked aside, and how what is written at a turn is taken
               out again before it returns as a page)
    kept       marked, so that the passing of a local layer's window does not remove them
               from storage
    saved      copied out, to a file if wanted, and put back
    moved      given new positions: each key is turned by the difference, with the
               layer's own rotation

Why a row can be deleted or moved at all
  Gemma 4 turns each key by its position (a rotation; RoPE) before the key is stored, and
  the attention score between a later token and a stored row depends only on how far apart
  their positions are. A stored row therefore needs nothing from its neighbours, and
  turning its key by a difference of positions is the same as having made it at the new
  position. Both are checked on the model itself (`journal_notes.py check`) and on a small
  random one (tests/test_note_cache.py).

Layers
  A local ("sliding") layer lets a token see the rows less than `window` positions back
  (1,024 in Gemma 4 12B and 31B); a global layer lets it see every row. A local layer's rows
  are dropped from storage once nothing can see them, unless they are kept, or unless a
  `hold` says the context may be cut back to a position that would still need them.
  Every layer of one kind must hold the same rows: the model makes one attention mask per
  kind, from the first layer of that kind. `Context` applies each operation to all of them.

This is an instrument for the laptop apparatus. It contacts no model service and is never
evidence about Astrid or Minime.
Dependencies beyond the standard library: mlx (the arrays are the model's own) and numpy.
"""
import contextlib
import math

import numpy as np

try:
    import mlx.core as mx
except ImportError:                      # the module can be imported, and its tests skipped, without MLX
    mx = None

STEP = 256                               # rows of storage added at a time, as mlx_lm's caches do


def turned(rope, keys, deltas, table=None):
    """Keys (1, heads, rows, dim) with row i moved along by deltas[i] positions.

    `rope` is the layer's own rotation. It is asked only for what the model itself asks of
    it: a whole number of positions forward. The rotation by d positions is read off as a
    matrix by turning the unit vectors d positions; a row moved forward is multiplied by
    that matrix and a row moved back by its transpose (a rotation's inverse). On the GPU
    this MLX build (0.32.5) returns wrong values when the same call is given a negative
    offset or one offset per row; on the CPU it does not (found December 17 by the check
    that closes scattered keys up; tests/test_note_cache.py holds a GPU case).
    `table` keeps the matrices by distance, to be shared by layers with the same rotation.
    The arithmetic is done in 32-bit floats and the result returned in the keys' own type;
    a row moved nowhere is returned untouched."""
    table = {} if table is None else table
    dims = keys.shape[-1]
    out = []
    for i, d in enumerate(int(v) for v in deltas):
        row = keys[:, :, i:i + 1, :]
        if d:
            if abs(d) not in table:
                table[abs(d)] = rope(mx.eye(dims).reshape(dims, 1, 1, dims), offset=abs(d)).reshape(dims, dims)
            matrix = table[abs(d)]
            row = (row.astype(mx.float32) @ (matrix if d > 0 else matrix.T)).astype(keys.dtype)
        out.append(row)
    return mx.concatenate(out, axis=2)


class LayerRecord:
    """One layer's keys and values, each row with its own position, in order of position.

    It stands where an mlx_lm cache stands: the attention layer reads `offset` (the
    position its new tokens take), calls `update_and_fetch`, and the model asks `make_mask`
    for the mask of a pass before any layer has been updated."""

    def __init__(self, window=None):
        self.window = window                     # None: every row is seen; else rows less than this many positions back
        self.keys = None                         # (1, heads, storage, dim); rows [0, self.rows) are live
        self.values = None
        self.rows = 0
        self.pos = np.zeros(0, dtype=np.int64)   # each live row's position, increasing
        self.kept = np.zeros(0, dtype=bool)      # rows the window's passing does not remove from storage
        self.offset = 0                          # the position the next token takes
        self.hold = None                         # a position the context may be cut back to
        self.let_go = 0                          # every unkept row below this position has left a local layer's storage

    # ------------------------------------------------------------ what mlx_lm calls

    @property
    def state(self):
        return [] if self.keys is None else [self.keys, self.values]

    @property
    def positions(self):
        return self.pos[:self.rows]

    @property
    def nbytes(self):
        if self.keys is None or not self.rows:
            return 0
        return int((self.keys.nbytes + self.values.nbytes) * self.rows / self.keys.shape[2])

    def empty(self):
        return self.rows == 0

    def size(self):
        return self.rows

    def _first_seen(self, position):
        """Index of the first stored row a token at `position` can see."""
        if self.window is None:
            return 0
        return int(np.searchsorted(self.positions, position - self.window + 1, side="left"))

    def make_mask(self, N, return_array=False, window_size=None):
        """The mask for a pass of N new tokens over the rows `update_and_fetch` will return:
        None or "causal" where mlx_lm's own caches would give those, else a boolean array
        (N, rows returned) built from the rows' positions."""
        if window_size is not None and self.window is not None and window_size != self.window:
            raise ValueError(f"the model asks for a window of {window_size}; this record was made for {self.window}")
        if N == 1:
            return None                          # one new token sees every row it is handed
        first = self.offset
        old = self.positions[self._first_seen(first):]
        earliest = int(old[0]) if len(old) else first
        clipped = self.window is not None and earliest <= first + N - 1 - self.window
        if not clipped and not return_array:
            return "causal"
        q = np.concatenate([old, np.arange(first, first + N, dtype=np.int64)])[None, :]
        p = np.arange(first, first + N, dtype=np.int64)[:, None]
        seen = q <= p
        if self.window is not None:
            seen &= q > p - self.window
        return mx.array(seen)

    def update_and_fetch(self, keys, values):
        """Store the new tokens' rows at the next positions; return the rows the first of
        them can see, and the new ones, in order of position."""
        n = keys.shape[2]
        first = self.offset
        self._release(first)
        lo = self._first_seen(first)
        self._room(n, keys, values)
        a, b = self.rows, self.rows + n
        self.keys[..., a:b, :] = keys
        self.values[..., a:b, :] = values
        self.pos[a:b] = np.arange(first, first + n, dtype=np.int64)
        self.kept[a:b] = False
        self.rows = b
        self.offset = first + n
        if lo == 0 and b == self.keys.shape[2]:
            return self.keys, self.values
        return self.keys[..., lo:b, :], self.values[..., lo:b, :]

    # ------------------------------------------------------------ storage

    def _room(self, n, keys, values):
        have = 0 if self.keys is None else self.keys.shape[2]
        if self.rows + n <= have:
            return
        extra = ((n + STEP - 1) // STEP) * STEP

        def blank(like):
            return mx.zeros((like.shape[0], like.shape[1], extra, like.shape[3]), like.dtype)

        if self.keys is None or not self.rows:
            self.keys, self.values = blank(keys), blank(values)
        else:
            self.keys = mx.concatenate([self.keys[..., :self.rows, :], blank(keys)], axis=2)
            self.values = mx.concatenate([self.values[..., :self.rows, :], blank(values)], axis=2)
        spare = self.keys.shape[2] - self.rows
        self.pos = np.concatenate([self.pos[:self.rows], np.zeros(spare, dtype=np.int64)])
        self.kept = np.concatenate([self.kept[:self.rows], np.zeros(spare, dtype=bool)])

    def _select(self, index):
        """Keep only the live rows named, in the order given (indices, or one flag per live row)."""
        index = np.asarray(index)
        if index.dtype == bool:
            index = np.nonzero(index)[0]
        if not len(index):
            self.keys = self.values = None
            self.pos, self.kept, self.rows = np.zeros(0, dtype=np.int64), np.zeros(0, dtype=bool), 0
            return
        take = mx.array(index.astype(np.int32))
        self.keys = mx.take(self.keys, take, axis=2)
        self.values = mx.take(self.values, take, axis=2)
        self.pos, self.kept, self.rows = self.pos[index].copy(), self.kept[index].copy(), len(index)

    def _release(self, first):
        """Drop from a local layer's storage the rows nothing can see any more: not the token
        about to be read, and not one read after a cut back to `hold`."""
        if self.window is None or not self.rows:
            return
        horizon = first if self.hold is None else min(first, self.hold)
        bound = horizon - self.window + 1
        dead = (self.positions < bound) & ~self.kept[:self.rows]
        if int(dead.sum()) >= STEP:
            self._select(~dead)
            self.let_go = max(self.let_go, bound)

    # ------------------------------------------------------------ forgetting, keeping, moving

    def cut(self, position):
        """Forget every row at or past `position`; the next token read takes that position."""
        if position > self.offset:
            raise ValueError(f"cannot cut back to {position}: only {self.offset} positions have been read")
        if self.window is not None and position < self.offset and max(position - self.window + 1, 0) < self.let_go:
            raise ValueError(f"rows a token at {position} would see have left storage (below {self.let_go}); "
                             "set a hold before reading past the place to return to")
        self.rows = int(np.searchsorted(self.positions, position, side="left"))
        self.offset = position

    def delete(self, positions):
        """Remove the rows at these positions. Returns how many were stored."""
        gone = np.isin(self.positions, np.asarray(list(positions), dtype=np.int64))
        if gone.any():
            self._select(~gone)
        return int(gone.sum())

    def keep(self, positions):
        """Mark the rows at these positions: the window's passing no longer removes them from storage."""
        marked = np.isin(self.positions, np.asarray(list(positions), dtype=np.int64))
        self.kept[:self.rows] |= marked
        return int(marked.sum())

    def take(self, positions):
        """A copy of the rows at these positions (those that are stored)."""
        index = np.nonzero(np.isin(self.positions, np.asarray(list(positions), dtype=np.int64)))[0]
        if not len(index):
            return {"keys": None, "values": None, "pos": np.zeros(0, dtype=np.int64), "kept": np.zeros(0, dtype=bool)}
        take = mx.array(index.astype(np.int32))
        return {"keys": mx.take(self.keys, take, axis=2), "values": mx.take(self.values, take, axis=2),
                "pos": self.positions[index].copy(), "kept": self.kept[index].copy()}

    def put(self, saved):
        """Put saved rows back at the positions they were taken from."""
        pos = np.asarray(saved["pos"], dtype=np.int64)
        if not len(pos):
            return 0
        if np.isin(pos, self.positions).any():
            raise ValueError("a row is already stored at one of these positions")
        if int(pos.max()) >= self.offset:
            raise ValueError("a row cannot be put at a position not yet read")
        self._merge(saved["keys"], saved["values"], pos, np.asarray(saved["kept"], dtype=bool))
        return len(pos)

    def _merge(self, keys, values, pos, kept):
        if self.rows:
            keys = mx.concatenate([self.keys[..., :self.rows, :], keys], axis=2)
            values = mx.concatenate([self.values[..., :self.rows, :], values], axis=2)
            pos = np.concatenate([self.positions, pos])
            kept = np.concatenate([self.kept[:self.rows], kept])
        self.keys, self.values, self.pos, self.kept, self.rows = keys, values, pos, kept, len(pos)
        order = np.argsort(pos, kind="stable")
        if (order != np.arange(len(order))).any():
            self._select(order)

    def move(self, mapping, rope, table=None):
        """Give rows new positions ({old: new}); their keys are turned by the difference.
        Returns how many stored rows were moved."""
        pos = self.positions
        index = np.nonzero(np.isin(pos, np.asarray(list(mapping), dtype=np.int64)))[0]
        if not len(index):
            return 0
        new = np.array([mapping[int(p)] for p in pos[index]], dtype=np.int64)
        delta = new - pos[index]
        if not delta.any():
            return len(index)
        rest = np.setdiff1d(np.arange(self.rows), index)
        after = np.concatenate([pos[rest], new])
        if len(np.unique(after)) != len(after):
            raise ValueError("two rows would stand at one position")
        if int(new.max()) >= self.offset or int(new.min()) < 0:
            raise ValueError("a row can only be moved to a position already read")
        moving = self.take(pos[index])
        moving["keys"] = turned(rope, moving["keys"], delta, table)
        self._select(rest)
        self._merge(moving["keys"], moving["values"], new, moving["kept"])
        return len(index)


class Context:
    """A model's whole attention record: one LayerRecord for each layer that keeps its own
    keys, the tokens read so far, and every operation applied to all layers of a kind alike."""

    def __init__(self, model, kinds, window):
        self.model = model
        self.window = window
        self.kinds = list(kinds)
        self.records = [LayerRecord(window if kind == "sliding" else None) for kind in self.kinds]
        self.ids = []                            # the token at each position read

    @classmethod
    def of(cls, env):
        """For a model loaded by native_memory.load_model."""
        return cls(env.model, env.kinds[:len(env.model.make_cache())], env.window)

    def __len__(self):
        return len(self.ids)

    def __bool__(self):
        return True

    # ------------------------------------------------------------ reading

    def read(self, ids, chunk=None):
        """Read tokens on from where the record stands, in one pass or in passes of `chunk`.
        Returns the model's scores after each token of the last pass: (tokens, vocabulary)."""
        ids = [int(t) for t in ids]
        out = None
        size = chunk or len(ids) or 1
        for a in range(0, len(ids), size):
            part = ids[a:a + size]
            out = self.model(mx.array(part)[None], cache=self.records)
            mx.eval(out, [r.state for r in self.records])
            self.ids.extend(part)
        return None if out is None else out[0]

    def cut(self, position):
        """Forget everything from `position` on."""
        for r in self.records:
            r.cut(position)
        del self.ids[position:]

    def hold(self, position):
        """Say that the context may be cut back to `position` (None: no such promise)."""
        for r in self.records:
            r.hold = position

    @contextlib.contextmanager
    def aside(self):
        """Read and write on from here, then forget all of it: on leaving, the record is
        cut back to where it stood, whatever was read in between."""
        at = len(self.ids)
        before = [r.hold for r in self.records]
        for r in self.records:
            r.hold = at if r.hold is None else min(r.hold, at)
        try:
            yield at
        finally:
            self.cut(at)
            for r, h in zip(self.records, before):
                r.hold = h

    # ------------------------------------------------------------ operations on rows

    def _chosen(self, layers):
        if layers not in ("all", "sliding", "global"):
            raise ValueError(f"layers: all, sliding or global, not {layers!r}")
        return [(i, r) for i, (r, kind) in enumerate(zip(self.records, self.kinds)) if layers in ("all", kind)]

    def delete(self, positions, layers="all"):
        positions = list(positions)
        return [r.delete(positions) for _, r in self._chosen(layers)]

    def reduce(self, a, b, keep, layers="all"):
        """Cut the span of positions [a, b) down to the positions in `keep`."""
        keep = set(int(p) for p in keep)
        return self.delete([p for p in range(a, b) if p not in keep], layers)

    def keep(self, positions, layers="all"):
        positions = list(positions)
        return [r.keep(positions) for _, r in self._chosen(layers)]

    def take(self, positions, layers="all"):
        """Copies of the rows at these positions, by layer index."""
        positions = list(positions)
        return {i: r.take(positions) for i, r in self._chosen(layers)}

    def put(self, saved):
        return [self.records[i].put(rows) for i, rows in saved.items()]

    def move(self, mapping, layers="all"):
        """Give the rows at some positions new ones, in every layer chosen."""
        mapping = {int(a): int(b) for a, b in mapping.items()}
        tables = {}                                  # the layers of a kind turn by the same matrices
        return [r.move(mapping, self.model.layers[i].self_attn.rope, tables.setdefault(self.kinds[i], {}))
                for i, r in self._chosen(layers)]

    def pack(self, a, b, keep, spacing=0.0):
        """Cut the span [a, b), the last thing read, down to the positions in `keep`, and
        draw it together. With spacing 0 the kept rows take positions a, a + 1, ... and the
        span then costs as many positions as it has rows. With a spacing between 0 and 1
        each row's distance from a is multiplied by it (rounded down; no two rows on one
        position), so the rows keep their order and that share of their distances; at 1
        nothing moves. The next token read takes the position the end of the span is drawn
        to, which is returned. Positions left without a row hold the token -1."""
        if b != len(self.ids):
            raise ValueError(f"only the end of the record can be packed: it stands at {len(self.ids)}, the span ends at {b}")
        if not 0.0 <= spacing <= 1.0:
            raise ValueError("spacing lies between 0 (closed up) and 1 (left in place)")
        keep = sorted(int(p) for p in keep)
        if any(p < a or p >= b for p in keep):
            raise ValueError("a kept position lies outside the span")
        new, last = [], a - 1
        for p in keep:
            last = max(a + int((p - a) * spacing), last + 1)
            new.append(last)
        end = max(a + math.ceil((b - a) * spacing), last + 1)
        self.reduce(a, b, keep)
        self.move(dict(zip(keep, new)))
        tokens = dict(zip(new, (self.ids[p] for p in keep)))
        self.cut(end)
        self.ids[a:] = [tokens.get(p, -1) for p in range(a, end)]
        return end

    def bring(self, positions, spaced=False):
        """Move the rows at these positions to the present: they take the next positions in
        order, or with `spaced` the next positions with the distances between them kept, and
        reading goes on after them. A local layer brings the rows it still stores."""
        positions = sorted(int(p) for p in positions)
        here = len(self.ids)
        if any(p >= here for p in positions):
            raise ValueError("a position not yet read cannot be brought forward")
        if not positions:
            return [0] * len(self.records)
        new = [here + (p - positions[0] if spaced else j) for j, p in enumerate(positions)]
        mapping, tokens = dict(zip(positions, new)), dict(zip(new, (self.ids[p] for p in positions)))
        moved, tables = [], {}
        for i, r in enumerate(self.records):
            r.offset = new[-1] + 1
            moved.append(r.move(mapping, self.model.layers[i].self_attn.rope, tables.setdefault(self.kinds[i], {})))
        self.ids.extend([tokens.get(p, -1) for p in range(here, new[-1] + 1)])
        return moved

    # ------------------------------------------------------------ what it holds

    def rows(self):
        """How many rows the layers of each kind hold (the first layer of the kind speaks for all)."""
        out = {}
        for r, kind in zip(self.records, self.kinds):
            out.setdefault(kind, r.rows)
        return out

    def uniform(self):
        """True when every layer of a kind holds rows at the same positions, as the model's masks assume."""
        first = {}
        for r, kind in zip(self.records, self.kinds):
            ref = first.setdefault(kind, r)
            if ref.offset != r.offset or not np.array_equal(ref.positions, r.positions):
                return False
        return True

    @property
    def nbytes(self):
        return sum(r.nbytes for r in self.records)


def save_rows(path, saved):
    """Write rows taken with Context.take to one .npz file."""
    flat = {}
    for i, rows in saved.items():
        if len(rows["pos"]):
            flat[f"{i}.keys"], flat[f"{i}.values"] = rows["keys"], rows["values"]
            flat[f"{i}.pos"] = mx.array(np.asarray(rows["pos"], dtype=np.int32))
            flat[f"{i}.kept"] = mx.array(np.asarray(rows["kept"], dtype=bool))
    mx.savez(path, **flat)


def load_rows(path):
    """Rows written by save_rows, ready for Context.put."""
    flat = mx.load(path)
    out = {}
    for name in flat:
        i, _, field = name.partition(".")
        out.setdefault(int(i), {})[field] = flat[name]
    for rows in out.values():
        rows["pos"] = np.array(rows["pos"]).astype(np.int64)
        rows["kept"] = np.array(rows["kept"]).astype(bool)
    return out
