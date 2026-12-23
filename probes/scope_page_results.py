"""Check and count private dialogue study receipts without opening a model.

python -m probes.scope_page_results DIRECTORY QWEN_TOKENIZER_JSON GEMMA_TOKENIZER_JSON
The directory layout is documented in analyses/2026-12-22-page-dialogue.md.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

import numpy as np

from probes.scope_listener import CAP, IMAGES, SEEDS, frame, notes, prefix
from probes.scope_page_forks import ARMS, LIMIT, withhold
from probes.scope_page_replay import inputs


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_draw(r, tokens, name, decode, cap):
    if (r["prefix"] != tokens or r["cap"] != cap or len(r["tokens"]) > cap
            or any(t in frame(name)[-1] for t in r["tokens"])
            or (r["stop"] is None) != (len(r["tokens"]) == cap)
            or (r["stop"] is not None and r["stop"] not in frame(name)[-1])
            or r["text"] != decode(r["tokens"])):
        raise ValueError("Unexpected prompt, text or terminal event")


def listener(folder, scenes, name, encode, decode):
    report, model = {}, None
    for scene, word in IMAGES.items():
        text = scenes[scene]
        for seed in SEEDS:
            for arm, note in notes(word).items():
                r = load(folder / f"{scene}-{seed}-{arm}.json")
                if model is None:
                    model = r["model"]
                if (r["model"] != model or r["note"] != note or r["seed"] != seed or
                        r["arm"] != arm or r["scene"] != scene or
                        r["source"] != hashlib.sha256(text.encode()).hexdigest()):
                    raise ValueError("Unexpected scene, seed or note")
                check_draw(r, prefix(name, encode, text, note), name, decode, CAP)
                d = report.setdefault(arm, dict(n=0, early=0, any=0, silent=0, capped=0))
                target = re.compile(rf"\b{re.escape(word)}s?\b", re.I)
                d["n"] += 1
                d["early"] += int(bool(target.search(decode(r["tokens"][:64]))))
                d["any"] += int(bool(target.search(r["text"])))
                d["silent"] += int(not r["tokens"])
                d["capped"] += int(r["stop"] is None)
    return report


def divergence(a, b):
    """First different draw, one-based. A sampled stop is also a draw."""
    def sequence(row):
        return row["tokens"] + ([] if row["stop"] is None else [row["stop"]])
    return next((i for i, (x, y) in enumerate(zip(sequence(a), sequence(b)), 1) if x != y), None)


def continuations(folder, history, encode, decode, model):
    turns = list(inputs(history, encode, "Qwen"))
    report = []
    for after in (4, 7):
        _, ids, note, _ = turns[after]
        for seed in SEEDS:
            responses = []
            for arm in ARMS:
                r = load(folder / f"{after}-{seed}-{arm}.json")
                if (r["model"] != model or r["seed"] != seed or r["arm"] != arm or
                        r["after"] != after or r["pages"] != list(range(1, after))):
                    raise ValueError("Unexpected continuation")
                check_draw(r, withhold(ids, note), "Qwen", decode, LIMIT)
                responses.append(r)
            base, pooled, routed, rotated = responses
            report.append(dict(after=after, seed=seed,
                               base_vs_pooled=divergence(base, pooled),
                               pooled_vs_routed=divergence(pooled, routed),
                               pooled_vs_rotated=divergence(pooled, rotated),
                               capped=sum(r["stop"] is None for r in responses),
                               silent=sum(not r["tokens"] for r in responses),
                               thanked=sum(r["text"].startswith("Thank you for sharing this.")
                                           for r in responses)))
    return report


def memory(replay, history, encode):
    if replay["arms"] != ["pooled", "routed", "rotated"]:
        raise ValueError("Unexpected arms")
    all_rows, controlled = [], []
    for turn, (n, ids, _, tokens) in zip(replay["turns"], inputs(history, encode, "Qwen"), strict=True):
        if (turn["writer"] != n or turn["prefix_size"] != len(ids)
                or turn["prefix_hash"] != hashlib.sha256(np.array(ids, "<u4").tobytes()).hexdigest()
                or any(i >= n-1 for i in turn["pages"])):
            raise ValueError("Unexpected replay prefix or page")
        for r in turn["checks"]:
            k = r["position"]
            if (r["target"] != tokens[k] or r["visible"] != (tokens[k] in ids + tokens[:k])
                    or len(r["weights"]) != len(turn["pages"])
                    or abs(sum(r["weights"])-1.) > 1e-5 or r["stop_error"] > 1e-10):
                raise ValueError("Unexpected target, weight or stop probability")
            all_rows.append(r)
            if len(turn["pages"]) > 1:
                controlled.append(r)

    def summarize(rows):
        result = {"n": len(rows)}
        if rows:
            for key in ("log_gain", "tv"):
                result[key] = np.mean([r[key] for r in rows], axis=0).tolist()
            result["max_stop_error"] = max(r["stop_error"] for r in rows)
        return result

    out = dict(all=summarize(all_rows), multiple=summarize(controlled))
    for speaker in ("writer", "note"):
        earlier = [r for r in controlled if not r["visible"] and r["first"] and r["first"][0] == speaker]
        out[speaker] = summarize(earlier)
        out[speaker + "_trained"] = summarize([r for r in earlier if r["trained"]])
    return out


def source_scores(experiment):
    result = {}
    for tr in ("balanced", "reverse_order"):
        for point, name in enumerate(("before", "after")):
            rows = [r for r in experiment["tests"] if r["point"] == point and r["training"] == tr]
            keys = {(r["pair"], r["timing"], r["slot"]) for r in rows}
            if len(rows) != 48 or len(keys) != len(rows):
                raise ValueError("Incomplete source comparison")
            result[tr + "_" + name] = dict(n=len(rows), correct=sum(r["credit"] for r in rows),
                                            first_slot=sum(r["credit"] for r in rows if r["slot"] == 0))
    return result


def results(folder, qwen, gemma):
    from tokenizers import Tokenizer
    history = load(folder / "history.json")
    scenes = load(folder / "scenes.json")
    for n in IMAGES:
        if scenes[n] != history["pages"][int(n)-1]["text"]:
            raise ValueError("Scene does not match original writing")
    report = {}
    for path, name, subdir in [(gemma, "Gemma", "gemma"), (qwen, "Qwen", "comparison")]:
        tokenizer = Tokenizer.from_file(str(path))

        def encode(s):
            return tokenizer.encode(s, add_special_tokens=False).ids

        def decode(ids):
            return tokenizer.decode(ids, skip_special_tokens=False)
        report[name] = listener(folder / subdir, scenes, name, encode, decode)
        if name == "Qwen":
            replay = load(folder / "replay2.json")
            report["forks"] = continuations(folder / "forks", history, encode, decode, replay["model"])
            report["memory"] = memory(replay, history, encode)
    report["swap"] = source_scores(load(folder / "swap.json"))
    roles = load(folder / "role.json")
    for name in ("two_ids", "full_frames"):
        report[name] = source_scores(roles[name])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "qwen", "gemma"):
        parser.add_argument(name, type=Path)
    print(json.dumps(results(**vars(parser.parse_args())), indent=2, allow_nan=False))
