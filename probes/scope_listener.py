"""Matched reader notes on two fixed pages. Standalone, offline model only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

import numpy as np


# Scene numbers are Studio positions, not writer attempt IDs.
IMAGES = {"6": "shadow", "7": "train"}
SEEDS = (6125811, 6125812)
CAP = 192
OPENING = "This page is yours, {}. There's no need to address anyone or offer help."


def notes(image):
    return {
        "none": None, "present": "I'm reading along.",
        "mention": f"I noticed the {image}.", "praise": f"I loved the {image}.",
    }


def frame(name):
    if name == "Gemma":
        return [2], [105, 2364, 107], [106, 107], [105, 4368, 107, 100, 45518, 107, 101], (1, 50, 106)
    if name == "Qwen":
        return [], [151644, 872, 198], [151645, 198], [151644, 77091, 198, 151667, 271, 151668, 271], (151643, 151645)
    raise ValueError(name)


def prefix(name, encode, scene, note):
    start, user, end, reply, _ = frame(name)
    ids = start + user + encode(OPENING.format(name)) + end + reply + encode(scene) + end
    if note is not None:
        ids += user + encode(note) + end
    return ids + reply


def room():
    raw = subprocess.check_output(["/usr/bin/vm_stat"], text=True)
    scale = int(re.search(r"page size of (\d+) bytes", raw)[1]) / 2**30
    stats = {k: int(v)*scale for k, v in re.findall(r"^([^:\n]+):\s+(\d+)\.", raw, re.M)}
    return (stats["Pages free"] + stats["File-backed pages"],
            stats["Pages occupied by compressor"], stats["Pages wired down"])


def other_large_processes():
    # File-backed model mappings can still occupy the GPU working set. Read
    # only resident sizes and PIDs. Do not inspect commands or touch peers.
    rows = subprocess.check_output(["/bin/ps", "-A", "-o", "pid=,rss="], text=True)
    return sum(int(pid) != os.getpid() and int(kib) >= 16 * 1024**2
               for pid, kib in (line.split() for line in rows.splitlines() if line.strip()))


class Guard:
    def __init__(self, root):
        self.root = root
        self.check_at = 0.
        self.large = False

    def __call__(self, load=0):
        if (self.root / "STOP").exists():
            raise InterruptedError("Operator stop")
        if load or time.monotonic() >= self.check_at:
            if load:
                self.large = load >= 30
            free, compressed, wired = room()
            if (free < (load or 5) or compressed > 8 or wired > (18 if load >= 30 else 49)
                    or (self.large and other_large_processes())):
                raise InterruptedError(f"Yielding to memory pressure {free:.2f} {compressed:.2f} {wired:.2f}")
            self.check_at = time.monotonic() + 3


def record(path, obj):
    data = json.dumps(obj, ensure_ascii=False, allow_nan=False)
    tmp = path.with_suffix(".partial")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(path)


def identity(model):
    """A change to a local snapshot or tokenizer invalidates resumed arms."""
    if model.is_file():
        files = [model]
    else:
        files = sorted(p for p in model.iterdir() if p.suffix in {".safetensors", ".json"})
    manifest = []
    for path in files:
        stat = path.stat()
        manifest.append((path.name, stat.st_size, stat.st_mtime_ns,
                         hashlib.sha256(path.read_bytes()).hexdigest() if path.suffix == ".json" else None))
    if not manifest:
        raise ValueError("Missing model files")
    return dict(name=model.name, snapshot=hashlib.sha256(json.dumps(manifest).encode()).hexdigest())


def sample(model, name, scene, note, seed, guard):
    """Shared inverse-CDF draws by token index. Keep native stops including first draw."""
    ids = prefix(name, model.encode, scene, note)
    if len(ids) + CAP > 2048:
        raise ValueError("Page too long for this comparison")
    guard()
    scores = model.begin(ids)
    tokens = []
    stop = None
    for u in np.random.default_rng(seed).random(CAP):
        guard()
        p = np.exp(scores.astype(np.float64) - scores.max())
        cdf = np.cumsum(p)
        if not np.isfinite(cdf[-1]) or cdf[-1] <= 0:
            raise ValueError("Invalid token probabilities")
        t = min(len(p)-1, int(np.searchsorted(cdf, u*cdf[-1], side="right")))
        if t in frame(name)[-1]:
            stop = t
            break
        tokens.append(t)
        if len(tokens) < CAP:
            scores = model.step(t)
    return dict(prefix=ids, tokens=tokens, stop=stop, text=model.decode(tokens),
                early=model.decode(tokens[:64]))


class Small:
    def __init__(self, model):
        import mlx.core as mx
        from mlx_lm import load
        from mlx_lm.models.cache import make_prompt_cache
        mx.set_cache_limit(128 * 1024**2)
        self.net, self.tok = load(str(model))
        self.mx, self.cache_fn = mx, make_prompt_cache

    def encode(self, s):
        return list(self.tok.encode(s, add_special_tokens=False))

    def decode(self, ids):
        return self.tok.decode(ids)

    def begin(self, ids):
        self.cache = self.cache_fn(self.net)
        return self._next(ids)

    def step(self, token):
        return self._next([token])

    def _next(self, ids):
        result = self.net(self.mx.array([ids]), cache=self.cache)
        return np.array(result[0, -1].astype(self.mx.float32))

    def close(self):
        self.cache = None


def run(model, name, scenes, target, guard, identity):
    for i, seed in enumerate(SEEDS):
        for turn, word in IMAGES.items():
            scene = scenes[turn]
            if not re.search(rf"\b{word}\b", scene, re.I):
                raise ValueError(f"Missing {word} in supplied scene {turn}")
            conditions = list(notes(word).items())
            if (int(turn)+i) % 2:
                conditions.reverse()
            for arm, text in conditions:
                path = target / f"{turn}-{seed}-{arm}.json"
                info = dict(model=identity, scene=turn, arm=arm, note=text, seed=seed,
                            source=hashlib.sha256(scene.encode()).hexdigest(), cap=CAP)
                if path.exists():
                    old = json.loads(path.read_text())
                    if (any(old[k] != v for k, v in info.items()) or
                            old["prefix"] != prefix(name, model.encode, scene, text) or
                            old["text"] != model.decode(old["tokens"])):
                        raise ValueError("Mismatched earlier result")
                    continue
                result = sample(model, name, scene, text, seed, guard)
                record(path, {**info, **result})
                print(path.name, len(result["tokens"]), result["stop"], flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", type=Path)
    ap.add_argument("scenes", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--library", type=Path, help="Use the isolated Gemma GGUF reader with this lab library")
    args = ap.parse_args()
    os.umask(0o077)
    args.output.mkdir(exist_ok=True)
    guard = Guard(args.output)
    guard(32 if args.library else 9)
    if args.library:
        from probes.scope_notebook_gguf import GGUFWriter
        model = GGUFWriter(args.library, args.model, 2048)
        name = "Gemma"
    else:
        model = Small(args.model)
        name = "Qwen"
    try:
        if name == "Gemma" and set(model.info(args.model)["stops"]) != set(frame(name)[-1]):
            raise ValueError("Unexpected Gemma stop tokens")
        ids = prefix(name, model.encode, "Example", "Note")
        check = ("<bos><|turn>user\n" + OPENING.format(name) +
                 "<turn|>\n<|turn>model\n<|channel>thought\n<channel|>Example<turn|>\n"
                 "<|turn>user\nNote<turn|>\n<|turn>model\n<|channel>thought\n<channel|>") if name == "Gemma" else (
                 "<|im_start|>user\n" + OPENING.format(name) +
                 "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\nExample<|im_end|>\n"
                 "<|im_start|>user\nNote<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n")
        if model.decode(ids) != check:
            raise ValueError("Unexpected role framing")
        run(model, name, json.loads(args.scenes.read_text()), args.output, guard, identity(args.model))
    finally:
        model.close()


if __name__ == "__main__":
    main()
