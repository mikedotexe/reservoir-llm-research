"""Create new, isolated research journals. No live session is read or changed."""

import argparse, os, time
from pathlib import Path
from .protocol import ARMS, EMBEDDER, SELECTOR, advance, canonical, embedding_id, warmup
from .writer import Writer


def save(folder, run):
    target = folder / f"journal-{run['config']['seed']}.json"
    tmp = target.with_suffix(".tmp")
    with tmp.open("x", encoding="utf8") as f:
        f.write(canonical(run) + "\n")
    tmp.replace(target)


def main(a):
    if not (
        1 <= a.turns <= 250
        and 0 <= a.weight <= 1
        and 1 <= len(a.seeds) <= 3
        and len(set(a.seeds)) == len(a.seeds)
        and all(0 <= s <= 2**32 - 1 for s in a.seeds)
    ):
        raise ValueError("invalid run specification")
    if not 16 <= a.limit <= 160 or not 0 < a.temperature <= 2 or a.threads < 1:
        raise ValueError("invalid sampling settings")
    if not a.selector.is_file():
        raise ValueError("build the Rust attention_memory example first")
    os.environ["HF_HUB_OFFLINE"] = "1"
    start = time.monotonic()

    def log(*args):
        print(round(time.monotonic() - start, 1), *args, flush=True)

    a.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    identity = embedding_id()
    writer = Writer(a.model, a.threads)
    log("loaded")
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
        runs.append(run)
        save(a.out, run)
        log(seed, "warmup")
    for turn in range(a.turns):
        advance(runs, writer, a.selector)
        for run in runs:
            save(a.out, run)
            log(
                run["config"]["seed"],
                "turn",
                turn + 1,
                [run["arms"][k][-1]["selected_id"] for k in ARMS],
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--selector", type=Path, default=SELECTOR)
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--turns", type=int, default=8)
    p.add_argument("--seeds", type=int, nargs="+", default=[337, 941])
    p.add_argument("--limit", type=int, default=64)
    p.add_argument("--temperature", type=float, default=0.85)
    p.add_argument("--weight", type=float, default=0.35)
    main(p.parse_args())
