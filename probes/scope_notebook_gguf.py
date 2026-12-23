"""Use the existing isolated llama.cpp reader for raw notebook documents."""
import ctypes as c
import hashlib
import json

import numpy as np

from probes.scope_gguf import Reader


class GGUFWriter(Reader):
    @property
    def tok(self):
        return self

    def encode(self, text):
        if "\x00" in text:
            raise ValueError("Cannot encode a NUL in the GGUF opening")
        return super().encode(text)

    def decode(self, ids):
        # A character can span token boundaries. Join the bytes before decoding.
        buf = c.create_string_buffer(4096)
        data = bytearray()
        for token in ids:
            n = self.lib.scope_piece(token, buf, len(buf))
            if n < 0:
                raise ValueError("Invalid token or oversized piece")
            data.extend(buf.raw[:n])
        return data.decode("utf-8", errors="replace")

    def info(self, path):
        if not hasattr(self.lib, "scope_eogs"):
            raise RuntimeError("Rebuild the GGUF adapter for notebook stop detection")
        self.lib.scope_eogs.argtypes = [np.ctypeslib.ndpointer(dtype=np.int32, ndim=1,
                                                               flags="C_CONTIGUOUS"), c.c_int]
        ids = np.empty(self.size, np.int32)
        count = self.lib.scope_eogs(ids, self.size)
        if not 0 < count <= self.size:
            raise ValueError("No stop tokens declared in GGUF")
        stat = path.stat()
        meta = json.dumps([path.name, stat.st_size, stat.st_mtime_ns]).encode()
        return dict(name=path.name, fingerprint=hashlib.sha256(meta).hexdigest(),
                    bos=None if self.bos < 0 else self.bos, stops=ids[:count].tolist(),
                    capacity=self.capacity)
