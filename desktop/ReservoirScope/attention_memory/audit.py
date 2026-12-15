"""Replay every retrieval from recorded inputs without loading a model or opening a journal service."""

import argparse
import json
import math
from pathlib import Path
import re
from .protocol import ARMS, FORMAT, SELECTOR, STARTS, choose, invitation, seal, starter
from .writer import digest, summarize, token_seed


def require(cond, why):
    if not cond:
        raise ValueError(why)


def same(a, b):
    if isinstance(a, dict):
        return (
            isinstance(b, dict)
            and a.keys() == b.keys()
            and all(same(x, b[k]) for k, x in a.items())
        )
    if isinstance(a, list):
        return (
            isinstance(b, list)
            and len(a) == len(b)
            and all(same(x, y) for x, y in zip(a, b))
        )
    if isinstance(a, float):
        return isinstance(b, float) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)
    return type(a) is type(b) and a == b


def verify_row(r, config, position, prompt, seed):
    require(
        r["receipt"] == seal(r) and r["id"] == position and type(r["id"]) is int,
        "entry receipt or order",
    )
    require(r["text_sha256"] == digest(r["text"]) and r["text"].strip(), "text receipt")
    require(
        r["prompt"] == prompt and prompt in r["rendered_prompt"] and seed == r["seed"],
        "prompt or sampling seed",
    )
    n = len(r["tokens"])
    require(
        16 <= n <= config["limit"] and (r["stopped"] or n == config["limit"]),
        "invalid length",
    )
    require(
        len(r["greedy_tokens"]) == n
        and r["prompt_ids"]
        and all(
            type(t) is int and t >= 0
            for k in ("prompt_ids", "tokens", "greedy_tokens")
            for t in r[k]
        ),
        "invalid token record",
    )

    def shares(rows):
        require(len(rows) == n - 8, "wrong observation count")
        for row in rows:
            require(
                len(row) == 4 and all(x >= 0 for x in row) and 0 < sum(row) <= 1.000001,
                "invalid mass",
            )
        return [[x / sum(row) for x in row] for row in rows]

    actual, expected = map(shares, (r["observed_mass"], r["greedy_mass"]))
    for j in range(8, n):
        if r["tokens"][j] == r["greedy_tokens"][j]:
            require(
                all(
                    abs(x - y) < 2e-6
                    for x, y in zip(r["observed_mass"][j - 8], r["greedy_mass"][j - 8])
                ),
                "equal-token mass mismatch",
            )
    require(
        same(summarize(actual, expected), r["trace"]), "trace does not match masses"
    )
    require(
        len(r["embedding"]) == 768
        and any(r["embedding"])
        and all(math.isfinite(x) for x in r["embedding"]),
        "invalid embedding",
    )


def verify(run, selector=SELECTOR):
    require(
        run["format"] == FORMAT and set(run["arms"]) == set(ARMS),
        "unsupported experiment",
    )
    c = run["config"]
    require(
        len(run["warmup"]) == len(STARTS) and 1 <= c["turns"] <= 250, "invalid schedule"
    )
    for i, r in enumerate(run["warmup"]):
        verify_row(r, c, i + 1, starter(i), token_seed(c["seed"], "start", i))
        require(r["choice"] is None and r["selected_id"] is None, "warmup recall")
    shared = {}
    for arm in ARMS:
        history = run["warmup"].copy()
        require(len(run["arms"][arm]) == c["turns"], "incomplete journal")
        for j, r in enumerate(run["arms"][arm]):
            choice = choose(selector, c, history)
            require(same(choice, r["choice"]), "selection replay differs")
            picked = choice[arm + "_id"]
            require(
                picked == r["selected_id"] and type(r["selected_id"]) is int,
                "wrong memory",
            )
            expected = invitation(history[picked - 1]["text"])
            verify_row(
                r, c, len(history) + 1, expected, token_seed(c["seed"], "write", j)
            )
            signature = (
                r["tokens"],
                r["text"],
                r["rendered_prompt"],
                r["trace"],
                r["embedding"],
            )
            require(
                shared.setdefault((j, expected), signature) == signature,
                "matched prompt drift",
            )
            history.append(r)
    return len(shared)


def cosine(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True)) / (
        math.hypot(*x) * math.hypot(*y)
    )


def token_overlap(row, memory):
    def triples(seq):
        return list(zip(seq, seq[1:], seq[2:]))

    bank = set(triples(memory["tokens"]))
    return mean([int(t in bank) for t in triples(row["tokens"])])


def grams(text):
    words = re.findall(r"\w+", text.casefold())
    return list(zip(words, words[1:], words[2:]))


def mean(xs):
    valid = [x for x in xs if x is not None]
    return sum(valid) / len(valid) if valid else None


def crossed(run):
    """Post-hoc component swaps. No new writing and no changes to the record.

    Every candidate's similarity is independent of its competitors, so the
    replayed scores can be recombined when the two queries are identical.
    """
    a, b = [run["warmup"] + run["arms"][name] for name in ("semantic", "hybrid")]
    start = len(run["warmup"])
    w = run["config"]["weight"]
    records = []
    for i in range(start, len(a)):
        if any(a[i - 1][k] != b[i - 1][k] for k in ("text", "trace", "embedding")):
            continue
        left, right = (
            {c["id"]: c for c in h[i]["choice"]["candidates"]} for h in (a, b)
        )
        ids = sorted(left.keys() & right.keys())
        if not ids:
            continue

        def replay(swaps):
            scores = {
                j: (1 - w) * left[j]["semantic"]
                + w * (right if j in swaps else left)[j]["attention"]
                for j in ids
            }
            pick = max(ids, key=lambda j: (scores[j], j))
            return dict(pick=pick, score=scores[pick])

        different = [j for j in ids if a[j - 1]["trace"] != b[j - 1]["trace"]]
        records.append(
            dict(
                turn=i - start + 1,
                query_id=i,
                eligible=ids,
                changed_trace_ids=different,
                original=replay([]),
                all_swapped=replay(different),
                individual=[dict(id=j, **replay([j])) for j in different],
            )
        )
    return records


def metrics(run):
    results = {}
    for arm, entries in run["arms"].items():
        past = run["warmup"].copy()
        turns = []
        for i, r in enumerate(entries):
            memory = past[r["selected_id"] - 1]
            others = [x for x in entries[:i] if x["text"] != memory["text"]]
            continuity = mean([cosine(r["embedding"], x["embedding"]) for x in others])
            source = set(grams(memory["text"]))
            copied = mean([int(g in source) for g in grams(r["text"])])
            turns.append(
                dict(
                    turn=i + 1,
                    selected=r["selected_id"],
                    copy_fraction=copied,
                    token_copy=token_overlap(r, memory),
                    past_cosine=continuity,
                    other_count=len(others),
                    same_text_as_semantic=r["text"]
                    == run["arms"]["semantic"][i]["text"],
                )
            )
            past.append(r)
        results[arm] = dict(
            turns=turns,
            mean_copy=mean([t["copy_fraction"] for t in turns]),
            mean_continuity=mean([t["past_cosine"] for t in turns]),
            mean_token_copy=mean([t["token_copy"] for t in turns]),
            continuity_turns=sum(t["other_count"] > 0 for t in turns),
            different_writing=sum(not t["same_text_as_semantic"] for t in turns),
            capped=sum(not r["stopped"] for r in entries),
        )
    choices = [r["choice"] for r in run["arms"]["hybrid"]]
    matches = {a: sum(c["hybrid_id"] == c[a + "_id"] for c in choices) for a in ARMS}
    return dict(
        arms=results,
        exploratory_swaps=crossed(run),
        same_pick_on_hybrid_history=matches,
        turns=len(choices),
        seed=run["config"]["seed"],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--selector", type=Path, default=SELECTOR)
    a = p.parse_args()
    results = []
    for path in a.files:
        require(path.stat().st_size < 64 * 1024 * 1024, "oversized file")
        run = json.loads(path.read_text(encoding="utf8"))
        count = verify(run, a.selector)
        results.append(dict(distinct_postfork_generations=count, **metrics(run)))
    print(json.dumps(results, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
