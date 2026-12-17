#!/usr/bin/env python3
"""What is an attention-memory trace made of, and what does adding it to retrieval do?

Read-only. Standard library only. Inputs: one or more `journal-<seed>.json` recordings
written by `desktop/ReservoirScope/attention_memory/run.py` (format
scope-attention-memory-v1). Nothing is generated, no model or service is contacted, and
the recordings are not modified.

The recordings hold local Qwen2.5-1.5B writing from an isolated experiment. They are
never evidence about Astrid or Minime.

Questions answered, each printed with its n:
  1. Departures: how many generated tokens differ from the greedy token, and how does
     that relate to copying the returned entry?
  2. Do byte-identical texts written under different prompts get the same trace?
  3. Across recorded (query, candidate) pairs, does trace similarity track meaning?
  4. Permutation null: if candidate traces are shuffled among eligible candidates, how
     often does the hybrid pick differ from the meaning-only pick?
  5. At what weight does the hybrid pick first leave the meaning-only pick?

Usage: python3 probes/attention_memory_trace_anatomy.py journal-337.json journal-941.json
"""

import json
import math
import random
import re
import statistics as st
import sys
from pathlib import Path

ARMS = ("semantic", "hybrid", "direct", "sham")
PERMUTATIONS = 20000


def grams(text):
    words = re.findall(r"\w+", text.casefold())
    return list(zip(words, words[1:], words[2:]))


def copy_fraction(row, memory):
    """The audit's definition: share of generated word triples present in the returned text."""
    source = set(grams(memory["text"]))
    mine = grams(row["text"])
    return sum(g in source for g in mine) / len(mine) if mine else None


def cosine(a, b):
    na, nb = math.hypot(*a), math.hypot(*b)
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else None


def flat(trace):
    return [x for frame in trace for x in frame]


def pearson(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2
        i = j + 1
    return out


def spearman(xs, ys):
    return pearson(ranks(xs), ranks(ys))


def departures(row, lo=8):
    return sum(a != b for a, b in zip(row["tokens"][lo:], row["greedy_tokens"][lo:]))


def pick(cands, score):
    """The selector's rule: highest score, ties to the newer (higher) ID."""
    best = None
    for c in cands:  # recorded in ascending ID order
        if best is None or score(c) >= score(best):
            best = c
    return best["id"]


def main(paths):
    runs = [json.loads(Path(p).read_text(encoding="utf8")) for p in paths]
    rng = random.Random(20261215)

    # ---- 1. departures and copying, over distinct generations -------------------
    print("== 1. Departures from the greedy token, and copying")
    seen = {}
    for run in runs:
        seed = run["config"]["seed"]
        for row in run["warmup"]:
            seen[(seed, row["prompt"], row["seed"])] = (row, None)
        for arm in ARMS:
            history = run["warmup"] + run["arms"][arm]
            for row in run["arms"][arm]:
                memory = history[row["selected_id"] - 1]
                seen.setdefault((seed, row["prompt"], row["seed"]), (row, memory))
    warm = [r for r, m in seen.values() if m is None]
    post = [(r, m, copy_fraction(r, m)) for r, m in seen.values() if m is not None]
    print(f"distinct generations: warm-up n={len(warm)}, post-fork n={len(post)}")

    def describe(label, rows):
        if not rows:
            print(f"  {label:34} n=0")
            return
        body = [departures(r) for r in rows]
        n_body = [len(r["tokens"]) - 8 for r in rows]
        norm = [math.hypot(*flat(r["trace"])) for r in rows]
        zero = [sum(all(x == 0 for x in f) for f in r["trace"]) for r in rows]
        print(
            f"  {label:34} n={len(rows):>2}  departures after opening: "
            f"median {st.median(body):>4.1f} of {st.median(n_body):.0f} "
            f"(min {min(body)}, max {max(body)})  trace L2 median {st.median(norm):.4f}"
            f"  all-zero windows median {st.median(zero):.0f}/8"
        )

    describe("warm-up (starter prompt)", warm)
    describe("post-fork, copied >=0.9", [r for r, m, c in post if c >= 0.9])
    describe("post-fork, 0.1 < copy < 0.9", [r for r, m, c in post if 0.1 < c < 0.9])
    describe("post-fork, new writing <=0.1", [r for r, m, c in post if c <= 0.1])
    xs = [c for r, m, c in post]
    ys = [departures(r) for r, m, c in post]
    print(
        f"  copy fraction vs departures over post-fork generations: Spearman "
        f"{spearman(xs, ys):+.3f} (n={len(post)})"
    )
    empties = sum(all(x == 0 for x in flat(r["trace"])) for r, m, c in post)
    print(f"  post-fork generations whose whole trace is exactly zero: {empties}/{len(post)}")

    # ---- 2. identical text, different prompt ------------------------------------
    print("\n== 2. Byte-identical texts written under different prompts")
    groups = {}
    for (seed, prompt, s), (row, memory) in seen.items():
        groups.setdefault((seed, row["text_sha256"]), []).append(row)
    sims, pairs = [], 0
    for (seed, sha), rows in groups.items():
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                pairs += 1
                c = cosine(flat(rows[i]["trace"]), flat(rows[j]["trace"]))
                if c is not None:
                    sims.append(c)
                print(
                    f"  seed {seed} text {sha[:8]}: departures {departures(rows[i])} vs "
                    f"{departures(rows[j])}, raw-trace cosine "
                    f"{'undefined (zero trace)' if c is None else format(c, '+.3f')}"
                )
    if sims:
        print(f"  pairs n={pairs}; defined cosines n={len(sims)}, median {st.median(sims):+.3f}")
    else:
        print(f"  pairs n={pairs}; no pair has two nonzero traces")

    # ---- 3. does trace similarity track meaning? --------------------------------
    print("\n== 3. Recorded query-candidate scores")
    scored = {}
    for run in runs:
        for arm in ARMS:
            history = run["warmup"] + run["arms"][arm]
            for row in run["arms"][arm]:
                q = history[row["choice"]["query_id"] - 1]
                for c in row["choice"]["candidates"]:
                    e = history[c["id"] - 1]
                    key = (
                        run["config"]["seed"],
                        q["text_sha256"],
                        json.dumps(q["trace"]),
                        e["text_sha256"],
                        json.dumps(e["trace"]),
                    )
                    scored[key] = c
    sem = [c["semantic"] for c in scored.values()]
    att = [c["attention"] for c in scored.values()]
    raw = [c["direct_attention"] for c in scored.values()]
    print(f"  distinct (query, candidate) pairs n={len(scored)}")
    print(
        f"  meaning cosine: median {st.median(sem):.3f}, IQR "
        f"{st.quantiles(sem, n=4)[0]:.3f} to {st.quantiles(sem, n=4)[2]:.3f}"
    )
    print(
        f"  reservoir cosine: median {st.median(att):.3f}, IQR "
        f"{st.quantiles(att, n=4)[0]:.3f} to {st.quantiles(att, n=4)[2]:.3f}"
    )
    print(f"  meaning vs reservoir: Pearson {pearson(sem, att):+.3f}, Spearman {spearman(sem, att):+.3f}")
    print(f"  reservoir vs raw trace: Pearson {pearson(att, raw):+.3f}, Spearman {spearman(att, raw):+.3f}")
    zero = sum(c["attention"] == 0 for c in scored.values())
    print(f"  pairs with reservoir cosine exactly 0 (a null trace on one side): {zero}/{len(scored)}")

    # ---- 4. permutation null on the hybrid paths' own histories -----------------
    print("\n== 4. Shuffled-trace null for 'the trace changed the pick'")
    actual_changed = expected_changed = turns = 0
    same_as_actual = 0.0
    per_turn = []
    for run in runs:
        w = run["config"]["weight"]
        for row in run["arms"]["hybrid"]:
            cands = row["choice"]["candidates"]
            turns += 1
            sem_pick = pick(cands, lambda c: c["semantic"])
            hyb_pick = pick(cands, lambda c: (1 - w) * c["semantic"] + w * c["attention"])
            assert hyb_pick == row["choice"]["hybrid_id"], "replayed pick differs from record"
            actual_changed += hyb_pick != sem_pick
            values = [c["attention"] for c in cands]
            changed = same = 0
            for _ in range(PERMUTATIONS):
                shuffled = values[:]
                rng.shuffle(shuffled)
                trial = [
                    dict(id=c["id"], s=(1 - w) * c["semantic"] + w * a)
                    for c, a in zip(cands, shuffled)
                ]
                p = pick(trial, lambda c: c["s"])
                changed += p != sem_pick
                same += p == hyb_pick
            per_turn.append(changed / PERMUTATIONS)
            expected_changed += changed / PERMUTATIONS
            same_as_actual += same / PERMUTATIONS
    print(f"  hybrid-path turns n={turns}; {PERMUTATIONS} shuffles of candidate traces per turn")
    print(f"  recorded: hybrid pick differs from meaning pick on {actual_changed}/{turns}")
    print(f"  shuffled: expected {expected_changed:.1f}/{turns} differ from the meaning pick")
    print(f"  shuffled: expected {same_as_actual:.1f}/{turns} land on the recorded hybrid pick")
    # exact distribution of the count under independent turns (Poisson-binomial)
    dist = [1.0]
    for p in per_turn:
        dist = [
            (dist[k] * (1 - p) if k < len(dist) else 0) + (dist[k - 1] * p if k else 0)
            for k in range(len(dist) + 1)
        ]
    ge = sum(dist[actual_changed:])
    le = sum(dist[: actual_changed + 1])
    print(
        f"  under shuffling, P(count >= {actual_changed}) = {ge:.3f}, "
        f"P(count <= {actual_changed}) = {le:.3f}"
    )

    # ---- 5. the weight at which the pick first leaves meaning-only ---------------
    print("\n== 5. Smallest weight at which the hybrid pick leaves the meaning pick")
    flips = []
    for run in runs:
        for row in run["arms"]["hybrid"]:
            cands = row["choice"]["candidates"]
            sem_pick = pick(cands, lambda c: c["semantic"])
            first = None
            for step in range(1, 101):
                w = step / 100
                if pick(cands, lambda c: (1 - w) * c["semantic"] + w * c["attention"]) != sem_pick:
                    first = w
                    break
            flips.append(first)
    finite = sorted(f for f in flips if f is not None)
    print(f"  turns n={len(flips)}; never leaves at any weight up to 1.00: {flips.count(None)}")
    print(f"  first-departure weights: {' '.join(format(f, '.2f') for f in finite)}")
    for w in (0.05, 0.10, 0.20, 0.35, 0.50):
        print(f"  picks changed at weight {w:.2f}: {sum(f <= w for f in finite)}/{len(flips)}")

    # ---- 6. is the writer's top choice to recite the returned entry? -------------
    print("\n== 6. Is the greedy path recitation of the returned entry?")
    on_path = recite = 0
    first_kicks, lcps_new, lcps_copy, followed = [], [], [], 0
    first_token_hit = 0
    for row, memory, c in post:
        gen, top, mem = row["tokens"], row["greedy_tokens"], memory["tokens"]
        first_token_hit += top[0] == mem[0]
        lcp = 0
        while lcp < min(len(gen), len(mem)) and gen[lcp] == mem[lcp]:
            lcp += 1
        # positions reached while still reciting: the realized prefix equals the memory's
        for j in range(min(lcp + 1, len(gen), len(mem))):
            on_path += 1
            recite += top[j] == mem[j]
        kick = next((j for j, (a, b) in enumerate(zip(gen, top)) if a != b), None)
        if c <= 0.1:
            first_kicks.append(kick)
            lcps_new.append(lcp)
            followed += kick is not None and lcp == kick
        elif c >= 0.9:
            lcps_copy.append(lcp)
    print(f"  post-fork generations n={len(post)}")
    print(f"  greedy first token equals the returned entry's first token: {first_token_hit}/{len(post)}")
    print(
        f"  positions where the writing so far matched the returned entry: {on_path}; "
        f"top choice was the entry's next token at {recite} ({100 * recite / on_path:.1f}%)"
    )
    kicks = sorted(k for k in first_kicks if k is not None)
    print(
        f"  new writing (copy <=0.1) n={len(first_kicks)}: first sampled-vs-top difference at "
        f"token index {' '.join(map(str, kicks))}"
    )
    print(
        f"  new writing that matched the returned entry token for token until that first "
        f"difference: {followed}/{len(first_kicks)}"
    )
    print(
        f"  copies (>=0.9) n={len(lcps_copy)}: tokens matching the returned entry from the "
        f"start: {' '.join(map(str, sorted(lcps_copy)))}"
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
