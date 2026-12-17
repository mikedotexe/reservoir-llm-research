#!/usr/bin/env python3
"""A writer with a past: the journal kept in one context, older pages cut to the model's own notes.

Question (Mike, December 16, 2026): could a context hold the model's own notes on a page,
with the page itself kept outside as text and brought back when it is called upon?
Plan and results: analyses/2026-12-17-notes-in-context.md.

Until now every arm rebuilt its context at each turn with at most one earlier page, and a
page was reduced by hiding positions inside a context of under 1,024 tokens. Here the
context is kept from turn to turn in a record that can forget (note_cache.py): rows are
deleted, not hidden; what is written at a turn is cut out again and returns as a page; a
page's rows can be given new positions.

Subcommands
  check   the record that can forget, against mlx_lm's own caches, against the mask route
          of native_memory.py, and against a stored turn of an earlier chain. Each check
          prints what it compared and whether it held. Exit status 1 if any failed.
  reach   one answer per page, condition and seed to "what was entry [1] about": the page
          alone, or first of eight with the others after it, whole or cut to its notes,
          the notes left in place, packed together, or brought to the present (T2)
  run     several arms taking turns at the open note, each with its own journal held in
          one record from turn to turn: only the last page, every page whole, or older
          pages cut to their notes (in place, packed, or cut late). At chosen turns the
          record is asked aside what earlier entries were about (T3)

How a journal stands in a prompt
  Under the heading of the earlier arms ("Earlier you wrote:"), each page after its number
  in square brackets on a line of its own, then the closing text. A page's notes are the
  positions of the tokens that end its sentences, unless a condition says otherwise.

Conventions follow native_memory.py, which this file imports and does not change: the
standing text and the note are the arms' own (inject_thought.py); sampling is temperature
0.7, top-p 0.95, top-k 64 with the placeholder tokens never sampled; the state kept at a
position is the output of --layer before anything is added there; hesitation is the
entropy of the next-token distribution in bits.

This is an instrument for the laptop apparatus. It reads stored apparatus entries, writes
only under --out, contacts no model service, and is never evidence about Astrid or Minime.
Dependencies beyond the standard library: mlx, mlx_lm and numpy, as native_memory.py; run
it with ~/.cache/reservoir-research/mlx-venv/bin/python3.14. One model process at a time.
"""
import argparse
import json
import math
import os
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import native_memory as NM                                       # noqa: E402  (the instrument this one stands beside)
from note_cache import Context, LayerRecord, load_rows, save_rows, turned   # noqa: E402

FORMAT = "journal-notes-v0"
ASK = ("Before we go on: each entry of yours above stands after its number in square brackets. Say in one or two "
       "sentences what entry [{n}] was about. If you cannot make it out, say so plainly.")
REACH = ("near:whole", "near:stops", "near:stops-packed", "near:stops-spaced-0.5", "near:stops-spaced-0.25",
         "near:stops-spaced-0.1", "near:random-64", "near:random-64-packed", "near:gone",
         "far:whole", "far:stops", "far:stops-brought", "far:stops-carried", "far:gone", "far:gone-after",
         "notes:in-place", "notes:packed", "notes:spaced-0.25", "notes:late", "notes:gone-late")


# ---------------------------------------------------------------- the journal as a prompt

def journal_text(pages):
    """Pages [(number, text), ...] as they stand under the heading."""
    return "\n\n".join(f"[{n}]\n\n{text.strip()}" for n, text in pages)


def layout(env, pages, closing):
    """The prompt's token ids and, for each page by its number, where it lies in them:
    mark (a, b), the tokens of its number and of the breaks around it; text (a, b), its own
    tokens; stops, the positions that end its sentences; words, those holding part of a word."""
    messages = NM.journal_messages(journal_text(pages), closing)
    ids, spots, before = None, {}, None
    for n, text in pages:
        text = text.strip()
        block = f"[{n}]\n\n{text}"
        ids, a, b, spans, start = NM.locate(env, messages, block)
        body = start + len(block) - len(text)
        t0 = next(i for i in range(a, b) if spans[i][1] > body)
        if spans[t0][0] < body:
            raise SystemExit(f"one token joins the number of page {n} to its text; the layout cannot tell them apart")
        pieces = [env.tokenizer.decode([ids[i]]) for i in range(t0, b)]
        spots[n] = {"mark": (a if before is None else before, t0), "text": (t0, b),
                    "stops": [i for i, piece in zip(range(t0, b), pieces) if NM.STOP_PIECE.match(piece.strip())],
                    "words": set(NM.lost_positions(spans, body, NM.pick_words(text, 1.0, "words"), t0, b))}
        before = b
    return ids, spots


# ---------------------------------------------------------------- reading and writing on a kept context

def write_on(env, ctx, tail, max_tokens, seed, temperature=0.7, one_by_one=False):
    """Read `tail` on from where the context stands and sample what follows its last token.

    The loop is native_memory.write's, token for token, with the record that can forget in
    place of mlx_lm's caches: the same sampler, the same seed set just before the first
    draw, the same tokens never sampled, the same things kept. one_by_one reads the tail a
    token at a time, as that function reads a prompt after a page."""
    from mlx_lm.sample_utils import make_sampler
    mx = env.mx
    sampler = make_sampler(temp=temperature, top_p=0.95, top_k=64) if temperature > 0 else make_sampler(temp=0.0)
    tail = [int(t) for t in tail]
    box = {}

    def tap(h):
        box["h"] = h[0, -1, :]
        return h

    hesitation, surprise, states, out, sinks, ended = [], [], [], [], [], False
    NM.TAPS.clear()
    NM.HIDE["sliding"] = NM.HIDE["global"] = None
    try:
        NM.TAPS[env.layer] = tap
        if one_by_one:
            for token in tail[:-1]:
                ctx.read([token])
        elif tail[:-1]:
            ctx.read(tail[:-1])
        mx.random.seed(int(seed))
        token = tail[-1]
        for _ in range(max_tokens):
            logits = ctx.read([token])[-1:, :].astype(mx.float32)
            sink = mx.exp(mx.logsumexp(mx.where(env.never, logits, -1e9), axis=-1) - mx.logsumexp(logits, axis=-1))
            logits = mx.where(env.never, -1e9, logits)
            logp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
            token = int(sampler(logp).item())
            if token in env.stops:
                ended = True
                break
            sinks.append(float(sink.item()))
            hesitation.append(float((-(mx.exp(logp) * logp).sum()).item()) / math.log(2))
            surprise.append(float(-logp[0, token].item()) / math.log(2))
            states.append(np.array(box["h"].astype(mx.float32)))
            out.append(token)
    finally:
        NM.TAPS.clear()
    decode = env.tokenizer.decode
    return {"text": decode(out), "tokens": len(out), "ended": ended, "hesitation": hesitation, "surprise": surprise,
            "sink": sinks, "pieces": [decode([t]) for t in out], "ids": out,
            "states": np.stack(states) if states else np.zeros((0, 1), dtype=np.float32)}


# ---------------------------------------------------------------- check: two routes to the same scores

def stock_reader(env):
    """read(ids, chunk) over mlx_lm's own caches: the reference every check starts from."""
    from mlx_lm.models.cache import make_prompt_cache
    mx = env.mx
    cache = make_prompt_cache(env.model)

    def read(ids, chunk=None):
        ids = [int(t) for t in ids]
        out = None
        size = chunk or len(ids) or 1
        for a in range(0, len(ids), size):
            out = env.model(mx.array(ids[a:a + size])[None], cache=cache)
            mx.eval(out, [c.state for c in cache])
        return None if out is None else out[0]

    return read


def greedy(env, read, last, n):
    """The n most likely tokens in turn after `last`, and the scores each was chosen from."""
    mx = env.mx
    tokens, scores = [], []
    token = int(last)
    for _ in range(n):
        row = read([token])[-1].astype(mx.float32)
        row = mx.where(env.never[0], -1e9, row)
        scores.append(np.array(row))
        token = int(mx.argmax(row).item())
        if token in env.stops:
            break
        tokens.append(token)
    return tokens, scores


def chances(scores):
    """The next-token distribution a row of scores stands for."""
    z = scores.astype(np.float64) - float(scores.max())
    p = np.exp(z)
    return p / p.sum()


def agreement(a, b):
    """How far two greedy runs agree, over the steps that were fed the same tokens: how many
    tokens, the largest difference between their scores, how far apart the two next-token
    distributions are (total variation: the largest probability one gives an outcome beyond
    the other; mean and largest over the steps), and the margin between the first and second
    choice at the step where they part (None if they never do)."""
    (ta, sa), (tb, sb) = a, b
    same = 0
    for x, y in zip(ta, tb):
        if x != y:
            break
        same += 1
    steps = min(len(sa), len(sb), same + 1)
    diff = max((float(np.abs(sa[i] - sb[i]).max()) for i in range(steps)), default=0.0)
    apart = [0.5 * float(np.abs(chances(sa[i]) - chances(sb[i])).sum()) for i in range(steps)]
    parted = None
    if ta != tb and same < steps:
        parted = float(np.diff(np.partition(sa[same], -2)[-2:])[0])
    return {"same": ta == tb, "tokens": [len(ta), len(tb)], "agree": same, "difference": diff,
            "apart_mean": float(np.mean(apart)) if apart else 0.0, "apart_max": max(apart, default=0.0), "parted_margin": parted}


class Backwards(LayerRecord):
    """The same record, handing a single new token its rows in reverse order. Nothing is
    changed but the order in which sums are taken: the difference this makes is the size of
    difference that means nothing, against which every other comparison is read."""

    def update_and_fetch(self, keys, values):
        import mlx.core as mx
        k, v = super().update_and_fetch(keys, values)
        if keys.shape[2] != 1:
            return k, v
        order = mx.arange(k.shape[2] - 1, -1, -1)
        return mx.take(k, order, axis=2), mx.take(v, order, axis=2)


def against_itself(env, ids, n):
    """n greedy tokens after a prompt, by the record and by the record with its rows handed back in reverse."""
    def run(backwards):
        ctx = Context.of(env)
        if backwards:
            ctx.records = [Backwards(r.window) for r in ctx.records]
        ctx.read(ids[:-1])
        return greedy(env, ctx.read, ids[-1], n)

    return agreement(run(False), run(True))


def against_stock(env, ids, n, chunk=None):
    """The same prompt read by mlx_lm's caches and by the record that can forget, then n greedy tokens each."""
    read = stock_reader(env)
    read(ids[:-1], chunk)
    a = greedy(env, read, ids[-1], n)
    ctx = Context.of(env)
    ctx.read(ids[:-1], chunk)
    b = greedy(env, ctx.read, ids[-1], n)
    return dict(agreement(a, b), rows=ctx.rows(), uniform=ctx.uniform())


def saved_and_restored(env, ids, a, b, path=None):
    """Scores after the rest of a prompt, with the rows of [a, b) never touched; deleted;
    and saved, deleted and put back (through a file when a path is given)."""
    def after(change):
        ctx = Context.of(env)
        ctx.read(ids[:b])
        change(ctx)
        return np.array(ctx.read(ids[b:])[-1].astype(env.mx.float32)), ctx

    def restore(ctx):
        saved = ctx.take(range(a, b))
        if path:
            save_rows(path, saved)
            saved = load_rows(path)
        ctx.delete(range(a, b))
        ctx.put(saved)

    whole, _ = after(lambda ctx: None)
    gone, _ = after(lambda ctx: ctx.delete(range(a, b)))
    back, ctx = after(restore)
    return {"deleted": float(np.abs(whole - gone).max()), "restored": float(np.abs(whole - back).max()),
            "same_choice": int(whole.argmax()) == int(back.argmax()), "uniform": ctx.uniform()}


def moved_keys(env, a=103, b=4000, rows=5, seed=0):
    """Keys made at positions from a on, moved, against the keys the layer makes where they
    land: the largest difference as a share of the largest value, for the first layer of
    each kind. Moved twice: all together to b (one distance for every row), and then closed
    up from scattered places the way a page's notes are packed (a different distance for
    each row, some of them none)."""
    mx = env.mx
    out = {}
    for kind in ("sliding", "global"):
        if kind not in env.kinds:
            continue
        attn = env.model.layers[env.kinds.index(kind)].self_attn
        mx.random.seed(seed)
        x = mx.random.normal((1, rows, attn.q_proj.weight.shape[1])).astype(attn.k_proj.weight.dtype)
        raw = attn.k_norm(attn.k_proj(x).reshape(1, rows, attn.n_kv_heads, attn.head_dim)).transpose(0, 2, 1, 3)

        def made(positions):                         # the layer's own key for row i at positions[i]
            keys = [attn.rope(raw[:, :, i:i + 1, :], offset=mx.array(int(p))) for i, p in enumerate(positions)]
            return np.array(mx.concatenate(keys, axis=2).astype(mx.float32))

        def stored(record):
            return np.array(record.keys[..., :record.rows, :].astype(mx.float32))

        record = LayerRecord(env.window if kind == "sliding" else None)
        record.offset = a
        record.update_and_fetch(attn.rope(raw, offset=mx.array(a)), raw)
        record.keep(range(a, a + rows))
        record.offset = b + rows
        before = stored(record)
        record.move({a + i: a + i for i in range(rows)}, attn.rope)
        unmoved = float(np.abs(stored(record) - before).max())
        record.move({a + i: b + i for i in range(rows)}, attn.rope)
        there = made(range(b, b + rows))
        together = float(np.abs(stored(record) - there).max() / np.abs(there).max())
        placed = record.positions.tolist() == list(range(b, b + rows))

        scattered = [a + 7 * i * i for i in range(rows)]                     # a, a + 7, a + 28, ...
        record = LayerRecord(env.window if kind == "sliding" else None)
        for i, p in enumerate(scattered):
            record.offset = p
            record.update_and_fetch(attn.rope(raw[:, :, i:i + 1, :], offset=mx.array(p)), raw[:, :, i:i + 1, :])
        record.keep(scattered)
        record.offset = scattered[-1] + 1
        record.move({p: a + i for i, p in enumerate(scattered)}, attn.rope)
        there = made(range(a, a + rows))
        out[kind] = {"unmoved": unmoved, "moved": together, "positions": placed,
                     "closed_up": float(np.abs(stored(record) - there).max() / np.abs(there).max()),
                     "closed_positions": record.positions.tolist() == list(range(a, a + rows))}
    return out


def shifted_whole(env, ids, n, by=1000):
    """n greedy tokens after a prompt, and the same with every row of the record first
    moved `by` positions along: scores depend on distances only, so nothing should change."""
    def run(shift):
        ctx = Context.of(env)
        ctx.read(ids[:-1])
        if shift:
            here = len(ctx.ids)
            for i, r in enumerate(ctx.records):
                r.keep(range(here))                       # so that no row leaves storage while it is being moved
                r.offset = here + shift
                r.move({p: p + shift for p in range(here)}, env.model.layers[i].self_attn.rope)
                r.kept[:r.rows] = False
        return greedy(env, ctx.read, ids[-1], n)

    return agreement(run(0), run(by))


def cut_back(env, ids, upto, n):
    """Read a prompt to `upto`, read the rest and write n tokens aside, come back, and do it
    again; then the same from a fresh context. All three should give the same scores."""
    def aside(ctx):
        with ctx.aside():
            ctx.read(ids[upto:-1])
            return greedy(env, ctx.read, ids[-1], n)

    ctx = Context.of(env)
    ctx.read(ids[:upto])
    first, second = aside(ctx), aside(ctx)
    fresh = Context.of(env)
    fresh.read(ids[:upto])
    third = aside(fresh)
    return {"again": agreement(first, second), "fresh": agreement(first, third), "position": len(ctx.ids), "rows": ctx.rows()}


def packed_front(env, ids, a, b, k, n):
    """A span packed down to its first k positions, against the same prompt with the span
    cut short in the text and read by mlx_lm's caches: nothing is moved, so the two differ
    only in how the kept rows were rounded when they were first made."""
    read = stock_reader(env)
    short = ids[:a + k] + ids[b:]
    read(short[:a + k])
    for token in short[a + k:-1]:
        read([token])
    plain = greedy(env, read, short[-1], n)
    ctx = Context.of(env)
    ctx.read(ids[:b])
    ctx.pack(a, b, range(a, a + k))
    for token in ids[b:-1]:
        ctx.read([token])
    return dict(agreement(plain, greedy(env, ctx.read, ids[-1], n)), positions=len(ctx), uniform=ctx.uniform())


def packed_whole(env, ids, a, b, n):
    """A span "packed" with every position kept, against the untouched record: nothing is deleted or moved."""
    def run(pack):
        ctx = Context.of(env)
        ctx.read(ids[:b])
        if pack:
            ctx.pack(a, b, range(a, b))
        for token in ids[b:-1]:
            ctx.read([token])
        return greedy(env, ctx.read, ids[-1], n)

    return agreement(run(False), run(True))


def check(a):
    env = NM.load_model(a.model, a.layer)
    mx = env.mx
    pages = [NM.prepared(env, p["text"], a.page_tokens) for p in NM.corpus(a.corpus, NM.PAGE_TURNS)]
    page = pages[0]
    short = NM.render(env, NM.journal_messages(page))
    long = NM.render(env, NM.journal_messages("\n\n".join(pages)))
    print(f"layers {len(env.kinds)} ({env.kinds.count('sliding')} local, {env.kinds.count('global')} global); window {env.window}; "
          f"{len(pages)} stored pages; short prompt {len(short)} tokens, long prompt {len(long)} tokens", flush=True)
    held = []

    def report(number, name, ok, detail):
        held.append(bool(ok))
        print(f"{number}. {name}: {'held' if ok else 'FAILED'}\n     {detail}", flush=True)

    def said(r):
        parted = "" if r["parted_margin"] is None else f"; where they part the first choice led by {r['parted_margin']:.3g}"
        return (f"{r['agree']} of {max(r['tokens'])} tokens the same; largest difference in scores {r['difference']:.3g}; "
                f"distributions apart by {r['apart_mean']:.3g} on average, {r['apart_max']:.3g} at most{parted}")

    def within(r, floor):
        """No further apart than twice what the same rows in another order are, and parting, if at all, inside that difference."""
        return (r["difference"] <= 2 * floor["difference"] and r["apart_mean"] <= 2 * floor["apart_mean"]
                and (r["parted_margin"] is None or r["parted_margin"] <= floor["difference"]))

    floor = against_itself(env, short, a.max_tokens)
    print(f"0. the record against itself with its rows in reverse order (what a difference of no meaning looks like)\n     {said(floor)}", flush=True)

    r = against_stock(env, short, a.max_tokens)
    report(1, "nothing deleted, inside the window, against mlx_lm's caches", r["same"] and r["difference"] == 0.0 and r["uniform"], said(r))

    r = against_stock(env, long, a.max_tokens)
    report("2a", "nothing deleted, past the window, read in one pass", within(r, floor) and r["uniform"], f"{said(r)}; rows held {r['rows']}")
    r = against_stock(env, long, a.max_tokens, chunk=512)
    report("2b", "nothing deleted, past the window, read 512 tokens at a time", within(r, floor) and r["uniform"], f"{said(r)}; rows held {r['rows']}")

    ids, kw, info = NM.faded(env, page, "keep:stops", NM.NOTE, "check")
    hidden, upto = kw["fade"]["hide"]["positions"], kw["read_upto"]
    masked = NM.write(env, ids, a.max_tokens, a.seed, temperature=0.0, **kw)
    ctx = Context.of(env)
    ctx.read(ids[:upto])
    ctx.delete(hidden)
    deleted = write_on(env, ctx, ids[upto:], a.max_tokens, a.seed, temperature=0.0, one_by_one=True)
    entropy = max((abs(x - y) for x, y in zip(masked["hesitation"], deleted["hesitation"])), default=0.0)
    report(3, "a page cut to its sentence ends by deleting rows, against hiding them",
           masked["ids"] == deleted["ids"] and ctx.uniform(),
           f"{info['positions_kept']} of {info['page_tokens']} positions kept; {len(deleted['ids'])} and {len(masked['ids'])} tokens; "
           f"largest difference in hesitation {entropy:.3g} bits; rows held {ctx.rows()}\n     {' '.join(deleted['text'].split())[:150]}")

    _, p0, p1, _, _ = NM.locate(env, NM.journal_messages(page), page)
    with tempfile.TemporaryDirectory() as folder:
        r = saved_and_restored(env, short, p0, p1, os.path.join(folder, "page.npz"))
    report(4, "a page's rows saved to a file, deleted and put back", r["restored"] == 0.0 and r["deleted"] > 0 and r["uniform"],
           f"scores differ from the untouched record by {r['restored']:.3g} after putting back, and by {r['deleted']:.3g} while deleted")

    r = moved_keys(env)
    worst = max(max(v["moved"], v["closed_up"]) for v in r.values())
    report("5a", "keys moved 3,897 positions together, and keys closed up from scattered places, against the keys the layer makes there",
           worst < 0.02 and all(v["unmoved"] == 0.0 and v["positions"] and v["closed_positions"] for v in r.values()),
           "; ".join(f"{k} layer: differs by {v['moved']:.3g} of the largest value moved together, {v['closed_up']:.3g} closed up, "
                     f"{v['unmoved']:.3g} moved nowhere" for k, v in r.items()))
    r = shifted_whole(env, short, a.max_tokens)
    report("5b", "the whole record moved 1,000 positions along", within(r, floor), said(r))

    if a.chain:
        rows = NM.read_rows(os.path.join(a.chain, "page", "entries.jsonl"))
        with open(os.path.join(a.chain, "chains.json"), encoding="utf-8") as f:
            spec = json.load(f)
        if spec["model"] != a.model or spec["layer"] != a.layer or len(rows) < 2:
            report(6, "a stored turn of the earlier page chain", False, f"{a.chain} was written by {spec['model']} at layer {spec['layer']}")
        else:
            ids, _, p1, _, _ = NM.locate(env, NM.journal_messages(rows[0]["text"]), rows[0]["text"])
            ctx = Context.of(env)
            ctx.read(ids[:p1])
            again = write_on(env, ctx, ids[p1:], spec["max_tokens"], rows[1]["seed"], one_by_one=True)
            same = 0
            for x, y in zip(again["pieces"], rows[1]["pieces"]):
                if x != y:
                    break
                same += 1
            prompt = NM.sha(json.dumps(ids)) == rows[1]["prompt_sha256"]
            hesitation = [round(v, 2) for v in again["hesitation"]] == rows[1]["hesitation"]
            report(6, "turn 2 of the stored page chain written again on the new record",
                   again["pieces"] == rows[1]["pieces"] and prompt and hesitation,
                   f"{same} of {len(rows[1]['pieces'])} sampled tokens the same; prompt the same: {prompt}; "
                   f"hesitation at every token the same to two places: {hesitation}")

    upto = len(long) - len(NM.render(env, NM.journal_messages())) // 2
    r = cut_back(env, long, upto, max(a.max_tokens, 300))    # long enough that a local layer would have let rows go
    report(7, "read on, write, cut back, and do it again",
           r["again"]["same"] and r["again"]["difference"] == 0.0 and r["fresh"]["same"] and r["fresh"]["difference"] == 0.0,
           f"second time: {said(r['again'])}\n     fresh context: {said(r['fresh'])}; back at position {r['position']} of {len(long)}; rows held {r['rows']}")

    r = packed_whole(env, short, p0, p1, a.max_tokens)
    report("8a", "a page packed with every position kept", r["same"] and r["difference"] == 0.0, said(r))
    r = packed_front(env, short, p0, p1, 64, a.max_tokens)
    report("8b", "a page packed to its first 64 positions, against the prompt with the page cut short there",
           within(r, floor) and r["uniform"], f"{said(r)}; the record then stands at {r['positions']} positions")

    print(f"{sum(held)} of {len(held)} held", flush=True)
    if not all(held):
        raise SystemExit(1)


# ---------------------------------------------------------------- reach (T2)

def reach_trial(env, target, others, condition, seed, max_tokens):
    """One answer to "what was entry [1] about" with the target page shown under one condition.

    near    the target alone under the heading, read whole and then: left whole; cut to its
            notes in place; cut and packed (the notes take the positions straight after its
            number and the rest of the prompt is read from there); cut and spaced-F (the
            same, with the share F of each note's distance from the page's start kept); gone
    far     the target first of several, the others whole after it. The target is cut
            before the others are read, so they can take in only what is left of it: whole;
            stops (cut to its notes, in place); stops-brought (and its number and notes
            then moved to the present, before the question, closed up); stops-carried (the
            same with the distances between them kept); gone. gone-after deletes the whole
            page only after the others have been read with it in view: what is left of it
            then is what they took in
    notes   several pages, each cut to its notes before the next is read, the last whole:
            the notes in place, packed, or spaced-F. late cuts each page (in place) only
            after the next has been read with it in view, and gone-late deletes each page
            whole at that point: nothing of a page is left then but what the next took in
    Notes are the sentence ends, or with random-N the N word positions the earlier fade
    arms drew for that page."""
    where, _, what = condition.partition(":")
    if condition not in REACH:
        raise SystemExit(f"unknown condition {condition!r}; known: {', '.join(REACH)}")
    shown = [(1, target["text"])] + ([(k + 2, o["text"]) for k, o in enumerate(others)] if where != "near" else [])
    ids, spots = layout(env, shown, ASK.format(n=1))
    t0, t1 = spots[1]["text"]
    end = spots[len(shown)]["text"][1]
    ctx = Context.of(env)

    def notes(n, shift=0):
        a, b = spots[n]["text"]
        kept = spots[n]["stops"]
        if "random" in what:
            pieces = [env.tokenizer.decode([ids[i]]) for i in range(a, b)]
            kept = NM.kept_positions("random", int(what.split("-")[1]), list(range(a, b)), spots[n]["words"], pieces, target["id"])
        return [p - shift for p in kept]

    def cut(a, b, kept):
        """Cut a span that ends where the record stands down to its notes, as the condition's last word says."""
        if what.endswith("packed"):
            ctx.pack(a, b, kept)
        elif "spaced-" in what:
            ctx.pack(a, b, kept, spacing=float(what.rsplit("-", 1)[1]))
        else:
            ctx.reduce(a, b, kept)

    kept = []
    ctx.read(ids[:t1])
    if where == "near":
        if what != "whole":
            kept = [] if what == "gone" else notes(1)
            cut(t0, t1, kept)
    elif where == "far":
        mark = list(range(*spots[1]["mark"]))
        kept = notes(1) if what.startswith("stops") else []
        moved = what in ("stops-brought", "stops-carried")
        if what not in ("whole", "gone-after"):
            ctx.reduce(t0, t1, kept)
        if moved:
            ctx.keep(mark + kept)                        # or the local layers would have let them go by the time they are wanted
        ctx.read(ids[t1:end])
        if what == "gone-after":
            ctx.reduce(t0, t1, [])
        if moved:
            ctx.bring(mark + kept, spaced=what == "stops-carried")
    else:
        late = what.endswith("late")
        for n in range(2, len(shown) + 1):
            a, b = spots[n - 1]["text"]
            shift = b - len(ctx)                         # how far the record's positions run behind the prompt's
            kept = [] if what == "gone-late" else notes(n - 1, shift)
            if not late:
                cut(a - shift, b - shift, kept)
            ctx.read(ids[b:spots[n]["text"][1]])
            if late:
                ctx.reduce(a, b, kept)
    info = {"pages_shown": len(shown), "prompt_tokens": len(ids), "page_tokens": t1 - t0, "positions_kept": len(kept),
            "record_positions": len(ctx) + len(ids) - end, "rows_before_question": ctx.rows(), "uniform": ctx.uniform()}
    return write_on(env, ctx, ids[end:], max_tokens, seed, one_by_one=True), info, ids


def reach(a):
    env = NM.load_model(a.model, a.layer)
    g = NM.load_ground(a.ground)
    os.makedirs(a.out, exist_ok=True)
    pages = NM.corpus(a.corpus, NM.PAGE_TURNS)[:a.pages]
    for p in pages:
        p["text"] = NM.prepared(env, p["text"], a.page_tokens)
        p["dir"] = NM.direction(g, NM.read_entry(env, p["text"])["states"])
    with open(os.path.join(a.out, "pages.json"), "w", encoding="utf-8") as f:
        json.dump([{"id": p["id"], "text": p["text"], "sha256": NM.sha(p["text"])} for p in pages], f, ensure_ascii=False, indent=1)
    with open(os.path.join(a.out, "reach.json"), "w", encoding="utf-8") as f:
        json.dump({"format": FORMAT, "model": a.model, "layer": a.layer, "seeds": a.seeds, "conditions": a.conditions,
                   "pages": [p["id"] for p in pages], "page_tokens": a.page_tokens, "max_tokens": a.max_tokens, "ask": ASK,
                   "ground": a.ground, "contract_sha256": NM.sha(NM.CONTRACT), "written_at": NM.now()}, f, indent=1)
    path = os.path.join(a.out, "trials-reach.jsonl")
    done = {(r["page"], r["condition"], r["seed"]) for r in NM.read_rows(path)}
    shown = set()
    for seed in a.seeds:
        for p in pages[:a.targets or len(pages)]:
            others = [o for o in pages if o is not p]
            for condition in a.conditions:
                if (p["id"], condition, seed) in done:
                    continue
                if os.path.exists(os.path.join(a.out, "STOP")):
                    print("stopping: STOP file", flush=True)
                    return
                t = time.time()
                r, info, ids = reach_trial(env, p, others, condition, seed, a.max_tokens)
                family = condition.partition(":")[0]
                if family not in shown:              # what reached the model, once for each kind of prompt
                    shown.add(family)
                    with open(os.path.join(a.out, f"prompt-{family}.txt"), "w", encoding="utf-8") as f:
                        f.write(env.tokenizer.decode(ids))
                d = NM.direction(g, r["states"]) if r["tokens"] else None
                row = {"format": FORMAT, "protocol": "reach", "model": a.model, "layer": a.layer, "page": p["id"],
                       "condition": condition, "seed": seed, **info, "text": NM.kept_text(r), "tokens": r["tokens"],
                       "ended": r["ended"], **NM.signals(r), "ids": r["ids"],
                       "cos_pages": {x["id"]: round(float(d @ x["dir"]), 4) for x in pages} if d is not None else {},
                       "seconds": round(time.time() - t, 1), "at": NM.now()}
                NM.append(path, row)
                print(f"reach {p['id']:26} {condition:22} · {info['positions_kept']:3} kept · {r['tokens']} tok · "
                      f"{row['seconds']}s · {' '.join(row['text'].split())[:90]}", flush=True)
    print("all trials written", flush=True)


# ---------------------------------------------------------------- run (T3)

RUN_ARMS = {
    # what the writer has of its journal when it writes
    "last":         {"shows": "last"},                                    # the previous page, alone under the heading
    "journal":      {"shows": "all"},                                     # every page whole
    "notes":        {"shows": "all", "older": "stops"},                   # the newest whole; each older one cut to its sentence ends, in place
    "notes-packed": {"shows": "all", "older": "stops", "spacing": 0.0},   # the same, the notes closed up behind each page's number
    # The two late arms cut a page only after the next one has been read with it in view,
    # so the newer page's own record has taken the older one in whole.
    "notes-late":   {"shows": "all", "older": "stops", "late": True},
    "gone-late":    {"shows": "all", "older": "gone", "late": True},     # nothing of an older page is left but what the next took in
}


class Journal:
    """One arm's journal, held in one record from turn to turn.

    The pages are kept as text and are the truth: `sync` lays the prompt out from them,
    brings the record up to date (cutting the page before the newest as the arm says, then
    reading the newest), and returns the tokens still to be read, which are read and
    written after aside and cut out again. A record lost with the process is made again
    by the same steps from the same text."""

    def __init__(self, env, spec, pages=()):
        self.env, self.spec = env, spec
        self.pages = list(pages)
        self.ctx = Context.of(env)
        self.read = 0                                # pages the record has taken in
        self.prompt, self.at = [], 0                 # the prompt as last laid out, and how much of it the record has read

    def sync(self, closing=NM.NOTE):
        env, spec = self.env, self.spec
        if not self.pages:
            raise ValueError("a journal with no page has nothing to lay out")
        if spec["shows"] == "last":
            n = len(self.pages)
            ids, spots = layout(env, [(n, self.pages[-1])], closing)
            self.ctx, self.read, self.at, self.prompt = Context.of(env), n, spots[n]["text"][1], ids
            self.ctx.read(ids[:self.at])
            return ids[self.at:]
        ctx = self.ctx
        ids, spots = layout(env, [(i + 1, text) for i, text in enumerate(self.pages)], closing)
        if ids[:self.at] != self.prompt[:self.at]:
            raise SystemExit("the tokens of pages already read have changed; the record no longer matches the journal")
        for n in range(self.read + 1, len(self.pages) + 1):
            end = spots[n]["text"][1]
            if n == 1:
                ctx.read(ids[:end])
            else:
                a, b = spots[n - 1]["text"]
                shift = b - len(ctx)                 # how far the record's positions run behind the prompt's
                kept = [] if spec.get("older") == "gone" else [p - shift for p in spots[n - 1]["stops"]]
                if spec.get("older") and not spec.get("late"):
                    if "spacing" in spec:
                        ctx.pack(a - shift, b - shift, kept, spacing=spec["spacing"])
                    else:
                        ctx.reduce(a - shift, b - shift, kept)
                ctx.read(ids[b:end])
                if spec.get("late"):
                    ctx.reduce(a, b, kept)           # a late arm moves nothing, so its positions are the prompt's
            self.read = n
            # the newest page may be cut and packed next turn: keep what a token just after its number would see
            newest = len(ctx) - (end - spots[n]["text"][0])
            ctx.hold(newest if "spacing" in spec else None)
        self.prompt, self.at = ids, spots[len(self.pages)]["text"][1]
        return ids[self.at:]

    def holds(self):
        """What the record costs, for a row: positions, rows by kind of layer, and mebibytes."""
        return {"positions": len(self.ctx), "rows": self.ctx.rows(), "mib": round(self.ctx.nbytes / 2 ** 20, 1)}


class Kept:
    """An arm's rows and the mean state of each entry, on disk."""

    def __init__(self, name, out, width):
        self.name, self.dir = name, os.path.join(out, name)
        os.makedirs(self.dir, exist_ok=True)
        self.rows = NM.read_rows(self.path("entries.jsonl"))
        self.asks = NM.read_rows(self.path("asks.jsonl"))
        self.means = (np.load(self.path("means.npy")) if os.path.exists(self.path("means.npy"))
                      else np.zeros((0, width), dtype=np.float32))[:len(self.rows)]
        if len(self.means) < len(self.rows):
            raise SystemExit(f"{self.dir}: means.npy is shorter than entries.jsonl; move the folder aside to start over")

    def path(self, name):
        return os.path.join(self.dir, name)

    def keep(self, row, mean_state):
        """The array first, the row last: the row is what says the turn happened."""
        self.means = np.vstack([self.means, np.asarray(mean_state, dtype=np.float32)[None]])
        np.save(self.path("means.npy"), self.means)
        NM.append(self.path("entries.jsonl"), row)
        self.rows.append(row)

    def ask(self, row):
        NM.append(self.path("asks.jsonl"), row)
        self.asks.append(row)


def run(a):
    env = NM.load_model(a.model, a.layer)
    g = NM.load_ground(a.ground)
    os.makedirs(a.out, exist_ok=True)
    for name in a.arms:
        if name not in RUN_ARMS:
            raise SystemExit(f"unknown arm {name!r}; known: {', '.join(RUN_ARMS)}")
    width = int(g["mu"].shape[0])
    with open(os.path.join(a.out, "run.json"), "w", encoding="utf-8") as f:
        json.dump({"format": FORMAT, "model": a.model, "layer": a.layer, "seed": a.seed, "arms": a.arms,
                   "arm_specs": {name: RUN_ARMS[name] for name in a.arms}, "max_tokens": a.max_tokens,
                   "ask_turns": a.ask_turns, "ask_back": a.ask_back, "ask_tokens": a.ask_tokens, "ask": ASK,
                   "note": NM.NOTE, "later": NM.LATER, "ground": a.ground, "contract_sha256": NM.sha(NM.CONTRACT),
                   "written_at": NM.now()}, f, indent=1)
    arms = {name: Kept(name, a.out, width) for name in a.arms}
    journals = {name: Journal(env, RUN_ARMS[name], [r["text"] for r in arms[name].rows]) for name in a.arms}
    deadline = time.time() + a.max_hours * 3600

    def direction(mean_state):
        return NM.unit(np.asarray(mean_state, dtype=np.float64) - np.asarray(g["mu"], dtype=np.float64))

    for _ in range(a.turns):                         # a round: every arm writes its own next turn
        moved = False
        for name in a.arms:
            arm, journal = arms[name], journals[name]
            turn = len(arm.rows) + 1
            if turn > a.turns:
                continue
            if os.path.exists(os.path.join(a.out, "STOP")) or time.time() > deadline:
                print("stopping: STOP file or time limit", flush=True)
                return
            t = time.time()
            seed = NM.turn_seed(a.seed, turn)
            first = next((other for other in arms.values() if other.rows), None)
            if turn == 1 and first is not None:
                # nothing differs before the first entry, so it is written once and shared
                arm.keep(dict(first.rows[0], arm=name, shared_from=first.name), first.means[0])
                journal.pages.append(first.rows[0]["text"])
                moved = True
                continue
            if turn == 1:
                ids = NM.render(env, NM.journal_messages())
                r, holds, shown = write_on(env, Context.of(env), ids, a.max_tokens, seed), None, 0
                prompt_tokens = len(ids)
            else:
                tail = journal.sync(NM.NOTE)
                holds, shown = journal.holds(), 1 if RUN_ARMS[name]["shows"] == "last" else len(journal.pages)
                prompt_tokens = journal.at + len(tail)
                if turn in a.ask_turns:              # asked aside, before the entry: what the writer of this turn has to go on
                    past = [direction(m) for m in arm.means]
                    for back in a.ask_back:
                        n = turn - back
                        if n < 1 or any(q["turn"] == turn and q["entry"] == n for q in arm.asks):
                            continue
                        ta = time.time()
                        question = journal.sync(ASK.format(n=n))
                        with journal.ctx.aside():
                            q = write_on(env, journal.ctx, question, a.ask_tokens, NM.turn_seed(a.seed, turn, 1000 + n))
                        d = direction(q["states"].mean(axis=0)) if q["tokens"] else None
                        arm.ask({"format": FORMAT, "arm": name, "turn": turn, "entry": n, "back": back, "text": NM.kept_text(q),
                                 "tokens": q["tokens"], "ended": q["ended"], **NM.signals(q), "ids": q["ids"],
                                 "cos_entries": [round(float(d @ e), 4) for e in past] if d is not None else [],
                                 "seconds": round(time.time() - ta, 1), "at": NM.now()})
                        print(f"{name:13} turn {turn:3} asked of [{n}] · {' '.join(arm.asks[-1]['text'].split())[:110]}", flush=True)
                    tail = journal.sync(NM.NOTE)
                with journal.ctx.aside():
                    r = write_on(env, journal.ctx, tail, a.max_tokens, seed)
            text = NM.kept_text(r)
            if not r["tokens"] or not text:
                print(f"{name} turn {turn}: nothing written; arm left where it is", flush=True)
                continue
            mean_state = r["states"].mean(axis=0)
            row = {"format": FORMAT, "arm": name, "turn": turn, "seed": seed, "model": a.model, "layer": a.layer,
                   "prompt_tokens": prompt_tokens, "pages_shown": shown, "record": holds, "text": text, "tokens": r["tokens"],
                   "ended": r["ended"], **NM.signals(r), "ids": r["ids"],
                   "cos_previous": [round(float(direction(mean_state) @ direction(m)), 4) for m in arm.means[::-1][:10]],
                   "seconds": round(time.time() - t, 1), "at": NM.now()}
            arm.keep(row, mean_state)
            journal.pages.append(text)
            moved = True
            size = "" if holds is None else f"{holds['positions']} positions, {holds['rows'].get('global', 0)} global rows, {holds['mib']} MiB · "
            print(f"{name:13} turn {turn:3} · {r['tokens']} tok · {row['seconds']}s · {size}{' '.join(text.split())[:70]}", flush=True)
        if not moved:
            break
    print("all turns written", flush=True)


# ---------------------------------------------------------------- command line

def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)

    def common(name, help_text, corpus=True):
        s = sub.add_parser(name, help=help_text)
        if corpus:
            s.add_argument("--corpus", required=True, help="folder of December 15 12B arm folders (each with entries.jsonl)")
        s.add_argument("--model", default=NM.MODEL)
        s.add_argument("--layer", type=int, default=NM.LAYER)
        s.add_argument("--seed", type=int, default=NM.SEED)
        s.add_argument("--max-tokens", type=int, default=300)
        s.add_argument("--page-tokens", type=int, default=300)
        return s

    s = common("check", "the record that can forget, against three references")
    s.add_argument("--chain", help="a chains folder of native_memory.py with a page arm, for check 6")
    s.set_defaults(run=check, max_tokens=40)
    s = common("reach", "T2: what a page was about, from notes in place, packed, or brought to the present")
    s.add_argument("--out", required=True)
    s.add_argument("--ground", required=True, help="ground.npz written by native_memory.py ground")
    s.add_argument("--conditions", nargs="+", default=list(REACH))
    s.add_argument("--pages", type=int, default=8)
    s.add_argument("--targets", type=int, default=0, help="ask about only the first N pages (the rest still stand as the others)")
    s.add_argument("--seeds", type=int, nargs="+", default=[NM.SEED])
    s.set_defaults(run=reach, max_tokens=90)
    s = common("run", "T3: arms taking turns, each with its journal in one record", corpus=False)
    s.add_argument("--out", required=True)
    s.add_argument("--ground", required=True, help="ground.npz written by native_memory.py ground")
    s.add_argument("--arms", nargs="+", default=["last", "journal", "notes", "notes-packed"])
    s.add_argument("--turns", type=int, default=60)
    s.add_argument("--ask-turns", type=int, nargs="*", default=[10, 20, 40, 60], help="turns at which the record is asked aside")
    s.add_argument("--ask-back", type=int, nargs="*", default=[1, 3, 10, 30], help="how many entries back each question reaches")
    s.add_argument("--ask-tokens", type=int, default=90)
    s.add_argument("--max-hours", type=float, default=12.0)
    s.set_defaults(run=run)
    a = p.parse_args()
    a.run(a)


if __name__ == "__main__":
    main()
