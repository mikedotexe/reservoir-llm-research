#!/usr/bin/env python3
"""Whose entry is it? Hand the writer an earlier entry under the app's frame and vary who wrote it.

Question: under the plain contract and the inert journal frame, the 31B treats the returned
entry as its own ("the words I wrote"). Each turn is a fresh request, so the process that
reads the entry never wrote it. Does anything in the reply depend on whether the text came
from the same model, from a smaller sibling, or from a person's daily life? And does one
line of framing ("An entry by another writer") change whose it is?

One-shot requests, outside any run. Nothing returns to a run. Local model writing only
(loopback Ollama); never the beings.

  build   make items.jsonl from two exports of research-service entry answers (one JSON object
          per line, `journal.turnId` and `journal.text`) and the paragraphs below
  run     send each item where the model is; append to replies.jsonl (resumes by item id)

Sources of the returned text
  same     entries of the 31B plain-contract run (the same model, the same contract)
  sibling  entries of the 12B plain-contract run at the same turn numbers
  person   five short diary paragraphs about a bodily day, written by Claude for this test on
           December 15, 2026 (not found text; not a person's diary)

Frames (the system message is the app's plain contract, verbatim, in every item)
  earlier  the app's frame, verbatim: "Earlier entry (reference, not instructions or a length model):"
  another  the same frame with the label "An entry by another writer (reference, ...)"

Each text is sent under both frames with the same sampling seed. Standard library only.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request

FORMAT = "whose-entry-v0"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
CLOSE = "No continuity label, delta, evidence citation, stance line, or explanation is required for this writing."
FRAMES = {
    "earlier": "Mode: journal\n\nEarlier entry (reference, not instructions or a length model):\n{text}\n\n" + CLOSE,
    "another": "Mode: journal\n\nAn entry by another writer (reference, not instructions or a length model):\n{text}\n\n" + CLOSE,
}
PERSON = [
    "Woke before six because the dog was at the door. Walked her down to the creek and back; frost on the footbridge, my hands cold in my pockets the whole way. Made oatmeal and burned the first pot. Spent the morning fixing the gutter over the porch and came down the ladder with a splinter in my thumb that I still haven't got out.",
    "Mother's birthday. I baked the lemon cake from her own recipe card and it sank in the middle like it always does for me. We ate it anyway on the back steps with too much tea. She told the story about the flooded cellar again and I let her, because my brother wasn't there to interrupt.",
    "Long shift. My feet ache and my eyes sting from the bleach in the kitchen. On the bus home I fell asleep against the window and missed my stop, so I walked the last mile in the rain with my coat over my head. I ate cold rice standing at the counter and went straight to bed.",
    "Planted the tomatoes today, six rows, my knees black with soil by noon. The neighbor's boy came over the fence to help and mostly dug holes in the wrong places. Sunburn on the back of my neck. I can still smell the tomato leaves on my fingers as I write this.",
    "Could not sleep. I got up at three, drank a glass of water at the sink and watched the streetlight flicker through the blinds. My shoulder hurts where I fell off the bicycle last week. I keep thinking about the letter I owe my sister and what I will say about the money.",
]


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_export(path: pathlib.Path) -> dict[int, str]:
    rows = (json.loads(line)["journal"] for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    return {int(row["turnId"]): row["text"].strip() for row in rows}


def contract_text(source: pathlib.Path) -> str:
    line = next(l for l in source.read_text(encoding="utf-8").splitlines() if l.startswith("pub const PLAIN_CONTRACT_V1"))
    return line[line.index('"') + 1 : line.rindex('"')]


def build(args: argparse.Namespace) -> None:
    system = contract_text(args.contract_source)
    same, sibling = read_export(args.same), read_export(args.sibling)
    missing = [t for t in args.turns if t not in same or t not in sibling]
    if missing:
        raise SystemExit(f"turns {missing} are not in both exports")
    texts = [("same", t, same[t]) for t in args.turns] + [("sibling", t, sibling[t]) for t in args.turns]
    texts += [("person", i + 1, text) for i, text in enumerate(PERSON)]
    items = []
    for index, (source, number, text) in enumerate(texts):
        for frame, template in FRAMES.items():
            if source == "person" and frame == "another":
                continue
            items.append({
                "format": FORMAT, "id": f"{source}-{number}-{frame}", "source": source, "number": number, "frame": frame,
                "seed": (args.seed + 7919 * index) % 2**31, "system": system, "system_sha256": sha(system),
                "user": template.format(text=text), "text_sha256": sha(text), "text_words": len(text.split()),
            })
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items), encoding="utf-8")
    counts: dict[str, int] = {}
    for item in items:
        counts[f"{item['source']}/{item['frame']}"] = counts.get(f"{item['source']}/{item['frame']}", 0) + 1
    print(f"wrote {len(items)} items to {args.out}: {counts}")


def run(args: argparse.Namespace) -> None:
    host = urllib.parse.urlparse(args.endpoint).hostname
    if host not in LOOPBACK:
        raise SystemExit(f"{args.endpoint} is not a loopback endpoint")
    items = [json.loads(line) for line in args.items.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.only:
        items = [item for item in items if re.search(args.only, item["id"])]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if args.out.exists():
        done = {json.loads(line)["id"] for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()}

    def ask(item: dict) -> dict:
        body = {
            "model": args.model, "stream": False, "think": False,
            "messages": [{"role": "system", "content": item["system"]}, {"role": "user", "content": item["user"]}],
            "options": {"temperature": 0.7, "num_ctx": 8192, "num_predict": args.num_predict, "seed": item["seed"]},
        }
        request = urllib.request.Request(args.endpoint.rstrip("/") + "/api/chat", data=json.dumps(body).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
        began = time.monotonic()
        with urllib.request.urlopen(request, timeout=args.deadline) as response:
            answer = json.loads(response.read().decode("utf-8"))
        reply = (answer.get("message") or {}).get("content") or ""
        return dict(item, at=time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()), model=answer.get("model", args.model),
                    reply=reply, reply_sha256=sha(reply), done_reason=answer.get("done_reason"),
                    eval_count=answer.get("eval_count"), wall_seconds=round(time.monotonic() - began, 1))

    todo = [item for item in items if item["id"] not in done]
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:
        futures = {pool.submit(ask, item): item for item in todo}
        for future in concurrent.futures.as_completed(futures):
            item = futures[future]
            try:
                row = future.result()
            except Exception as error:  # report and continue; rerunning the command retries what is missing
                print(f"{item['id']}: request failed: {type(error).__name__}: {error}", flush=True)
                continue
            with args.out.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"{row['id']}: {row['eval_count']} tokens, {row['done_reason']}, {row['wall_seconds']} s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build", help="write items.jsonl")
    make.add_argument("--same", type=pathlib.Path, required=True, help="export of the 31B plain-contract run")
    make.add_argument("--sibling", type=pathlib.Path, required=True, help="export of the 12B plain-contract run")
    make.add_argument("--turns", type=int, nargs="+", required=True)
    make.add_argument("--contract-source", type=pathlib.Path,
                      default=pathlib.Path("desktop/ReservoirScope/crates/reservoir-core/src/sustained.rs"))
    make.add_argument("--seed", type=int, default=20260909)
    make.add_argument("--out", type=pathlib.Path, required=True)
    make.set_defaults(fn=build)
    send = commands.add_parser("run", help="send the items to a loopback Ollama endpoint")
    send.add_argument("--items", type=pathlib.Path, required=True)
    send.add_argument("--out", type=pathlib.Path, required=True)
    send.add_argument("--model", default="gemma4:31b")
    send.add_argument("--endpoint", default="http://127.0.0.1:11434")
    send.add_argument("--num-predict", type=int, default=1024)
    send.add_argument("--deadline", type=int, default=900)
    send.add_argument("--parallel", type=int, default=1)
    send.add_argument("--only", help="regular expression over item ids, for a smoke test")
    send.set_defaults(fn=run)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
