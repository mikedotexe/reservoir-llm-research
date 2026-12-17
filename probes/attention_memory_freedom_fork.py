#!/usr/bin/env python3
"""Freedom fork: does the choice of returned memory leave the frozen writer freer?

Matched journal forks in the design of desktop/ReservoirScope/attention_memory (shared
warm-ups, one returned entry per turn, shared sampling draws per turn, the same
exclusion of the last two returned IDs), with selectors built on what the trace anatomy
found: the writer's top choice is to recite the entry it is shown, an entry is recited
when it opens the way the writer would open anyway, and the trace's robust content is how
often the writer left its own top choice.

Paths (which earlier entry returns):
  meaning          highest Nomic cosine to the latest entry (the pilot's baseline)
  hybrid           meaning + reservoir trajectory of the attention trace (the pilot's)
  random           a seeded uniform draw from the eligible entries
  familiar         the entry whose opening the writer would most probably reproduce
  unfamiliar       the entry whose opening the writer would least probably reproduce
  near_unfamiliar  among the three nearest by meaning, the least reproducible opening
  surprise         the entry written with the most departures from the top-choice token

"Reproducible opening" is measured with the writer itself: the probability, under the
run's temperature and masking, of the entry's own first eight tokens given the invitation
that shows that entry. Nothing measured is ever placed in a prompt.

Outcomes per path: recited entries (>=0.9 of word triples found in the returned entry),
departures from the top-choice token after the opening, share of word triples new to the
whole earlier journal, distinct-triple ratio, embedding spread, and the pilot's
continuity. Descriptive; seeds are the replication units.

Inputs: a local Qwen2.5-1.5B-Instruct snapshot, the compiled Rust selector
(`cargo build --locked -p reservoir-core --example attention_memory`), and a loopback
Ollama with nomic-embed-text (only generated entry texts are sent to 127.0.0.1:11434).
Output: `freedom-<seed>.json` per seed in --out. Local model writing from an isolated
experiment; never evidence about Astrid or Minime.

Dependencies beyond the standard library: torch and transformers, through the
instrumented writer.

Usage:
  python3 probes/attention_memory_freedom_fork.py --model DIR --out NEW_DIR --seeds 101 202 303 --turns 10
  python3 probes/attention_memory_freedom_fork.py --analyze DIR/freedom-*.json
"""

import argparse
import json
import math
import random
import re
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop" / "ReservoirScope"))
from attention_memory.protocol import (  # noqa: E402
    EMBEDDER,
    SELECTOR,
    append,
    canonical,
    choose,
    embedding_id,
    generate_batch,
    invitation,
    warmup,
)
from attention_memory.writer import token_seed  # noqa: E402

FORMAT = "scope-attention-freedom-fork-v0"
PATHS = ("meaning", "hybrid", "random", "familiar", "unfamiliar", "near_unfamiliar", "surprise")


def grams(text):
    words = re.findall(r"\w+", text.casefold())
    return list(zip(words, words[1:], words[2:]))


def copy_fraction(text, memory):
    source, mine = set(grams(memory)), grams(text)
    return sum(g in source for g in mine) / len(mine) if mine else 0.0


def departures(row):
    return sum(a != b for a, b in zip(row["tokens"][8:], row["greedy_tokens"][8:]))


def cosine(x, y):
    return sum(a * b for a, b in zip(x, y)) / (math.hypot(*x) * math.hypot(*y))


def newest_best(ids, key):
    best = None
    for i in sorted(ids):
        if best is None or key(i) >= key(best):
            best = i
    return best


def reproducible(writer, row, temperature, k=8):
    """P(the entry's own first k tokens | the invitation that shows this entry)."""
    torch = writer.torch
    rendered = writer.tok.apply_chat_template(
        [dict(role="user", content=invitation(row["text"]))], tokenize=False, add_generation_prompt=True
    )
    head = writer.tok.encode(rendered, add_special_tokens=False)
    tokens = row["tokens"][:k]
    with torch.inference_mode():
        logits = writer.model(input_ids=torch.tensor([head + tokens[:-1]])).logits[0, len(head) - 1 :, : writer.vocab].clone()
        logits[:, writer.forbidden] = -torch.inf
        logits[:, writer.eos] = -torch.inf
        logp = torch.log_softmax(logits / temperature, -1)
        steps = [float(logp[j, t]) for j, t in enumerate(tokens)]
    return dict(first=math.exp(steps[0]), opening=math.exp(sum(steps)))


def save(folder, run):
    target = folder / f"freedom-{run['config']['seed']}.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(canonical(run) + "\n", encoding="utf8")
    tmp.replace(target)


def generate(a):
    from attention_memory.writer import Writer

    if not a.selector.is_file():
        raise SystemExit("build the Rust attention_memory example first")
    a.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    start = time.monotonic()
    log = lambda *xs: print(round(time.monotonic() - start, 1), *xs, flush=True)
    identity = embedding_id()
    writer = Writer(a.model, a.threads)
    runs = []
    for seed in a.seeds:
        config = dict(
            seed=seed,
            weight=a.weight,
            writer="Qwen2 causal LM",
            embedder=EMBEDDER,
            embedding_digest=identity,
            writer_identity=writer.identity,
            seeds=a.seeds,
            limit=a.limit,
            temperature=a.temperature,
            turns=a.turns,
        )
        run = warmup(writer, config)
        run["format"] = FORMAT
        run["arms"] = {k: [] for k in PATHS}
        run["reproducible"] = {}
        runs.append(run)
        save(a.out, run)
        log(seed, "warm-up")

    def score(run, rows):
        for r in rows:
            if r["text_sha256"] not in run["reproducible"]:
                run["reproducible"][r["text_sha256"]] = reproducible(writer, r, a.temperature)

    for run in runs:
        score(run, run["warmup"])
    for turn in range(a.turns):
        tasks = []
        for run in runs:
            c = run["config"]
            for path in PATHS:
                history = run["warmup"] + run["arms"][path]
                choice = choose(a.selector, c, history)
                eligible = [x["id"] for x in choice["candidates"]]
                meaning = {x["id"]: x["semantic"] for x in choice["candidates"]}
                rep = {i: run["reproducible"][history[i - 1]["text_sha256"]]["opening"] for i in eligible}
                dep = {i: departures(history[i - 1]) for i in eligible}
                near = sorted(eligible, key=lambda i: (meaning[i], i), reverse=True)[:3]
                picks = dict(
                    meaning=choice["semantic_id"],
                    hybrid=choice["hybrid_id"],
                    random=random.Random(f"{c['seed']}/{turn}").choice(eligible),
                    familiar=newest_best(eligible, lambda i: rep[i]),
                    unfamiliar=newest_best(eligible, lambda i: -rep[i]),
                    near_unfamiliar=newest_best(near, lambda i: -rep[i]),
                    surprise=newest_best(eligible, lambda i: dep[i]),
                )
                selected = picks[path]
                record = dict(
                    eligible=eligible,
                    meaning={str(i): meaning[i] for i in eligible},
                    reproducible={str(i): rep[i] for i in eligible},
                    departures={str(i): dep[i] for i in eligible},
                    exclusion_lapsed=choice["exclusion_lapsed"],
                    picks=picks,
                )
                pair = (invitation(history[selected - 1]["text"]), token_seed(c["seed"], "write", turn))
                tasks.append((pair, history, record, selected, run, path))
        replies = generate_batch(writer, [t[0] for t in tasks], runs[0]["config"])
        for (_, history, record, selected, run, path), reply in zip(tasks, replies):
            append(history, reply, record, selected)
            run["arms"][path].append(history[-1])
        for run in runs:
            score(run, [run["arms"][p][-1] for p in PATHS])
            save(a.out, run)
            log(run["config"]["seed"], "turn", turn + 1, [run["arms"][p][-1]["selected_id"] for p in PATHS])
    analyze(sorted(a.out.glob("freedom-*.json")))


def measure(run, path):
    entries = run["arms"][path]
    history = list(run["warmup"])
    seen = set()
    for r in history:
        seen.update(grams(r["text"]))
    rows = []
    for i, r in enumerate(entries):
        memory = history[r["selected_id"] - 1]
        mine = grams(r["text"])
        others = [x for x in entries[:i] if x["text"] != memory["text"]]
        rows.append(
            dict(
                copy=copy_fraction(r["text"], memory["text"]),
                departures=departures(r),
                new_to_journal=sum(g not in seen for g in mine) / len(mine) if mine else 0.0,
                continuity=st.mean(cosine(r["embedding"], x["embedding"]) for x in others) if others else None,
                returned_reproducible=run["reproducible"][memory["text_sha256"]]["opening"],
            )
        )
        seen.update(mine)
        history.append(r)
    all_grams = [g for r in entries for g in grams(r["text"])]
    pairs = [
        cosine(entries[i]["embedding"], entries[j]["embedding"])
        for i in range(len(entries))
        for j in range(i + 1, len(entries))
    ]
    cont = [x["continuity"] for x in rows if x["continuity"] is not None]
    return dict(
        turns=len(rows),
        recited=sum(x["copy"] >= 0.9 for x in rows),
        new=sum(x["copy"] <= 0.1 for x in rows),
        departures=st.mean(x["departures"] for x in rows),
        new_to_journal=st.mean(x["new_to_journal"] for x in rows),
        distinct=len(set(all_grams)) / len(all_grams),
        spread=1 - st.mean(pairs) if pairs else None,
        continuity=st.mean(cont) if cont else None,
        distinct_texts=len({r["text"] for r in entries}),
        distinct_returns=len({(run["warmup"] + entries)[r["selected_id"] - 1]["text"] for r in entries}),
        returned_reproducible=st.mean(x["returned_reproducible"] for x in rows),
    )


def analyze(paths):
    runs = [json.loads(Path(p).read_text(encoding="utf8")) for p in paths]
    runs = [r for r in runs if all(r["arms"][p] for p in PATHS)]
    if not runs:
        print("no complete turns yet")
        return
    turns = min(len(r["arms"][PATHS[0]]) for r in runs)
    print(f"\n== freedom fork: seeds {[r['config']['seed'] for r in runs]}, turns per path {turns}")
    head = f"{'path':16}{'recited':>9}{'new':>6}{'departures':>12}{'new lang':>10}{'distinct':>10}{'spread':>8}{'contin.':>9}{'texts':>7}{'returns':>9}{'P(reopen)':>11}"
    table = {p: [measure(r, p) for r in runs] for p in PATHS}
    for i, r in enumerate(runs):
        print(f"\nseed {r['config']['seed']}")
        print(head)
        for p in PATHS:
            m = table[p][i]
            print(
                f"{p:16}{m['recited']:>6}/{m['turns']:<2}{m['new']:>6}{m['departures']:>12.1f}{m['new_to_journal']:>10.2f}"
                f"{m['distinct']:>10.2f}{m['spread']:>8.3f}{m['continuity']:>9.3f}{m['distinct_texts']:>7}{m['distinct_returns']:>9}"
                f"{m['returned_reproducible']:>11.3f}"
            )
    print(f"\nall seeds pooled (turns n={sum(m['turns'] for m in table[PATHS[0]])} per path; seed-level range in brackets)")
    print(head)
    for p in PATHS:
        ms = table[p]
        total = sum(m["turns"] for m in ms)
        rec = [m["recited"] for m in ms]
        print(
            f"{p:16}{sum(rec):>6}/{total:<3}{sum(m['new'] for m in ms):>5}{st.mean(m['departures'] for m in ms):>12.1f}"
            f"{st.mean(m['new_to_journal'] for m in ms):>10.2f}{st.mean(m['distinct'] for m in ms):>10.2f}"
            f"{st.mean(m['spread'] for m in ms):>8.3f}{st.mean(m['continuity'] for m in ms):>9.3f}"
            f"{sum(m['distinct_texts'] for m in ms):>7}{sum(m['distinct_returns'] for m in ms):>9}"
            f"{st.mean(m['returned_reproducible'] for m in ms):>11.3f}   recited by seed {rec}"
        )
    # does the opening's reproducibility predict recitation, across every generated turn?
    xs, ys = [], []
    for r in runs:
        for p in PATHS:
            history = list(r["warmup"])
            for e in r["arms"][p]:
                memory = history[e["selected_id"] - 1]
                xs.append(r["reproducible"][memory["text_sha256"]]["opening"])
                ys.append(copy_fraction(e["text"], memory["text"]) >= 0.9)
                history.append(e)
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    third = len(order) // 3
    for label, idx in (("lowest third", order[:third]), ("middle third", order[third : 2 * third]), ("highest third", order[2 * third :])):
        print(
            f"  returned entry's reopening probability, {label}: recited {sum(ys[i] for i in idx)}/{len(idx)} "
            f"(probability range {xs[idx[0]]:.4f} to {xs[idx[-1]]:.4f})"
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--analyze", nargs="+", type=Path)
    p.add_argument("--model", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--selector", type=Path, default=SELECTOR)
    p.add_argument("--seeds", type=int, nargs="+", default=[101, 202, 303])
    p.add_argument("--turns", type=int, default=10)
    p.add_argument("--limit", type=int, default=64)
    p.add_argument("--temperature", type=float, default=0.85)
    p.add_argument("--weight", type=float, default=0.35)
    p.add_argument("--threads", type=int, default=6)
    a = p.parse_args()
    if a.analyze:
        analyze(a.analyze)
    else:
        if not (a.model and a.out):
            p.error("--model and --out are required to generate")
        generate(a)
