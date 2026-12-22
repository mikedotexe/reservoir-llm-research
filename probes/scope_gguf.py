"""In-process GGUF adapter for testing a recalled vector in an existing input position."""
import ctypes as c
from operator import index
from pathlib import Path

import numpy as np


class Reader:
    def __init__(self, library, model, capacity=256):
        self.capacity = index(capacity)
        if not 256 <= self.capacity <= 8192:
            raise ValueError("context capacity must be between 256 and 8192 tokens")
        self.lib = lib = c.CDLL(str(Path(library).resolve()))
        integers = np.ctypeslib.ndpointer(dtype=np.int32, ndim=1, flags="C_CONTIGUOUS")
        floats = np.ctypeslib.ndpointer(dtype=np.float32, ndim=1, flags="C_CONTIGUOUS")
        lib.scope_open.argtypes = [c.c_char_p, integers]
        lib.scope_close.restype = None
        lib.scope_tokenize.argtypes = [c.c_char_p, integers, c.c_int]
        lib.scope_piece.argtypes = [c.c_int, c.c_char_p, c.c_int]
        lib.scope_forward.argtypes = [integers, c.c_int, c.c_int, floats, floats]
        self._step = getattr(lib, "scope_step", None)
        if self._step is not None:
            self._step.argtypes = [c.c_int, floats]
        self._used = 0
        lib.scope_embedding.argtypes = [c.c_int, floats]
        dims = np.empty(3, np.int32)
        if self.capacity == 256:
            result = lib.scope_open(bytes(Path(model)), dims)
        else:
            open_with_capacity = getattr(lib, "scope_open_with_capacity", None)
            if open_with_capacity is None:
                raise RuntimeError("rebuild the GGUF adapter to use longer contexts")
            open_with_capacity.argtypes = [c.c_char_p, integers, c.c_int]
            result = open_with_capacity(bytes(Path(model)), dims, self.capacity)
        if result:
            if result != -1:
                self.close()
            raise RuntimeError(f"scope_open failed at {result}")
        self.size, self.width, self.bos = map(int, dims)
        self.embeddings = {}

    def close(self):
        self._used = 0
        self.lib.scope_close()

    def encode(self, text):
        ids = np.empty(self.capacity, np.int32)
        n = self.lib.scope_tokenize(text.encode(), ids, len(ids))
        if n < 0:
            raise ValueError("prompt too long")
        return ids[:n].tolist()

    def piece(self, token):
        dst = c.create_string_buffer(4096)
        n = self.lib.scope_piece(token, dst, len(dst))
        if n < 0:
            raise ValueError("invalid token or oversized piece")
        return dst.raw[:n].decode(errors="replace")

    def embedding(self, token):
        if token not in self.embeddings:
            vector = np.zeros(self.width, np.float32)
            if self.lib.scope_embedding(token, vector):
                raise ValueError("missing token vector")
            self.embeddings[token] = vector
        return self.embeddings[token]

    def forward(self, ids, slot=-1, vector=None):
        """Evaluate a prompt with fresh KV, as in the original adapter."""
        return self.begin(ids, slot, vector)

    def begin(self, ids, slot=-1, vector=None):
        """Reset this sequence and return next-token logits for the full prefix."""
        self._used = 0
        ids = np.asarray(ids)
        slot = index(slot)
        if ids.ndim != 1 or not 1 <= ids.size <= self.capacity or not -1 <= slot < ids.size:
            raise ValueError("invalid prompt length or slot")
        if ids.dtype.kind not in "iu" or ids.min() < 0 or ids.max() >= self.size:
            raise ValueError("invalid token ID")
        ids = np.ascontiguousarray(ids, np.int32)
        if vector is None:
            if slot != -1:
                raise ValueError("missing vector")
            vector = np.zeros(self.width, np.float32)
        vector = np.ascontiguousarray(vector, np.float32)
        if vector.shape != (self.width,) or not np.isfinite(vector).all():
            raise ValueError("bad vector")
        scores = np.empty(self.size, np.float32)
        rc = self.lib.scope_forward(ids, len(ids), slot, vector, scores)
        if rc or not np.isfinite(scores).all():
            raise RuntimeError(f"GGUF forward failed, code {rc}")
        self._used = len(ids)
        return scores

    def step(self, token):
        """Append one sampled token, keeping any prefixed embedding in KV."""
        if self._step is None:
            raise RuntimeError("rebuild the GGUF adapter for incremental decoding")
        if not self._used:
            raise RuntimeError("call begin before step")
        token = index(token)
        if not 0 <= token < self.size or self._used >= self.capacity:
            raise ValueError("invalid token ID or full context")
        scores = np.empty(self.size, np.float32)
        rc = self._step(token, scores)
        if rc or not np.isfinite(scores).all():
            self._used = 0
            raise RuntimeError(f"GGUF step failed, code {rc}")
        self._used += 1
        return scores
