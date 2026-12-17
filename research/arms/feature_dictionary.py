#!/usr/bin/env python3
"""Read a Gemma Scope 2 sparse dictionary and say what its features are, offline.

A sparse dictionary (sparse autoencoder) rewrites one layer's state, a vector of a few
thousand numbers, as a short list of active features out of many thousands, each of which
tends to mean one thing. Google's Gemma Scope 2 publishes such dictionaries for Gemma 3 (not
Gemma 4). This module reads one from the files as published, with NumPy alone:

    params.safetensors    w_enc (width, features), b_enc, threshold, w_dec (features, width), b_dec
    examples.safetensors  for every feature: the places in a corpus where it is most active,
                          the tokens it most raises and most lowers, how often it fires
    config.json           the layer it reads, its width, its target number of active features

The dictionary is a JumpReLU one: a feature's activity is `state @ w_enc + b_enc` where that
exceeds the feature's threshold and zero elsewhere; `activity @ w_dec + b_dec` gives the
state back, approximately. Whether these files expect the raw state (as assumed here) is
checked by `Dictionary.explained` on real states, never taken on trust.

Why NumPy alone: the files are an 8-byte length, a JSON header and raw little-endian arrays,
which `numpy.memmap` reads in place; nothing is copied until a feature is asked for.

    feature_dictionary.py <dictionary folder> --features 13292 3879 [--tokenizer <model id or path>]
    feature_dictionary.py <dictionary folder> --summary

Laptop apparatus; never the beings. A feature's description comes from Google's examples
file: it says where the feature fired in their corpus, which is evidence about the feature
and not a definition of it.
"""
import argparse
import json
import os
import struct

try:
    import numpy as np
except ImportError:                                 # the module documents itself without it
    np = None

DTYPES = {"F16": "<f2", "F32": "<f4", "F64": "<f8", "I8": "i1", "U8": "u1", "I16": "<i2", "I32": "<i4", "I64": "<i8", "BOOL": "?"}


def read_safetensors(path):
    """Every array of a safetensors file, mapped read-only in place."""
    with open(path, "rb") as f:
        (n,) = struct.unpack("<Q", f.read(8))
        if n > 100_000_000:
            raise ValueError(f"{path}: header length {n} is not plausible")
        head = json.loads(f.read(n))
    out = {}
    for name, spec in head.items():
        if name == "__metadata__":
            continue
        if spec["dtype"] not in DTYPES:
            raise ValueError(f"{path}: {name} has dtype {spec['dtype']}, which this reader does not know")
        start, end = spec["data_offsets"]
        shape = tuple(spec["shape"])
        dtype = np.dtype(DTYPES[spec["dtype"]])
        if int(np.prod(shape, dtype=np.int64)) * dtype.itemsize != end - start:
            raise ValueError(f"{path}: {name} says shape {shape} but holds {end - start} bytes")
        if shape:
            out[name] = np.memmap(path, dtype=dtype, mode="r", offset=8 + n + start, shape=shape)
        else:                                       # a single number
            with open(path, "rb") as f:
                f.seek(8 + n + start)
                out[name] = np.frombuffer(f.read(end - start), dtype=dtype)[0]
    return out


def write_safetensors(path, arrays):
    """The inverse, for tests: arrays (a dict of name -> ndarray) written as one file."""
    names = {np.dtype(v): k for k, v in DTYPES.items()}
    head, blobs, at = {}, [], 0
    for name, a in arrays.items():
        a = np.ascontiguousarray(a)
        blob = a.tobytes()
        head[name] = {"dtype": names[a.dtype], "shape": list(a.shape), "data_offsets": [at, at + len(blob)]}
        blobs.append(blob)
        at += len(blob)
    text = json.dumps(head).encode("utf-8")
    text += b" " * (-len(text) % 8)
    with open(path, "wb") as f:
        f.write(struct.pack("<Q", len(text)) + text + b"".join(blobs))


class Dictionary:
    def __init__(self, folder):
        self.folder = folder
        p = read_safetensors(os.path.join(folder, "params.safetensors"))
        missing = {"w_enc", "b_enc", "threshold", "w_dec", "b_dec"} - set(p)
        if missing:
            raise ValueError(f"{folder}: params lack {sorted(missing)}")
        self.w_enc, self.b_enc, self.threshold = p["w_enc"], np.asarray(p["b_enc"]), np.asarray(p["threshold"])
        self.w_dec, self.b_dec = p["w_dec"], np.asarray(p["b_dec"])
        self.width, self.features = self.w_enc.shape
        if self.w_dec.shape != (self.features, self.width):
            raise ValueError(f"{folder}: w_enc is {self.w_enc.shape} and w_dec {self.w_dec.shape}")
        self.config = {}
        if os.path.exists(os.path.join(folder, "config.json")):
            with open(os.path.join(folder, "config.json"), encoding="utf-8") as f:
                self.config = json.load(f)
        self._examples = None

    # ------------------------------------------------------------ the dictionary itself

    def encode(self, states):
        """Activity of every feature for each state: (n, width) -> (n, features)."""
        x = np.atleast_2d(np.asarray(states, dtype=np.float32))
        pre = x @ self.w_enc + self.b_enc
        return np.where(pre > self.threshold, np.maximum(pre, 0), 0).astype(np.float32)

    def decode(self, activity):
        return np.atleast_2d(activity) @ self.w_dec + self.b_dec

    def explained(self, states):
        """How much of the states' variance the dictionary gives back, and how many features
        are active per state on average. Low values mean the files expect something else
        than what they were given (another layer, another model, a rescaled state)."""
        x = np.atleast_2d(np.asarray(states, dtype=np.float32))
        activity = self.encode(x)
        left = x - self.decode(activity)
        spread = x - x.mean(axis=0, keepdims=True)
        return {"variance_explained": float(1 - (left ** 2).sum() / max(float((spread ** 2).sum()), 1e-30)),
                "active_per_state": float((activity > 0).sum(axis=1).mean()), "states": int(len(x))}

    def of_direction(self, direction, top=12):
        """Which features a direction in state space is most made of: the features whose
        decoder directions (unit length) have the largest cosine with it, either sign."""
        d = np.asarray(direction, dtype=np.float32)
        d = d / max(float(np.linalg.norm(d)), 1e-30)
        norms = np.linalg.norm(self.w_dec, axis=1)
        cos = (self.w_dec @ d) / np.maximum(norms, 1e-30)
        order = np.argsort(-np.abs(cos))[:top]
        return [(int(i), float(cos[i])) for i in order]

    # ------------------------------------------------------------ what a feature is

    @property
    def examples(self):
        if self._examples is None:
            path = os.path.join(self.folder, "examples.safetensors")
            self._examples = read_safetensors(path) if os.path.exists(path) else {}
        return self._examples

    def describe(self, feature, decode=None, places=4, before=14, after=5):
        """A feature in words: how often it fires, the tokens it most raises and lowers, and
        the places it was most active (each once per passage). decode: token ids -> text;
        without it the token ids are returned."""
        e = self.examples
        if not e:
            return {"feature": int(feature), "note": "no examples file beside this dictionary"}
        say = decode or (lambda ids: list(map(int, ids)))
        out = {"feature": int(feature), "frequency": float(e["feature_frequencies"][feature]),
               "raises": [say([int(t)]) for t in e["top_tokens"][feature]],
               "lowers": [say([int(t)]) for t in e["bottom_tokens"][feature]], "places": []}
        acts = np.asarray(e["activations"][feature])
        seqs, positions = np.asarray(e["seq_ids"][feature]), np.asarray(e["positions"][feature])
        seen = set()
        for k in np.argsort(-acts):
            if acts[k] <= 0 or len(out["places"]) >= places:
                break
            s, p = int(seqs[k]), int(positions[k])
            if s in seen:
                continue
            seen.add(s)
            row = e["tokens"][s]
            out["places"].append({"activity": float(acts[k]), "before": say([int(t) for t in row[max(0, p - before):p]]),
                                  "at": say([int(row[p])]), "after": say([int(t) for t in row[p + 1:p + 1 + after]])})
        return out


def line(description):
    """One feature's description on a few lines of text."""
    d = description
    if "note" in d:
        return f"feature {d['feature']}: {d['note']}"
    flat = lambda s: s.replace("\n", "⏎") if isinstance(s, str) else str(s)
    text = [f"feature {d['feature']} · fires on {d['frequency']:.4%} of tokens · raises {[flat(t) for t in d['raises'][:8]]} · "
            f"lowers {[flat(t) for t in d['lowers'][:4]]}"]
    for p in d["places"]:
        text.append(f"    {p['activity']:8.1f}  …{flat(p['before'])[-90:]}«{flat(p['at'])}»{flat(p['after'])[:40]}…")
    return "\n".join(text)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("folder", help="a dictionary folder holding params.safetensors (and config.json, examples.safetensors)")
    p.add_argument("--features", type=int, nargs="*", default=[])
    p.add_argument("--tokenizer", help="a Hugging Face model id or path whose tokenizer decodes the examples (needs transformers)")
    p.add_argument("--summary", action="store_true")
    a = p.parse_args()
    if np is None:
        raise SystemExit("NumPy is needed to read a dictionary")
    d = Dictionary(a.folder)
    decode = None
    if a.tokenizer:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        from transformers import AutoTokenizer
        decode = AutoTokenizer.from_pretrained(a.tokenizer).decode
    if a.summary or not a.features:
        freq = np.asarray(d.examples["feature_frequencies"]) if d.examples else None
        print(json.dumps({"folder": a.folder, "width": d.width, "features": d.features, "config": d.config,
                          "threshold_median": float(np.median(d.threshold)),
                          "decoder_norm_median": float(np.median(np.linalg.norm(d.w_dec[:2048], axis=1))),
                          "never_fired_in_examples": int((freq == 0).sum()) if freq is not None else None,
                          "frequency_median": float(np.median(freq)) if freq is not None else None}, indent=1))
    for f in a.features:
        print(line(d.describe(f, decode)))


if __name__ == "__main__":
    main()
