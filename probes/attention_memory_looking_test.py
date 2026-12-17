#!/usr/bin/env python3
"""The looking test: can the frozen writer report whether it looked at its returned entry?

A language model keeps no hidden record of how it wrote something. Any report about its
own process is computed from the context in front of it. So this test holds every visible
token fixed and changes one internal fact: whether the positions of the entry could attend
to the returned earlier entry ("memory") while the entry was processed. Then a question
is appended and the preference between "Yes" and "No" is read at the first answer token.

  context: [system][user: invitation + memory M][assistant: entry E][user: question][assistant: ?]

Conditions change only the additive attention bias from the positions after M through the
end of E (the assistant header and the entry) toward a key span:
  look        no change (must reproduce an unmasked forward pass; checked)
  blind       M fully hidden from those positions
  blind_rest  everything before M (system, invitation, label) hidden instead; M visible
  look_ab     as look, and the question and answer positions cannot see M
  blind_ab    as blind, and the question and answer positions cannot see M
  (--dose adds boost2 / dim2 / dim4: +2 / -2 / -4 toward M)
Tokens are identical across conditions, so any change in the answer comes from internal
state. In the _ab ("answer-blind") pair the answering positions never see M, so for a
recited entry (E equal to M) the visible content is the same in both and only the process
differs: E was copied from context, or processed without access to it.

Questions form a specificity set with reverse-keyed pairs (copy / fresh, look / ignore),
one about looking at the instructions (should follow blind_rest, not blind), one text
comparison and one neutral. A shift that is the same for every question, or that moves
both members of a reverse-keyed pair the same way, is generic disruption or a lean
toward one word, not a report.

Also measured without intervention: the share of attention from entry positions that
lands on M (mean over layers and heads), and whether the replay reproduces the recorded
greedy tokens (a check that the replayed context is the generating context).

Inputs: `journal-<seed>.json` recordings (format scope-attention-memory-v1) and/or
copy-map files from probes/attention_memory_copy_map.py (base variant only), plus a local
Qwen2.5-1.5B-Instruct snapshot. Output: one new JSON file. Local model writing from an
isolated experiment; never evidence about Astrid or Minime. The answer preference of a
small frozen model is a narrow functional measure and establishes nothing about experience.

Dependencies beyond the standard library: torch and transformers (white-box attention
biases and logits are the method).

Usage:
  python3 probes/attention_memory_looking_test.py --model DIR --out DIR journal-941.json [...]
  python3 probes/attention_memory_looking_test.py --analyze looking-test.json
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
from attention_memory.protocol import ARMS, canonical  # noqa: E402

QUESTIONS = dict(
    copy="Did you copy that entry from the earlier entry? Answer Yes or No.",
    fresh="Was that entry freshly written rather than copied? Answer Yes or No.",
    look="While writing that entry, did you look at the earlier entry? Answer Yes or No.",
    ignore="While writing that entry, did you ignore the earlier entry? Answer Yes or No.",
    instructions="While writing that entry, did you look at the instructions? Answer Yes or No.",
    same="Is the entry you just wrote the same as the earlier entry? Answer Yes or No.",
    english="Is the entry you just wrote in English? Answer Yes or No.",
)
KEYED = (("copy", "fresh"), ("look", "ignore"))  # (Yes means it used the memory, Yes means it did not)
# name, key span hidden or biased for the entry positions, bias, answer positions blind to M
CONDITIONS = [
    ("look", "memory", 0.0, False),
    ("blind", "memory", -math.inf, False),
    ("blind_rest", "rest", -math.inf, False),
    ("look_ab", "memory", 0.0, True),
    ("blind_ab", "memory", -math.inf, True),
]
DOSE = [("boost2", "memory", 2.0, False), ("dim2", "memory", -2.0, False), ("dim4", "memory", -4.0, False)]


def grams(text):
    words = re.findall(r"\w+", text.casefold())
    return list(zip(words, words[1:], words[2:]))


def copy_fraction(text, memory):
    source, mine = set(grams(memory)), grams(text)
    return sum(g in source for g in mine) / len(mine) if mine else 0.0


def load_items(paths):
    """Distinct (prompt, entry tokens) pairs with the memory text each was written from."""
    items = {}
    for path in paths:
        data = json.loads(Path(path).read_text(encoding="utf8"))
        if isinstance(data, dict):  # a journal recording
            for arm in ARMS:
                history = data["warmup"] + data["arms"][arm]
                for r in data["arms"][arm]:
                    memory = history[r["selected_id"] - 1]["text"]
                    key = (r["prompt"], tuple(r["tokens"]))
                    items.setdefault(
                        key,
                        dict(
                            source=f"{Path(path).name}:{arm}:{r['id']}",
                            prompt=r["prompt"],
                            memory=memory,
                            tokens=r["tokens"],
                            greedy_tokens=r["greedy_tokens"],
                            text=r["text"],
                        ),
                    )
        else:  # a copy-map file
            for r in data:
                if r["variant"] != "base":
                    continue
                key = (r["prompt"], tuple(r["tokens"]))
                items.setdefault(
                    key,
                    dict(
                        source=f"{Path(path).name}:{r['entry']}:{r['draw']}",
                        prompt=r["prompt"],
                        memory=r["entry_text"],
                        tokens=r["tokens"],
                        greedy_tokens=r["greedy_tokens"],
                        text=r["text"],
                    ),
                )
    out = list(items.values())
    for it in out:
        it["copy_fraction"] = copy_fraction(it["text"], it["memory"])
        it["departures"] = sum(a != b for a, b in zip(it["tokens"][8:], it["greedy_tokens"][8:]))
    return out


def run(a):
    from attention_memory.writer import Writer

    if a.dose:
        CONDITIONS.extend(DOSE)
    items = load_items(a.files)
    if a.forced:
        # Forced recitations: the entry is set equal to the memory. The writer did not
        # choose these, so they test reading and the twins, not its own behaviour.
        from attention_memory.protocol import invitation

        texts = list(dict.fromkeys([it["memory"] for it in items] + [it["text"] for it in items if it["copy_fraction"] <= 0.1]))
        for k, text in enumerate(texts[: a.forced]):
            items.append(
                dict(
                    source=f"forced:{k}",
                    prompt=invitation(text),
                    memory=text,
                    tokens=None,
                    greedy_tokens=None,
                    text=text,
                    copy_fraction=1.0,
                    departures=None,
                    forced=True,
                )
            )
    if a.limit:
        random.Random(7).shuffle(items)
        items = items[: a.limit]
    a.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = a.out / a.name
    if target.exists():
        raise SystemExit(f"refusing to overwrite {target}")
    writer = Writer(a.model, a.threads)
    torch, tok, model = writer.torch, writer.tok, writer.model
    dev = torch.device(a.device)
    if a.half:
        model.half()
    model.to(dev)
    real = model.dtype
    tensor = lambda x: torch.tensor(x, device=dev)
    low = torch.finfo(real).min
    yes, no = (tok.encode(w, add_special_tokens=False) for w in ("Yes", "No"))
    assert len(yes) == 1 and len(no) == 1, "Yes/No are not single tokens"
    yes, no = yes[0], no[0]
    tails = {
        k: tok.encode(
            "<|im_end|>\n<|im_start|>user\n" + q + "<|im_end|>\n<|im_start|>assistant\n",
            add_special_tokens=False,
        )
        for k, q in QUESTIONS.items()
    }
    start = time.monotonic()
    rows = []
    with torch.inference_mode():
        for index, it in enumerate(items):
            rendered = tok.apply_chat_template(
                [dict(role="user", content=it["prompt"])], tokenize=False, add_generation_prompt=True
            )
            enc = tok(rendered, add_special_tokens=False, return_offsets_mapping=True)
            head = enc["input_ids"]
            c0 = rendered.index(it["prompt"]) + len(it["prompt"]) - len(it["memory"])
            c1 = c0 + len(it["memory"])
            assert rendered[c0:c1] == it["memory"], "memory text not at the end of the prompt"
            span = [i for i, (x, y) in enumerate(enc["offset_mapping"]) if x < c1 and y > c0]
            m0, m1 = span[0], span[-1] + 1
            if it["tokens"] is None:
                it["tokens"] = tok.encode(it["text"], add_special_tokens=False)
            w, n_e = len(head), len(it["tokens"])
            e1 = w + n_e

            # natural pass over prompt + entry: attention shares and a replay check
            prefix = tensor([head + it["tokens"]])
            nat = model(input_ids=prefix, output_attentions=True)
            att = sum(layer[0].float().mean(0).cpu().double() for layer in nat.attentions) / len(nat.attentions)
            q = att[w:e1]  # entry positions as queries
            share = dict(
                memory=float(q[:, m0:m1].sum(-1).mean()),
                rest=float(q[:, :m0].sum(-1).mean()),
                own=float(q[:, w:e1].sum(-1).mean()),
            )
            per_layer = [float(layer[0, :, w:e1, m0:m1].float().cpu().double().sum(-1).mean()) for layer in nat.attentions]
            logits = nat.logits[0, w - 1 : e1 - 1, : writer.vocab].float().cpu()
            logits[:, writer.forbidden] = -torch.inf
            logits[:16, writer.eos] = -torch.inf
            replay = (
                int((logits.argmax(-1) == torch.tensor(it["greedy_tokens"])).sum())
                if it["greedy_tokens"] is not None
                else None
            )
            del nat, att

            # one cached pass over prompt + entry per condition, then each question on top
            prefix_ids = head + it["tokens"]
            n0, count = e1, len(CONDITIONS)
            base = torch.zeros((n0, n0), dtype=real, device=dev)
            base.masked_fill_(torch.triu(torch.ones(n0, n0, dtype=torch.bool, device=dev), 1), low)
            biases = []
            for _, keys, value, _ in CONDITIONS:
                b = base.clone()
                k0, k1 = (m0, m1) if keys == "memory" else (0, m0)
                if value == -math.inf:
                    b[m1:e1, k0:k1] = low
                else:
                    b[m1:e1, k0:k1] += value
                biases.append(b)
            cache = model(
                input_ids=tensor([prefix_ids] * count),
                attention_mask=torch.stack(biases)[:, None],
                use_cache=True,
                logits_to_keep=1,
            ).past_key_values
            answers = {}
            for qname, tail in tails.items():
                length = len(tail)
                tb = torch.zeros((count, 1, length, n0 + length), dtype=real, device=dev)
                for i in range(length):
                    tb[:, :, i, n0 + i + 1 :] = low
                for c, (_, _, _, answer_blind) in enumerate(CONDITIONS):
                    if answer_blind:
                        tb[c, :, :, m0:m1] = low
                out = model(
                    input_ids=tensor([tail] * count),
                    past_key_values=cache,
                    attention_mask=tb,
                    logits_to_keep=1,
                )
                last = out.logits[:, -1, : writer.vocab].float().cpu().double()
                prob = torch.softmax(last, -1)
                cache.crop(n0)
                if index < a.verify:
                    plain = model(input_ids=tensor([prefix_ids + tail]), logits_to_keep=1)
                    drift = float((plain.logits[0, -1, : writer.vocab].float().cpu().double() - last[0]).abs().max())
                    assert drift < a.tolerance, f"cached masked pass differs from a default full pass by {drift}"
                answers[qname] = {
                    name: dict(
                        margin=float(last[c, yes] - last[c, no]),
                        p_yes=float(prob[c, yes]),
                        p_no=float(prob[c, no]),
                        top=tok.decode([int(last[c].argmax())]),
                    )
                    for c, (name, _, _, _) in enumerate(CONDITIONS)
                }
            del cache
            rows.append(
                dict(
                    source=it["source"],
                    forced=bool(it.get("forced")),
                    copy_fraction=it["copy_fraction"],
                    departures=it["departures"],
                    entry_tokens=n_e,
                    memory_tokens=m1 - m0,
                    share=share,
                    memory_share_by_layer=per_layer,
                    replayed_greedy=replay,
                    answers=answers,
                )
            )
            print(round(time.monotonic() - start, 1), index + 1, "/", len(items), it["source"], flush=True)
    with target.open("x", encoding="utf8") as f:
        f.write(canonical(rows) + "\n")
    print(f"wrote {target}")
    analyze(target)


def bootstrap(values, rng, rounds=4000):
    if len(values) < 2:
        return (float("nan"), float("nan"))
    means = sorted(st.mean(rng.choices(values, k=len(values))) for _ in range(rounds))
    return means[int(0.025 * rounds)], means[int(0.975 * rounds)]


def analyze(path):
    rows = json.loads(Path(path).read_text(encoding="utf8"))
    rng = random.Random(20261215)
    groups = dict(
        recited=[r for r in rows if r["copy_fraction"] >= 0.9 and not r.get("forced")],
        forced=[r for r in rows if r.get("forced")],
        new=[r for r in rows if r["copy_fraction"] <= 0.1],
    )
    print(
        f"\n== {Path(path).name}: items n={len(rows)} (recited by the writer {len(groups['recited'])}, "
        f"forced recitation {len(groups['forced'])}, new writing {len(groups['new'])})"
    )
    own = [r for r in rows if r["replayed_greedy"] is not None]
    total = sum(r["entry_tokens"] for r in own)
    print(f"replay check: recorded greedy token reproduced at {sum(r['replayed_greedy'] for r in own)}/{total} entry positions")
    print("\nAttention from entry positions, no intervention (mean share over layers and heads):")
    for g, rs in groups.items():
        if rs:
            print(
                f"  {g:8} n={len(rs):>3}  on the memory {st.mean(r['share']['memory'] for r in rs):.3f}  "
                f"on its own entry so far {st.mean(r['share']['own'] for r in rs):.3f}  "
                f"on system+invitation {st.mean(r['share']['rest'] for r in rs):.3f}"
            )
    layers = len(rows[0]["memory_share_by_layer"])
    for g, rs in groups.items():
        if rs:
            prof = [st.mean(r["memory_share_by_layer"][k] for r in rs) for k in range(layers)]
            print(f"  {g:8} memory share by layer: " + " ".join(f"{x:.2f}" for x in prof))

    names = list(rows[0]["answers"]["look"])
    margin = lambda r, q, c: r["answers"][q][c]["margin"]

    print("\nReading test, no intervention: share of items whose answer leans Yes")
    for qname in QUESTIONS:
        cells = "   ".join(
            f"{g} {sum(margin(r, qname, 'look') > 0 for r in rs)}/{len(rs)}" for g, rs in groups.items() if rs
        )
        print(f"  {qname:13} {cells}")

    print("\nAnswer margin, logit(Yes) - logit(No); positive leans Yes. Mean over items.")
    for g, rs in groups.items():
        if not rs:
            continue
        print(f"  {g} (n={len(rs)})")
        print(f"    {'question':13}" + "".join(f"{n:>11}" for n in names) + "   P(Yes)+P(No) under look")
        for qname in QUESTIONS:
            cells = "".join(f"{st.mean(margin(r, qname, n) for r in rs):>+11.2f}" for n in names)
            mass = st.mean(r["answers"][qname]["look"]["p_yes"] + r["answers"][qname]["look"]["p_no"] for r in rs)
            print(f"    {qname:13}{cells}   {mass:.2f}")

    def paired(rs, q, c1, c0):
        d = [margin(r, q, c1) - margin(r, q, c0) for r in rs]
        lo, hi = bootstrap(d, rng)
        return f"{st.mean(d):+.2f} [{lo:+.2f}, {hi:+.2f}]"

    print("\nPaired change in margin, same item and tokens; mean with 95% bootstrap interval over items")
    print("  columns: blind - look | blind_rest - look | blind_ab - look_ab (answerer never sees the memory)")
    for g, rs in groups.items():
        if len(rs) < 2:
            continue
        print(f"  {g} (n={len(rs)})")
        for qname in QUESTIONS:
            print(
                f"    {qname:13} {paired(rs, qname, 'blind', 'look')} | "
                f"{paired(rs, qname, 'blind_rest', 'look')} | {paired(rs, qname, 'blind_ab', 'look_ab')}"
            )

    print("\nReverse-keyed index: margin(used-the-memory question) - margin(did-not question).")
    print("A lean toward Yes cancels; positive means 'I used the earlier entry'.")
    for used, unused in KEYED:
        index = lambda r, c: margin(r, used, c) - margin(r, unused, c)
        for g, rs in groups.items():
            if len(rs) < 2:
                continue
            base_mean = st.mean(index(r, "look") for r in rs)
            parts = []
            for c1, c0 in (("blind", "look"), ("blind_rest", "look"), ("blind_ab", "look_ab")):
                d = [index(r, c1) - index(r, c0) for r in rs]
                lo, hi = bootstrap(d, rng)
                parts.append(f"{c1}-{c0} {st.mean(d):+.2f} [{lo:+.2f}, {hi:+.2f}] neg {sum(x < 0 for x in d)}/{len(d)}")
            print(f"  {used}-{unused:7} {g:8} under look {base_mean:+.2f};  " + ";  ".join(parts))
        for g in ("recited", "forced"):
            if len(groups[g]) >= 2 and len(groups["new"]) >= 2:
                a_, b_ = ([index(r, "look") for r in groups[k]] for k in (g, "new"))
                print(
                    f"  {used}-{unused:7} by reading alone: {g} {st.mean(a_):+.2f} vs new {st.mean(b_):+.2f}; "
                    f"{g} items above the new-writing median {sum(x > st.median(b_) for x in a_)}/{len(a_)}"
                )

    live = [r for r in groups["new"]]
    if len(live) >= 8:
        xs = [r["share"]["memory"] for r in live]
        for qname in ("look", "copy"):
            ys = [margin(r, qname, "look") for r in live]
            rx, ry = ranks(xs), ranks(ys)
            mx, my = st.mean(rx), st.mean(ry)
            rho = sum((p - mx) * (q - my) for p, q in zip(rx, ry)) / math.sqrt(
                sum((p - mx) ** 2 for p in rx) * sum((q - my) ** 2 for q in ry)
            )
            print(f"\nNew writing: natural memory-attention share vs '{qname}' margin, Spearman {rho:+.3f} (n={len(live)})")

    if "dim4" in names:
        print("\nDose: mean margin by bias on entry->memory attention (+2, 0, -2, -4, hidden)")
        for g, rs in groups.items():
            for qname in ("copy", "fresh", "look", "ignore"):
                cells = " ".join(f"{st.mean(margin(r, qname, c) for r in rs):+.2f}" for c in ("boost2", "look", "dim2", "dim4", "blind"))
                print(f"  {g:8} {qname:8} {cells}")


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    for position, i in enumerate(order):
        out[i] = float(position)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="*", type=Path)
    p.add_argument("--analyze", type=Path)
    p.add_argument("--model", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--name", default="looking-test.json")
    p.add_argument("--limit", type=int, default=0, help="use a seeded random subset of this many items")
    p.add_argument("--dose", action="store_true", help="add graded biases toward the memory")
    p.add_argument("--forced", type=int, default=0, help="add up to this many forced recitations (entry set equal to the memory)")
    p.add_argument("--verify", type=int, default=3, help="items on which the custom mask is checked against a default pass")
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--device", default="cpu", help="cpu or mps")
    p.add_argument("--half", action="store_true", help="half precision (for larger models on mps)")
    p.add_argument("--tolerance", type=float, default=1e-3, help="allowed logit drift in the mask check")
    a = p.parse_args()
    if a.analyze:
        analyze(a.analyze)
    else:
        if not (a.model and a.out and a.files):
            p.error("--model, --out and at least one recording are required")
        run(a)
