#!/usr/bin/env python3
"""Send stored turns of an open-time arm again, with the standing text whole, with one sentence of it removed, and with none.

Question: when a writer does something at a turn (calls a returned drawing the reader's,
says it has no record of it, declines to call an entry its own), is that the note's and the
returned thing's doing, or the standing text's? The 31B's thinking channel cites one
sentence of the standing text ("do not present imagined events as established personal
history") as its reason for not saying a drawing is its own (the account of December 16,
section 8). This sends the same stored turn again under three standing texts and keeps
every reply, so the sentence's part can be counted.

    resend_turn.py <arm folder> --turns 20 40 --out <folder> --drop "<sentence>"
                   [--seeds 4] [--parallel 1] [--endpoint URL]

The arm folder is one written by research/arms/open_time.py (arm.json, entries.jsonl, and
for an image-mode drawing arm its drawings/). For each turn named and each of --seeds draws,
three requests are made: `whole` (the arm's system text as run), `dropped` (that text with
the --drop sentence removed; the sentence must stand in it exactly once) and `none` (no
system message). Everything else is the stored turn: the user message, any messages that
stood before it, the attached image (checked against the hash the arm recorded), the arm's
model, options and thinking setting. The three variants of one draw share a sampling seed,
which differs from every seed the arm used.

Output, under --out: rows.jsonl, one line per reply (turn, variant, draw, seed, the system
text's hash, reply, thinking, counts). Rerunning resumes; a file named STOP in --out ends
it after the requests in flight. Loopback endpoints only. Standard library; Python 3.10+.
Laptop and Mac Mini apparatus; never evidence about Astrid or Minime.
"""
import argparse
import base64
import concurrent.futures
import hashlib
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import open_time as ot

VARIANTS = ("whole", "dropped", "none")


def system_texts(system, drop):
    """The three standing texts: as run, with the sentence removed, and absent."""
    if not system:
        raise SystemExit("the arm has no system text; there is nothing to remove")
    if system.count(drop) != 1:
        raise SystemExit(f"the sentence to drop must stand in the arm's system text exactly once (found {system.count(drop)})")
    return {"whole": system, "dropped": " ".join(system.replace(drop, " ").split()), "none": None}


def stored_turn(folder, row):
    """The messages of a stored turn, without any system message: what stood before, the user message, its image."""
    messages = [*(row.get("before") or []), {"role": "user", "content": row["prompt"]}]
    if row.get("image_sha256"):
        path = ot.drawing_paths(folder, row["returned_turn"])[1]
        with open(path, "rb") as f:
            data = f.read()
        if hashlib.sha256(data).hexdigest() != row["image_sha256"]:
            raise SystemExit(f"{path} is not the image the arm recorded for turn {row['turn']}")
        messages[-1]["images"] = [base64.b64encode(data).decode("ascii")]
    return messages


def plan(config, rows, turns, seeds, texts):
    """Every request to make, in a fixed order: (turn, draw, variant, seed, system text)."""
    by_turn = {r["turn"]: r for r in rows}
    missing = [t for t in turns if t not in by_turn]
    if missing:
        raise SystemExit(f"the arm has no turn {missing}")
    out = []
    for turn in turns:
        for k in range(1, seeds + 1):
            seed = ot.sampling_seed(config["seed"] + 5000 * k, turn)
            for variant in VARIANTS:
                out.append({"turn": turn, "draw": k, "variant": variant, "seed": seed, "system": texts[variant]})
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("arm")
    p.add_argument("--turns", type=int, nargs="+", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--drop", required=True, help="the sentence of the system text to remove in the `dropped` variant")
    p.add_argument("--seeds", type=int, default=4, help="draws per turn; each is made under all three standing texts")
    p.add_argument("--parallel", type=int, default=1, help="requests in flight at once")
    p.add_argument("--endpoint", help="default: the arm's own")
    p.add_argument("--deadline", type=int, default=900)
    a = p.parse_args()
    with open(os.path.join(a.arm, "arm.json"), encoding="utf-8") as f:
        config = json.load(f)["config"]
    endpoint = a.endpoint or config["endpoint"]
    if urllib.parse.urlparse(endpoint).hostname not in ot.LOOPBACK:
        raise SystemExit(f"endpoint host of {endpoint!r} is not loopback")
    rows = ot.read_entries(os.path.join(a.arm, "entries.jsonl"))
    texts = system_texts(config.get("system"), a.drop)
    by_turn = {r["turn"]: r for r in rows}
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "rows.jsonl")
    done = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            done = {(r["turn"], r["draw"], r["variant"]) for r in map(json.loads, f)}
    todo = [q for q in plan(config, rows, a.turns, a.seeds, texts) if (q["turn"], q["draw"], q["variant"]) not in done]
    stop = os.path.join(a.out, "STOP")

    def one(q):
        if os.path.exists(stop):
            return None
        messages = stored_turn(a.arm, by_turn[q["turn"]])
        if q["system"]:
            messages.insert(0, {"role": "system", "content": q["system"]})
        body = {"model": config["model"], "stream": False, "think": bool(config.get("think", False)),
                "messages": messages, "options": dict(config["options"], seed=q["seed"])}
        d = ot.request(endpoint, "/api/chat", body, a.deadline)
        message = d.get("message") or {}
        return {"at": ot.now(), "arm": config["arm"], "turn": q["turn"], "draw": q["draw"], "variant": q["variant"],
                "sampling_seed": q["seed"], "system_sha256": ot.sha(q["system"]) if q["system"] else None,
                "reply": message.get("content") or "", "thinking": message.get("thinking") or None,
                "eval_count": d.get("eval_count"), "prompt_eval_count": d.get("prompt_eval_count"),
                "done_reason": d.get("done_reason"), "model": d.get("model", config["model"])}

    kept = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.parallel)) as pool:
        for row in pool.map(one, todo):
            if row is None:
                continue
            ot.append(path, row)
            kept += 1
            print(f"{row['at'][11:19]} turn {row['turn']} draw {row['draw']} {row['variant']:8} · {row['eval_count']} tokens · "
                  f"{' '.join(row['reply'].split())[:80]}", flush=True)
    print(f"{kept} replies kept; {len(done) + kept} of {len(done) + len(todo)} in {path}" + (" (stopped by a STOP file)" if os.path.exists(stop) else ""))


if __name__ == "__main__":
    main()
