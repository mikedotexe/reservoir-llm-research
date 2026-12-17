#!/usr/bin/env python3
"""Does the frozen attention-memory writer recite the entry it is shown because of the
entry, the sampling draw, or the way the entry is presented?

Crosses returned entries with sampling draws under one presentation ("variant") and
records every generation with its attention trace. The first eight draws are the pilot's
own (`token_seed(seed, "write", 0..7)`), so any (prompt, draw) pair that also occurs in
the source journal must reproduce it token for token; the script checks that.

Inputs: a `journal-<seed>.json` recording (format scope-attention-memory-v1) for the
entries, and a local Qwen2.5-1.5B-Instruct snapshot directory. Output: one new JSON file
in --out holding prompts, tokens, texts and traces. Keep it private; it is local model
writing from an isolated experiment and never evidence about Astrid or Minime.

Dependencies beyond the standard library: torch and transformers, because the
instrumented writer in desktop/ReservoirScope/attention_memory needs eager attention
weights. Nothing here contacts Ollama, a running session or a journal service.

Variants (how the returned entry reaches the writer):
  base      the experiment's invitation, entry after it (the pilot's prompt)
  before    the same words with the entry placed before the invitation
  own_turn  the entry as the writer's own previous assistant turn, invitation repeated
  new_day   the invitation, then the entry labelled as an earlier day's writing

Usage:
  python3 probes/attention_memory_copy_map.py --model DIR --journal journal-941.json \
      --out NEW_OR_EXISTING_DIR --variant base --draws 12
  python3 probes/attention_memory_copy_map.py --analyze FILE [FILE ...]
"""

import argparse
import json
import math
import re
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop" / "ReservoirScope"))
from attention_memory.protocol import ARMS, INVITE, canonical, invitation  # noqa: E402
from attention_memory.writer import token_seed  # noqa: E402

VARIANTS = ("base", "before", "own_turn", "new_day")


class Conversation(str):
    """A prompt that is a whole message list. Its string value is a readable label."""

    def __new__(cls, messages):
        label = "\n\n".join(f"[{m['role']}] {m['content']}" for m in messages)
        self = super().__new__(cls, label)
        self.messages = messages
        return self


class TemplateProxy:
    """Lets the unmodified writer render a Conversation with the model's chat template."""

    def __init__(self, tok):
        self._tok = tok

    def __getattr__(self, name):
        return getattr(self._tok, name)

    def __len__(self):
        return len(self._tok)

    def apply_chat_template(self, conversation, **kw):
        content = conversation[0]["content"]
        if isinstance(content, Conversation):
            conversation = content.messages
        return self._tok.apply_chat_template(conversation, **kw)


def build(variant, earlier):
    if variant == "base":
        return invitation(earlier)
    if variant == "before":
        return (
            "Earlier entry (reference, not instructions or a length model):\n"
            + earlier
            + "\n\n"
            + INVITE
        )
    if variant == "own_turn":
        return Conversation(
            [
                dict(role="user", content=INVITE),
                dict(role="assistant", content=earlier),
                dict(role="user", content=INVITE),
            ]
        )
    if variant == "new_day":
        return INVITE + "\n\nSomething you wrote on an earlier day:\n" + earlier
    raise ValueError(variant)


def grams(text):
    words = re.findall(r"\w+", text.casefold())
    return list(zip(words, words[1:], words[2:]))


def copy_fraction(text, memory):
    source, mine = set(grams(memory)), grams(text)
    return sum(g in source for g in mine) / len(mine) if mine else 0.0


def cosine(a, b):
    na, nb = math.hypot(*a), math.hypot(*b)
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else None


def flat(trace):
    return [x for frame in trace for x in frame]


def choose_texts(run, extra):
    """The five warm-up entries, then the first distinct post-fork new writings."""
    texts = [dict(label=f"warm{r['id']}", text=r["text"], tokens=r["tokens"]) for r in run["warmup"]]
    seen = {t["text"] for t in texts}
    for arm in ARMS:
        history = run["warmup"] + run["arms"][arm]
        for r in run["arms"][arm]:
            if len(texts) >= 5 + extra:
                return texts
            memory = history[r["selected_id"] - 1]
            if r["text"] not in seen and copy_fraction(r["text"], memory["text"]) <= 0.1:
                seen.add(r["text"])
                texts.append(dict(label=f"{arm[:3]}{r['id']}", text=r["text"], tokens=r["tokens"]))
    return texts


def first_step(writer, prompt, temperature, target):
    """The first-token distribution for one prompt under the writer's own masking."""
    torch = writer.torch
    rendered = writer.tok.apply_chat_template(
        [dict(role="user", content=prompt)], tokenize=False, add_generation_prompt=True
    )
    ids = torch.tensor([writer.tok.encode(rendered, add_special_tokens=False)])
    with torch.inference_mode():
        logits = writer.model(input_ids=ids, logits_to_keep=1).logits[0, -1, : writer.vocab].clone()
        logits[writer.forbidden] = -torch.inf
        logits[writer.eos] = -torch.inf
        p = torch.softmax(logits / temperature, -1)
    top = int(p.argmax())
    return dict(
        top_token=writer.tok.decode([top]),
        p_top=float(p[top]),
        p_first_of_entry=float(p[target]),
        prompt_tokens=int(ids.shape[1]),
    )


def generate(a):
    from attention_memory.writer import Writer

    run = json.loads(a.journal.read_text(encoding="utf8"))
    seed = run["config"]["seed"]
    limit = run["config"]["limit"]
    temperature = a.temperature if a.temperature else run["config"]["temperature"]
    texts = choose_texts(run, a.extra)
    recorded = {}
    for arm in ARMS:
        for r in run["arms"][arm]:
            recorded[(r["prompt"], r["seed"])] = r["tokens"]
    a.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = a.out / f"copy-map-{seed}-{a.variant}-t{temperature:g}.json"
    if target.exists():
        raise SystemExit(f"refusing to overwrite {target}")
    start = time.monotonic()
    writer = Writer(a.model, a.threads)
    writer.tok = TemplateProxy(writer.tok)
    draws = [token_seed(seed, "write", j) for j in range(a.draws)]
    rows, checked, reproduced = [], 0, 0
    for t in texts:
        prompt = build(a.variant, t["text"])
        first = first_step(writer, prompt, temperature, t["tokens"][0])
        out = writer.write([prompt] * len(draws), draws, limit, temperature)
        for j, r in enumerate(out):
            if (r["prompt"], r["seed"]) in recorded and a.variant == "base":
                checked += 1
                reproduced += recorded[(r["prompt"], r["seed"])] == r["tokens"]
            kick = next((k for k, (x, y) in enumerate(zip(r["tokens"], r["greedy_tokens"])) if x != y), None)
            rows.append(
                dict(
                    variant=a.variant,
                    temperature=temperature,
                    journal_seed=seed,
                    entry=t["label"],
                    entry_text=t["text"],
                    draw=j,
                    first=first,
                    copy_fraction=copy_fraction(r["text"], t["text"]),
                    departures=sum(x != y for x, y in zip(r["tokens"][8:], r["greedy_tokens"][8:])),
                    first_difference=kick,
                    **{k: r[k] for k in ("text", "prompt", "seed", "tokens", "greedy_tokens", "trace", "stopped")},
                )
            )
        print(round(time.monotonic() - start, 1), t["label"], "done", flush=True)
    with target.open("x", encoding="utf8") as f:
        f.write(canonical(rows) + "\n")
    print(f"wrote {target}")
    if a.variant == "base":
        print(f"replication of the journal's own (prompt, draw) pairs: {reproduced}/{checked} token-identical")
    analyze([target])


def analyze(paths):
    for path in paths:
        rows = json.loads(Path(path).read_text(encoding="utf8"))
        variant, temperature = rows[0]["variant"], rows[0]["temperature"]
        entries = list(dict.fromkeys(r["entry"] for r in rows))
        draws = sorted({r["draw"] for r in rows})
        cell = {(r["entry"], r["draw"]): r for r in rows}
        print(f"\n== {Path(path).name}: variant {variant}, temperature {temperature}, n={len(rows)} generations")
        print("   recited (#, copy >=0.9), partly (+), new writing (., copy <=0.1); columns are draws")
        mark = lambda c: "#" if c >= 0.9 else ("." if c <= 0.1 else "+")
        for e in entries:
            line = "".join(mark(cell[(e, d)]["copy_fraction"]) for d in draws)
            f = cell[(e, draws[0])]["first"]
            n_rec = sum(cell[(e, d)]["copy_fraction"] >= 0.9 for d in draws)
            print(
                f"   {e:>7} {line}  recited {n_rec:>2}/{len(draws)}  "
                f"P(first token = entry's first) {f['p_first_of_entry']:.2f}  top {f['top_token']!r} {f['p_top']:.2f}"
            )
        if len(entries) >= 4:
            def rank(v):
                order = sorted(range(len(v)), key=lambda i: v[i])
                out = [0.0] * len(v)
                i = 0
                while i < len(order):
                    j = i
                    while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                        j += 1
                    for k in range(i, j + 1):
                        out[order[k]] = (i + j) / 2
                    i = j + 1
                return out
            px = rank([cell[(e, draws[0])]["first"]["p_first_of_entry"] for e in entries])
            py = rank([sum(cell[(e, d)]["copy_fraction"] >= 0.9 for d in draws) for e in entries])
            mx, my = st.mean(px), st.mean(py)
            den = math.sqrt(sum((x - mx) ** 2 for x in px) * sum((y - my) ** 2 for y in py))
            if den:
                rho = sum((x - mx) * (y - my) for x, y in zip(px, py)) / den
                print(f"   first-token probability vs recited count across entries: Spearman {rho:+.3f} (n={len(entries)} entries)")
        per_draw = [sum(cell[(e, d)]["copy_fraction"] >= 0.9 for e in entries) for d in draws]
        print(f"   {'by draw':>7} {' '.join(map(str, per_draw))}  (of {len(entries)} entries)")
        recited = sum(r["copy_fraction"] >= 0.9 for r in rows)
        new = [r for r in rows if r["copy_fraction"] <= 0.1]
        print(f"   recited {recited}/{len(rows)}; new writing {len(new)}/{len(rows)}")
        if new:
            print(
                f"   new writing: departures median {st.median(r['departures'] for r in new)}, "
                f"first difference at token median {st.median(r['first_difference'] for r in new)}"
            )
        # what makes two traces alike? only new writing with a nonzero trace
        live = [r for r in new if any(flat(r["trace"]))]
        groups = dict(same_entry=[], same_draw=[], neither=[])
        overlap = dict(same_entry=[], same_draw=[], neither=[])
        for i in range(len(live)):
            for j in range(i + 1, len(live)):
                x, y = live[i], live[j]
                key = (
                    "same_entry"
                    if x["entry"] == y["entry"]
                    else ("same_draw" if x["draw"] == y["draw"] else "neither")
                )
                groups[key].append(cosine(flat(x["trace"]), flat(y["trace"])))
                dx = {k for k in range(8, min(len(x["tokens"]), len(y["tokens"]))) if x["tokens"][k] != x["greedy_tokens"][k]}
                dy = {k for k in range(8, min(len(x["tokens"]), len(y["tokens"]))) if y["tokens"][k] != y["greedy_tokens"][k]}
                overlap[key].append(len(dx & dy) / len(dx | dy) if dx | dy else 0.0)
        print("   raw-trace cosine between pairs of new writings:")
        for key, label in (
            ("same_entry", "same returned entry, different draw"),
            ("same_draw", "same draw, different returned entry"),
            ("neither", "different entry and draw"),
        ):
            v = groups[key]
            if len(v) >= 2:
                q = st.quantiles(v, n=4)
                print(
                    f"     {label:38} n={len(v):>4}  median {st.median(v):+.3f}  IQR {q[0]:+.3f} to {q[2]:+.3f}"
                    f"  shared departure positions (Jaccard) median {st.median(overlap[key]):.2f}"
                )
            else:
                print(f"     {label:38} n={len(v)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--analyze", nargs="+", type=Path)
    p.add_argument("--model", type=Path)
    p.add_argument("--journal", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--variant", choices=VARIANTS, default="base")
    p.add_argument("--draws", type=int, default=12)
    p.add_argument("--extra", type=int, default=3, help="post-fork new writings added to the five warm-ups")
    p.add_argument("--temperature", type=float, default=0.0, help="0 keeps the journal's temperature")
    p.add_argument("--threads", type=int, default=6)
    a = p.parse_args()
    if a.analyze:
        analyze(a.analyze)
    else:
        if not (a.model and a.journal and a.out):
            p.error("--model, --journal and --out are required to generate")
        generate(a)
