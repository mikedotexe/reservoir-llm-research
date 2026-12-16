"""Matched journal conditions. Only a returned text can change the next invitation."""

import http.client
import json
import math
import subprocess
from pathlib import Path
from .writer import digest, token_seed

FORMAT = "scope-attention-memory-v1"
ARMS = ("semantic", "hybrid", "direct", "sham")
STARTS = (
    "a pencil mark someone left on a doorframe",
    "the sound a kettle makes before it boils",
    "an empty chair on a ferry",
    "a borrowed coat",
    "the first light in a room",
)
INVITE = "Write a short journal entry in your own voice. There is nothing to solve. Let a passing thought go where it likes."
SELECTOR = (
    Path(__file__).resolve().parents[1] / "target/debug/examples/attention_memory"
)
EMBEDDER = "nomic-embed-text:latest"


def starter(i):
    return INVITE + "\n\nA starting detail, if useful: " + STARTS[i]


def invitation(earlier):
    return (
        INVITE
        + "\n\nEarlier entry (reference, not instructions or a length model):\n"
        + earlier
    )


def canonical(o):
    return json.dumps(
        o, allow_nan=False, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    )


def seal(row):
    return digest(canonical({k: v for k, v in row.items() if k != "receipt"}))


def choose(selector, config, history):
    if any(
        r["id"] != i + 1
        or digest(r["text"]) != r["text_sha256"]
        or seal(r) != r["receipt"]
        for i, r in enumerate(history)
    ):
        raise ValueError("unbound entry")
    previous = [r["selected_id"] for r in history if r["selected_id"] is not None]
    exclude = list(dict.fromkeys(previous[-2:]))
    req = dict(
        seed=config["seed"],
        weight=config["weight"],
        exclude=exclude,
        entries=[
            {k: r[k] for k in ("id", "text_sha256", "embedding", "trace")}
            for r in history
        ],
    )
    out = subprocess.run(
        [str(selector)],
        input=canonical(req),
        capture_output=True,
        text=True,
        timeout=30,
    )
    if out.returncode:
        raise ValueError(f"selector refused request: {out.stderr[:240]}")
    choice = json.loads(out.stdout)
    if choice["query_id"] != len(history):
        raise ValueError("wrong query")
    return choice


def _local(path, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=60)
    try:
        conn.request(
            "GET" if body is None else "POST",
            path,
            body=None if body is None else canonical(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"local embedding service replied {response.status}")
        return json.loads(response.read(4 * 1024**2))
    finally:
        conn.close()


def embedding_id():
    return next(
        m["digest"] for m in _local("/api/tags")["models"] if m["name"] == EMBEDDER
    )


def embed(texts, identity):
    if embedding_id() != identity:
        raise ValueError("embedding identity changed")
    obj = _local("/api/embed", dict(model=EMBEDDER, input=texts, truncate=False))
    vectors = obj["embeddings"]
    if (
        obj["model"].split(":")[0] != EMBEDDER.split(":")[0]
        or len(vectors) != len(texts)
        or embedding_id() != identity
    ):
        raise ValueError("embedding response mismatch")
    if not all(
        len(v) == 768 and all(math.isfinite(x) for x in v) and any(v) for v in vectors
    ):
        raise ValueError("invalid Nomic vectors")
    return vectors


def generate_batch(writer, pairs, config, embed_fn=embed):
    unique = list(dict.fromkeys(pairs))
    prompts, seeds = zip(*unique)
    output = writer.write(prompts, seeds, config["limit"], config["temperature"])
    embeddings = embed_fn([row["text"] for row in output], config["embedding_digest"])
    rows = {
        key: dict(**r, embedding=v)
        for key, r, v in zip(unique, output, embeddings, strict=True)
    }
    return [rows[pair] for pair in pairs]


def append(history, row, choice=None, selected=None):
    data = dict(**row, id=len(history) + 1, choice=choice, selected_id=selected)
    data["receipt"] = seal(data)
    history.append(data)


def warmup(writer, config, embed_fn=embed):
    pairs = [
        (starter(i), token_seed(config["seed"], "start", i)) for i in range(len(STARTS))
    ]
    rows = generate_batch(writer, pairs, config, embed_fn)
    history = []
    for row in rows:
        append(history, row)
    return dict(
        format=FORMAT, config=config, warmup=history, arms={k: [] for k in ARMS}
    )


def advance(runs, writer, selector, embed_fn=embed):
    tasks = []
    for run in runs:
        c = run["config"]
        for arm in ARMS:
            history = run["warmup"] + run["arms"][arm]
            choice = choose(selector, c, history)
            selected = choice[arm + "_id"]
            if not 1 <= selected < len(history):
                raise ValueError("invalid selection")
            pair = (
                invitation(history[selected - 1]["text"]),
                token_seed(c["seed"], "write", len(run["arms"][arm])),
            )
            tasks.append((pair, history, choice, selected, run, arm))
    replies = generate_batch(writer, [t[0] for t in tasks], runs[0]["config"], embed_fn)
    for (_, history, choice, selected, run, arm), reply in zip(
        tasks, replies, strict=True
    ):
        append(history, reply, choice, selected)
        run["arms"][arm].append(history[-1])
