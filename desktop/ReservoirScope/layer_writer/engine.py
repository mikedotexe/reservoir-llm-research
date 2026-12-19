"""Protocol-independent layer-writer engine with an injectable backend for MLX-free unit tests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from threading import Event
import time

import numpy as np

from . import (
    DEADLINE_SECONDS,
    DEFAULT_PUSH_LAYER,
    DEFAULT_READ_LAYER,
    MAX_TOKENS,
    MODEL_ID,
    PROTOCOL_VERSION,
    SENSORY_DIM,
)


class WorkerError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_hash(value) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return sha256_bytes(encoded)


def unit_vector(vec: np.ndarray) -> np.ndarray:
    arr = np.asarray(vec, dtype=np.float64)
    norm = float(np.linalg.norm(arr))
    return arr / norm if norm > 1e-12 else np.zeros_like(arr)


def checked_path(value, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 4096:
        raise WorkerError("invalid_request", f"{field} must be a nonempty path string")
    return value


def load_grounding_bundle(centres_path: str, ground_path: str | None = None) -> dict:
    """Load centres (mu_25, mu_34, nu_25) and optional ground.npz (either combined in one .npz
    or passed as centresPath + groundPath)."""
    cp = Path(centres_path)
    if not cp.is_file():
        raise WorkerError("missing_grounding", f"centres file does not exist: {centres_path}")
    with np.load(cp) as z:
        for req in ("mu_25", "mu_34", "nu_25"):
            if req not in z.files:
                raise WorkerError("invalid_grounding", f"centres file lacks {req}")
        mu25 = np.asarray(z["mu_25"], dtype=np.float64)
        mu34 = np.asarray(z["mu_34"], dtype=np.float64)
        nu25 = float(z["nu_25"])
        extra = {k: (np.asarray(z[k]) if z[k].ndim else float(z[k])) for k in z.files if k not in ("mu_25", "mu_34", "nu_25")}

    if mu25.ndim != 1 or mu25.size == 0 or mu34.shape != mu25.shape:
        raise WorkerError("invalid_grounding", "mu_25 and mu_34 must be 1D vectors of identical nonzero width")
    if not (np.all(np.isfinite(mu25)) and np.all(np.isfinite(mu34)) and np.isfinite(nu25) and nu25 > 0.0):
        raise WorkerError("invalid_grounding", "grounding parameters must be finite with nu_25 > 0")

    ground_sha = None
    if ground_path is not None:
        gp = Path(ground_path)
        if not gp.is_file():
            raise WorkerError("missing_grounding", f"ground file does not exist: {ground_path}")
        ground_sha = sha256_file(gp)
        with np.load(gp) as gz:
            for k in gz.files:
                extra[k] = np.asarray(gz[k]) if gz[k].ndim else float(gz[k])

    return {
        "width": int(mu25.size),
        "mu25": mu25,
        "mu34": mu34,
        "nu25": nu25,
        "ground": extra,
        "centresSha256": sha256_file(cp),
        "groundSha256": ground_sha,
    }


class MLXLayerBackend:
    """Production MLX backend delegating to research/arms/native_memory.py (`load_model`, `write`,
    `read_ids`, `inputs`, `signals`). Imported lazily so non-MLX hosts can import and test."""

    def __init__(self, model_path: str, grounding: dict, read_layer: int = DEFAULT_READ_LAYER):
        import sys

        repo_root = Path(__file__).resolve().parents[3]
        arms_dir = repo_root / "research" / "arms"
        if str(arms_dir) not in sys.path:
            sys.path.insert(0, str(arms_dir))
        import native_memory as NM

        self.NM = NM
        self.model_path = model_path
        self.grounding = grounding
        if "pcs" in grounding["ground"]:
            pcs = grounding["ground"]["pcs"]
            band_u = int(grounding["ground"].get("band_units", 32))
            NM.set_dimensions(int(pcs.shape[0]), band_u)
        self.env = NM.load_model(model_path, read_layer)

    def write_and_read(
        self,
        messages: list[dict],
        max_tokens: int,
        seed: int,
        temperature: float,
        push_layer: int,
        push_vec: np.ndarray | None,
        read_layer: int,
        cancel: Event,
    ) -> dict:
        if cancel.is_set():
            raise WorkerError("cancelled", "write cancelled before token generation")
        NM = self.NM
        ids = NM.render(self.env, messages)
        lean = None if push_vec is None else np.asarray(push_vec, dtype=np.float32)
        res = NM.write(
            self.env,
            ids,
            max_tokens,
            seed,
            lean=lean,
            temperature=temperature,
            lean_layer=push_layer,
        )
        if cancel.is_set():
            raise WorkerError("cancelled", "write cancelled during generation")
        kept = NM.kept_text(res)
        body_ids = list(self.env.tokenizer.encode(kept, add_special_tokens=False)) or list(res["ids"])
        got = NM.read_ids(self.env, body_ids, [push_layer, read_layer])
        mean25 = np.asarray(got[push_layer].mean(axis=0), dtype=np.float64)
        mean34 = np.asarray(got[read_layer].mean(axis=0), dtype=np.float64)
        g = self.grounding["ground"]
        if len(res["states"]) > 0 and "pcs" in g:
            trace = np.asarray(NM.inputs(g, res["states"], res["hesitation"], res["surprise"]), dtype=np.float64)
        else:
            trace = np.zeros((max(1, int(res["tokens"])), SENSORY_DIM), dtype=np.float64)
        sig = NM.signals(res)
        return {
            "promptTokenCount": len(ids),
            "text": res["text"].strip(),
            "keptText": kept,
            "tokens": int(res["tokens"]),
            "ended": bool(res["ended"]),
            "mean25": mean25,
            "mean34": mean34,
            "trace": trace,
            "signals": sig,
        }

    def read_clean(self, text: str, push_layer: int, read_layer: int, cancel: Event) -> dict:
        if cancel.is_set():
            raise WorkerError("cancelled", "read cancelled")
        NM = self.NM
        ids = list(self.env.tokenizer.encode(text, add_special_tokens=False))
        if not ids:
            raise WorkerError("invalid_request", "text encoded to zero tokens")
        got = NM.read_ids(self.env, ids, [push_layer, read_layer])
        return {
            "tokens": len(ids),
            "mean25": np.asarray(got[push_layer].mean(axis=0), dtype=np.float64),
            "mean34": np.asarray(got[read_layer].mean(axis=0), dtype=np.float64),
        }

    def close(self) -> None:
        self.env = None


def validate_messages(messages) -> list[dict]:
    if not isinstance(messages, list) or not (1 <= len(messages) <= 32):
        raise WorkerError("invalid_request", "messages must be a list of 1..32 chat turns")
    out = []
    for m in messages:
        if not isinstance(m, dict):
            raise WorkerError("invalid_request", "each message must be an object")
        role = m.get("role")
        content = m.get("content")
        if role not in ("system", "user", "assistant"):
            raise WorkerError("invalid_request", "message role must be system, user, or assistant")
        if not isinstance(content, str) or not content.strip() or len(content) > 262144:
            raise WorkerError("invalid_request", "message content must be nonempty text up to 262144 chars")
        out.append({"role": role, "content": content})
    return out


class LayerWriterEngine:
    def __init__(self, backend_factory=MLXLayerBackend, clock=time.monotonic):
        self.backend_factory = backend_factory
        self.clock = clock
        self.backend = None
        self.grounding = None
        self.model_path = None
        self.push_layer = DEFAULT_PUSH_LAYER
        self.read_layer = DEFAULT_READ_LAYER

    def inspect(self, request: dict) -> dict:
        res = {
            "protocolVersion": PROTOCOL_VERSION,
            "modelId": MODEL_ID,
            "pushLayer": self.push_layer,
            "readLayer": self.read_layer,
            "sensoryDim": SENSORY_DIM,
            "initialized": self.backend is not None,
            "loadedModelPath": self.model_path,
            "hiddenWidth": self.grounding["width"] if self.grounding else None,
        }
        if request.get("centresPath"):
            g = load_grounding_bundle(request["centresPath"], request.get("groundPath"))
            res["grounding"] = {
                "width": g["width"],
                "nu25": g["nu25"],
                "centresSha256": g["centresSha256"],
                "groundSha256": g["groundSha256"],
            }
        return res

    def initialize(self, request: dict, cancel: Event) -> dict:
        if self.backend is not None:
            raise WorkerError("already_initialized", "start a new worker to initialize another model")
        model_path = checked_path(request.get("modelPath"), "modelPath")
        centres_path = checked_path(request.get("centresPath"), "centresPath")
        ground_path = request.get("groundPath")
        if ground_path is not None:
            ground_path = checked_path(ground_path, "groundPath")
        push_layer = request.get("pushLayer", DEFAULT_PUSH_LAYER)
        read_layer = request.get("readLayer", DEFAULT_READ_LAYER)
        if type(push_layer) is not int or type(read_layer) is not int or not (1 <= push_layer < read_layer <= 128):
            raise WorkerError("invalid_request", "pushLayer and readLayer must be integers with 1 <= pushLayer < readLayer <= 128")
        grounding = load_grounding_bundle(centres_path, ground_path)
        if cancel.is_set():
            raise WorkerError("cancelled", "initialization cancelled before model load")
        self.backend = self.backend_factory(model_path, grounding, read_layer)
        self.grounding = grounding
        self.model_path = model_path
        self.push_layer = push_layer
        self.read_layer = read_layer
        return {
            "modelPath": model_path,
            "pushLayer": push_layer,
            "readLayer": read_layer,
            "hiddenWidth": grounding["width"],
            "nu25": grounding["nu25"],
            "centresSha256": grounding["centresSha256"],
            "groundSha256": grounding["groundSha256"],
        }

    def _require_ready(self) -> None:
        if self.backend is None or self.grounding is None:
            raise WorkerError("not_initialized", "initialize the layer writer before write or read")

    def write(self, request: dict, cancel: Event) -> dict:
        self._require_ready()
        messages = validate_messages(request.get("messages"))
        max_tokens = request.get("maxTokens", 1024)
        if type(max_tokens) is not int or not (1 <= max_tokens <= MAX_TOKENS):
            raise WorkerError("invalid_request", f"maxTokens must be an integer in 1..{MAX_TOKENS}")
        seed = request.get("seed", 0)
        if type(seed) is not int or not (0 <= seed < 2**32):
            raise WorkerError("invalid_request", "seed must be an unsigned 32-bit integer")
        temperature = request.get("temperature", 0.7)
        if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or not (0.0 <= float(temperature) <= 2.0):
            raise WorkerError("invalid_request", "temperature must lie in [0, 2]")

        width = self.grounding["width"]
        push_spec = request.get("push")
        push_layer = self.push_layer
        push_vec = None
        applied_scale = 0.0
        if push_spec is not None:
            if not isinstance(push_spec, dict):
                raise WorkerError("invalid_request", "push must be an object or null")
            extra = set(push_spec) - {"layer", "vector", "scale"}
            if extra:
                raise WorkerError("invalid_request", "unexpected push fields: " + ", ".join(sorted(extra)))
            push_layer = push_spec.get("layer", self.push_layer)
            if type(push_layer) is not int or push_layer != self.push_layer:
                raise WorkerError("invalid_request", f"push.layer must match initialized pushLayer ({self.push_layer})")
            raw_vec = push_spec.get("vector")
            if not isinstance(raw_vec, list) or len(raw_vec) != width:
                raise WorkerError("invalid_request", f"push.vector must have length {width}")
            arr = np.asarray(raw_vec, dtype=np.float64)
            if not np.all(np.isfinite(arr)):
                raise WorkerError("invalid_request", "push.vector must contain finite numbers")
            scale = push_spec.get("scale", 1.0)
            if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not np.isfinite(float(scale)) or float(scale) < 0.0:
                raise WorkerError("invalid_request", "push.scale must be a non-negative finite number")
            applied_scale = float(scale)
            if applied_scale > 0.0 and float(np.linalg.norm(arr)) > 0.0:
                push_vec = arr * applied_scale

        t0 = self.clock()
        out = self.backend.write_and_read(
            messages=messages,
            max_tokens=max_tokens,
            seed=seed % (2**31),
            temperature=float(temperature),
            push_layer=push_layer,
            push_vec=push_vec,
            read_layer=self.read_layer,
            cancel=cancel,
        )
        elapsed = self.clock() - t0
        if elapsed >= DEADLINE_SECONDS:
            raise WorkerError("deadline", "layer writer exceeded deadline")

        d25 = unit_vector(out["mean25"] - self.grounding["mu25"])
        d34 = unit_vector(out["mean34"] - self.grounding["mu34"])
        trace = np.asarray(out["trace"], dtype=np.float64)
        if trace.ndim != 2 or trace.shape[1] != SENSORY_DIM or not np.all(np.isfinite(trace)):
            raise WorkerError("operation_failed", f"backend trace must be finite 2D array with {SENSORY_DIM} columns")

        return {
            "text": out["text"],
            "keptText": out["keptText"],
            "tokens": out["tokens"],
            "promptTokens": out["promptTokenCount"],
            "ended": out["ended"],
            "stopReason": "stop" if out["ended"] else "length",
            "d25": np.round(d25, 8).tolist(),
            "d34": np.round(d34, 8).tolist(),
            "trace": np.round(trace, 6).tolist(),
            "signals": out["signals"],
            "receipt": {
                "pushApplied": push_vec is not None,
                "pushLayer": push_layer,
                "readLayer": self.read_layer,
                "pushL2": round(float(np.linalg.norm(push_vec)), 6) if push_vec is not None else 0.0,
                "pushScale": applied_scale,
                "centresSha256": self.grounding["centresSha256"],
                "d25Sha256": canonical_hash(np.round(d25, 8).tolist()),
                "elapsedSeconds": round(elapsed, 4),
            },
        }

    def read(self, request: dict, cancel: Event) -> dict:
        self._require_ready()
        text = request.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > 262144:
            raise WorkerError("invalid_request", "text must be nonempty string up to 262144 chars")
        out = self.backend.read_clean(text, self.push_layer, self.read_layer, cancel)
        d25 = unit_vector(out["mean25"] - self.grounding["mu25"])
        d34 = unit_vector(out["mean34"] - self.grounding["mu34"])
        return {
            "tokens": out["tokens"],
            "d25": np.round(d25, 8).tolist(),
            "d34": np.round(d34, 8).tolist(),
            "pushLayer": self.push_layer,
            "readLayer": self.read_layer,
        }

    def dispatch(self, request: dict, cancel: Event) -> dict:
        cmd = request["command"]
        if cmd == "inspect":
            return self.inspect(request)
        if cmd == "initialize":
            return self.initialize(request, cancel)
        if cmd == "write":
            return self.write(request, cancel)
        if cmd == "read":
            return self.read(request, cancel)
        raise WorkerError("unknown_command", f"unsupported command: {cmd}")
