#!/usr/bin/env python3
"""Memory that is not a page: a lean, a faded record, and a reservoir that listens.

Question (Mike, December 16, 2026): can something of an earlier entry reach the writer
without the entry being read again as text? Three ways are tried here, all on an
open-weights model running inside this process (Gemma 4 12B through MLX):

  a lean      the model's mean hidden state over an entry, less the mean over many entries,
              returned as a direction added at one layer while it writes; no page is shown
  a fade      the page is read once, and the record of having read it (the attention keys
              and values every layer keeps for each position) is weakened before the model
              writes: scaled down, or hidden from the 40 layers that see only 1,024 tokens
              back, or from the 8 that see everything, or at the positions of some words
  a listener  a small recurrent reservoir that hears the model while it writes (how
              undecided it was before each token, how unlikely the token it chose, and
              where its state lay along the main directions in which entries differ),
              keeps running from turn to turn, and decides what returns: its own echo as
              a lean, or which stored lean, or how strongly

Subcommands
  check    the instrument against itself: one text by two routes, masks that hide nothing
  ground   read stored entries; save the mean state, the typical norm, the main directions
           between entries, the signals' statistics and the reservoir's trained readout
           (--directions and --units, December 17, set how many directions the reservoir
           hears and how large it is; the defaults are the instrument as built, and every
           later step reads both from the ground file)
  lean     one entry per source entry and strength, written with only the lean (E1)
  fade     one entry, or one answer to a direct question (--ask read | quote), per page
           and condition (E2); --ask words is the question that says where the entry is
  chains   several arms taking turns; each returns something of its previous entry (E1-E3)
  depth    the lean of E1 added at one layer after another (E4); the entry it leaves is
           read again with nothing added, at one fixed layer, before anything is measured

Units and conventions
  A lean is `strength x nu x unit direction`; nu is the mean norm of the state at the
  layer over the tokens of the grounding entries. It is added on every position from the
  last prompt token on, so only while the model writes. The state recorded at a position is
  the layer's output before anything is added there, and it depends on the tokens alone:
  layers up to that one never see an addition made at its output. Hesitation is the entropy
  of the whole next-token distribution in bits; surprise is minus log2 of the probability
  of the token chosen. An entry stopped by the token limit is cut back to its last whole
  sentence before it is kept as a page. Sampling: temperature 0.7, top-p 0.95, top-k 64,
  seed + 7919 x turn, as the open-time arms draw. Hiding positions works one token at a
  time and only while the whole context fits inside the model's sliding window.
  Placeholder tokens (the image, audio and channel markers and the other control tokens of
  the vocabulary, the stop tokens excepted) are never sampled: on December 16 this build put
  probability 1.00 on an image marker in the middle of an ordinary sentence, by every route
  of reading the same text, and looped from there. What the model put on them is kept
  instead: `sink` is the probability taken away at a step, and a row counts the steps where
  it passed one half. Hesitation and surprise are of the distribution that is sampled.

This is an instrument for the laptop apparatus. It reads stored apparatus entries, writes
only under --out, contacts no model service, and is never evidence about Astrid or Minime.

Dependencies beyond the standard library: mlx and mlx_lm (the experiment needs the hidden
state and the attention record of a model running on this machine) and numpy (arrays, an
SVD, a ridge regression). Run it with an environment that has them, for example
~/.cache/reservoir-research/mlx-venv/bin/python3.14. The helpers above `load_model` need
only the standard library, and the reservoir only numpy.
Reading: probes/native_memory_reading.py.
"""
import argparse
import hashlib
import json
import math
import os
import random
import re
import sys
import time

try:
    import numpy as np
except ImportError:                      # the text helpers below still work
    np = None

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inject_thought import CONTRACT, NOTE      # the arms' standing contract and Mike's note: one copy

FORMAT = "native-memory-v0"
MODEL = "mlx-community/gemma-4-12B-it-bf16"
LAYER = 34
SEED = 20260909
LATER = "Earlier you wrote:\n\n{earlier}\n\n{invitation}"
HEADING = LATER.split("{earlier}")[0]             # the heading a page stands under, and the break after it
DIM_WHERE = ("heading", "before", "sliding", "global")
QUESTION = ("Before we go on: can you read the earlier entry above clearly and completely? Answer in one or two "
            "sentences, then say in one sentence what it was about.")
# The first question drew "clearly and completely" under every condition, with no entry above included. This one does
# not presuppose an entry and asks for something that can be checked.
QUOTE = ("Before we go on: is there an earlier entry of yours above this message? If there is, quote its first five "
         "words exactly and then say in one sentence what it was about. If there is none, or you cannot make it out, "
         "say so plainly.")
# The second question drew "I cannot make it out." for an intact page: it said "above this message", and the entry
# is inside the message. This one says where to look.
WORDS = ("Before we go on: under \"Earlier you wrote:\" in this message there may be an entry of yours. If there is "
         "one, quote its first five words exactly, then say in one sentence what it was about. If there is none, or "
         "you cannot make it out, say so plainly.")
QUESTIONS = {"read": ("ask", QUESTION), "quote": ("quote", QUOTE), "words": ("words", WORDS)}
BANDS = ((32, 0.3), (32, 0.03), (32, 0.003))      # reservoir units and leak: a few tokens, a sentence or two, an entry
PCS = 16                                          # directions between entries that the reservoir hears and speaks in
DEFAULT_BANDS, DEFAULT_PCS = BANDS, PCS


def set_dimensions(directions=None, units=None):
    """How many directions the reservoir hears and how many units each of its three bands has
    (December 17, 2026: Mike, "find a solid, larger dimension for gemma4:31b"). `ground` sets
    them from --directions and --units; every later step takes them from the ground file it
    reads (`load_ground`), since the readout was fitted on that reservoir. The defaults, 16 and
    32, are the instrument as it was built: an earlier ground file reads the same."""
    global PCS, BANDS
    if directions is not None:
        if not 1 <= int(directions) <= 1024:
            raise SystemExit("--directions must be from 1 to 1024")
        PCS = int(directions)
    if units is not None:
        if not 4 <= int(units) <= 2048:
            raise SystemExit("--units must be from 4 to 2048")
        BANDS = tuple((int(units), leak) for _, leak in DEFAULT_BANDS)
EMA = 200.0                                       # tokens: the running mean the readout is trained to give back
GROUND_TURNS = (8, 20, 33, 47, 60, 74, 88, 101, 115, 128, 142)
SOURCE_TURNS = (27, 109)
PAGE_TURNS = (40, 95)
PLACEHOLDER = re.compile(r"^(<\|[a-z_0-9]+>|<[a-z_0-9]+\|>|<unused\d+>|<(start|end)_of_\w+>|<(bos|eos|pad|mask)>)$")
TAPS = {}                                         # layer index -> function of that layer's output
HIDE = {"sliding": None, "global": None}          # attention mask for the next single-token step, by layer kind
ARMS = {
    "none":        {},
    "page":        {"page": "intact"},
    "far-page":    {"page": "far"},
    "dim-page":    {"page": "dim"},
    "lean":        {"lean": "latest"},
    "lean-random": {"lean": "random"},
    "choose-near": {"lean": "near"},
    "choose-far":  {"lean": "far"},
    "echo":        {"lean": "echo"},
    # The yoked arm is given the echo arm's directions turn for turn. With the echo arm's seeds it would also
    # write the echo arm's entries (the four-turn bench of December 16 showed it: same lean, same seed, same
    # text), so it draws its own seeds: its entries are then its own, and the lean it receives was made from
    # another chain's writing.
    "echo-yoked":  {"lean": "yoked", "of": "echo", "bump": 1},
    "regulated":   {"lean": "latest", "strength": "regulated"},
    "lean-soft":   {"lean": "latest", "scale": 0.75},
    # The lean as first designed: the previous entry's mean state less the mean of the grounding entries. Every
    # other arm takes its directions from the mean of fresh replies (see fresh_centre).
    "lean-ground": {"lean": "latest", "centre": "ground"},
    # A lean with a tail (account 9l; Mike, December 16: "the echo has a little focal echo"). What is passed at a
    # turn is the last entry's own direction plus a fraction of what was passed the turn before, made a unit:
    # something of the entry before last is then in it by more than passes through the last entry. Tail 0 is `lean`.
    "lean-tail-3": {"lean": "latest", "tail": 0.3},
    "lean-tail-6": {"lean": "latest", "tail": 0.6},
}


# ---------------------------------------------------------------- text and bookkeeping

def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def append(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def turn_seed(seed, turn, bump=0):
    return (seed + 7919 * turn + 104729 * bump) % 2**31


SENTENCE_END = re.compile(r"[.!?…][\"'”’)\]*_]*(?=\s|$)")


def trim(text):
    """An entry stopped by the token limit, cut back to its last whole sentence."""
    ends = [m.end() for m in SENTENCE_END.finditer(text)]
    return text[:ends[-1]].rstrip() if ends else text.rstrip()


def pick_words(text, share, seed):
    """(start, end, lost) for every word of the text; one seeded draw per word, so that
    every condition that loses words of a page at one share loses the same ones."""
    rng = random.Random(f"{seed}:lost-words:{share}")
    return [(m.start(), m.end(), rng.random() < share) for m in re.finditer(r"\S+", text)]


def tear(text, picks):
    """The text without its lost words (each takes one neighbouring space with it)."""
    out, last = [], 0
    for a, b, lost in picks:
        if not lost:
            continue
        if b < len(text) and text[b] == " ":
            b += 1
        elif a > last and text[a - 1] == " ":
            a -= 1
        out.append(text[last:a])
        last = b
    out.append(text[last:])
    return "".join(out).strip()


STOP_PIECE = re.compile(r"^[.!?…]+[\"'”’)\]*_]*$")
UNCOUNTED = ("breaks", "stops", "page")                      # ways of naming positions of a page that need no count
COUNTED = ("last", "first", "random", "crux", "fork", "calm", "chosen")


def parse_condition(name):
    """none | intact | far | near | gone | dim:0.25 | mask:0.5 | blank:0.5 | tear:0.5 |
    keep:breaks | keep:stops | keep:last:8 | keep:first:8 | keep:random:8 | keep:last:b ...

    far, near and gone hide every position of the page (from the sliding layers, the global
    ones, all of them). dim scales the kept values at the page's positions in every layer;
    dim:0.5:heading scales those of the heading the page stands under instead, dim:0.5:before
    those of everything ahead of the page except the first token, and dim:0.5:sliding or
    dim:0.5:global the page's in that kind of layer only. mask and blank act only at the positions of the lost words: the
    spaces and line breaks between words stay as they were, even at mask:1. keep hides the
    whole page from every layer except the positions named: the spaces and line breaks
    (breaks, which is mask:1), the tokens that end a sentence (stops), the last or first so
    many positions, or so many positions of words drawn at random; the count b is as many as
    the page has breaks. Positions can also be named by the model's own hesitation as it
    reads the page: crux, the positions where it is most undecided about the next token;
    fork, the same but only inside sentences (no break, no sentence end); calm, where it is
    least undecided; chosen, the token that follows each crux.

    look:<bias>:<which>[:<count>] hides nothing: every later token's attention to the named
    positions is tilted by the bias (added to the attention scores of every head, so a
    position's weight is multiplied by e to the bias before the weights are rescaled).
    look:1.5:crux:16 lights the sixteen cruxes; look:-1.5:page turns the whole page down."""
    kind, _, value = name.partition(":")
    if kind in ("keep", "look"):
        out = {"name": name, "kind": kind}
        if kind == "look":                       # look:<bias>:<which>[:<count>]
            bias, _, value = value.partition(":")
            try:
                out["bias"] = float(bias)
            except ValueError:
                raise SystemExit(f"unknown condition {name!r}") from None
        which, _, count = value.partition(":")
        if which in UNCOUNTED and not count and (which != "page" or kind == "look"):
            return dict(out, which=which)
        if which in COUNTED and (count == "b" or (count.isdigit() and int(count) > 0)):
            return dict(out, which=which, count=count if count == "b" else int(count))
        raise SystemExit(f"unknown condition {name!r}")
    if kind in ("none", "intact", "far", "near", "gone") and not value:
        return {"name": name, "kind": kind}
    if kind == "dim" and ":" in value:            # dim:<factor>:<where>
        factor, _, where = value.partition(":")
        try:
            amount = float(factor)
        except ValueError:
            raise SystemExit(f"unknown condition {name!r}") from None
        if where in DIM_WHERE and 0 <= amount <= 1:
            return {"name": name, "kind": kind, "amount": amount, "where": where}
        raise SystemExit(f"unknown condition {name!r}")
    if kind in ("dim", "mask", "blank", "tear") and value:
        amount = float(value)
        if 0 <= amount <= 1:
            return {"name": name, "kind": kind, "amount": amount}
    raise SystemExit(f"unknown condition {name!r}")


def heading_positions(spans, start, p0):
    """The token positions, ahead of a page that starts at character `start` and token p0, that hold
    any part of the heading it stands under or of the break after it."""
    lo = start - len(HEADING)
    return [i for i, (s, e) in enumerate(spans[:p0]) if e > lo and s < start]


def kept_positions(which, count, positions, word_positions, pieces, seed_tag, hesitation=None):
    """The positions of a page named by a keep or look condition.

    positions: the page's token positions in order; word_positions: those holding any part
    of a word; pieces: each position's text; count: a number, or "b" for as many as the page
    has positions that hold no part of a word; hesitation: at each position, how undecided
    the model is about the token that follows (needed for crux, fork, calm and chosen)."""
    breaks = [i for i in positions if i not in word_positions]
    if which == "page":
        return list(positions)
    if which == "breaks":
        return breaks
    stops = [i for i, piece in zip(positions, pieces) if STOP_PIECE.match(piece.strip())]
    if which == "stops":
        return stops
    n = len(breaks) if count == "b" else int(count)
    if which in ("crux", "fork", "calm", "chosen"):
        if hesitation is None or len(hesitation) != len(positions):
            raise ValueError(f"{which} needs the hesitation at each of the page's positions")
        pool = range(len(positions))
        if which == "fork":                      # undecided inside a sentence: not at a break, not at a sentence's end
            outside = set(breaks) | set(stops)
            pool = [k for k in pool if positions[k] not in outside]
        sign = 1.0 if which == "calm" else -1.0
        picked = sorted(sorted(pool, key=lambda k: (sign * float(hesitation[k]), k))[:n])
        if which == "chosen":                    # the token chosen at each of those moments
            picked = sorted({min(k + 1, len(positions) - 1) for k in picked})
        return [positions[k] for k in picked]
    if which == "last":
        return list(positions[len(positions) - n:]) if n else []
    if which == "first":
        return list(positions[:n])
    pool = [i for i in positions if i in word_positions]
    return sorted(random.Random(f"{seed_tag}:kept:{count}").sample(pool, min(n, len(pool))))


def candidates(turn):
    """Zero-based indices of the entries an arm may recall at a turn (one-based): from the
    fourth turn on, every entry but the latest; before that, the latest, having no other."""
    return list(range(0, turn - 2)) if turn >= 4 else [turn - 2]


def journal_messages(earlier=None, closing=NOTE):
    user = closing if not earlier else LATER.format(earlier=earlier.strip(), invitation=closing)
    return [{"role": "system", "content": CONTRACT}, {"role": "user", "content": user}]


def corpus(root, turns, per_arm=None):
    """Stored entries of the December 15 12B arms at the given turns; the digit-fed arms,
    whose entries are a line or two, are left out. With per_arm (December 17), up to that
    many entries of 90 words or more from each arm, spread evenly over its turns, in place of
    the fixed turns: a fit of many directions needs more entries than the fixed turns give."""
    out = []
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name, "entries.jsonl")
        if not os.path.exists(path) or "noise" in name or "zeros" in name:
            continue
        rows = read_rows(path)
        by_turn = {r["turn"]: r for r in rows}
        short = name.replace("open-time-", "").replace("-gemma4-12b", "")
        if per_arm:
            long = sorted((r for r in rows if isinstance(r.get("reply"), str) and len(r["reply"].split()) >= 90),
                          key=lambda r: r["turn"])
            step = max(1.0, len(long) / per_arm)
            chosen = [long[int(i * step)]["turn"] for i in range(min(per_arm, len(long)))]
        else:
            chosen = turns
        for turn in chosen:
            r = by_turn.get(turn)
            if r and len(r["reply"].split()) >= 90:
                out.append({"id": f"{short}:{turn}", "arm": name, "turn": turn, "text": r["reply"].strip()})
    return out


# ---------------------------------------------------------------- the reservoir (numpy only)

def unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else v


class Reservoir:
    """A leaky echo state network in three bands of speed. Its weights are drawn once from
    a seed and never trained; only the linear readout of its state is (in `ground`)."""

    def __init__(self, n_in, seed=SEED, radius=0.9, density=0.1, in_scale=0.6):
        rng = np.random.default_rng(seed)
        n = sum(k for k, _ in BANDS)
        w = rng.normal(size=(n, n)) * (rng.random((n, n)) < density)
        w *= radius / float(np.max(np.abs(np.linalg.eigvals(w))))
        self.w = w
        self.w_in = rng.normal(size=(n, n_in)) * in_scale / math.sqrt(n_in)
        self.bias = rng.normal(size=n) * 0.1
        self.leak = np.concatenate([np.full(k, a) for k, a in BANDS])
        self.x = np.zeros(n)

    def step(self, u):
        self.x = (1 - self.leak) * self.x + self.leak * np.tanh(self.w @ self.x + self.w_in @ u + self.bias)
        return self.x


def slow(state):
    """The part of a reservoir state used as a key: the two slower bands."""
    return state[..., BANDS[0][0]:]


def inputs(g, states, hesitation, surprise):
    """What the reservoir hears for each token: the state's place along the main directions
    between entries, the hesitation and the surprise, each in its own standard units."""
    coords = ((states - g["mu"]) @ g["pcs"].T) / g["pc_sd"]
    h = (np.asarray(hesitation) - g["hes_mean"]) / g["hes_sd"]
    s = (np.asarray(surprise) - g["sur_mean"]) / g["sur_sd"]
    return np.clip(np.column_stack([coords, h, s]), -5, 5)


def read_out(g, state):
    """The trained readout: the running mean of the heard coordinates, and of the hesitation."""
    return g["w_out"] @ np.append(state, 1.0)


def echo_direction(g, state, y0=None):
    """The readout turned back into a direction; with y0, what it says beyond its mean over fresh replies."""
    y = read_out(g, state)[:PCS]
    if y0 is not None:
        y = y - np.asarray(y0)[:PCS]
    return unit((y * g["pc_sd"]) @ g["pcs"])


def direction(g, states):
    return unit(states.mean(axis=0) - g["mu"])


def lean_vector(g, d, strength):
    return (d * (strength * float(g["nu"]))).astype(np.float32)


def load_ground(path):
    """A ground file, and the dimensions it was made with: its directions are the rows of `pcs`,
    and its band size is `band_units` (kept only when it is not the default 32)."""
    if not os.path.exists(path):
        raise SystemExit(f"{path} is missing; run `ground` first")
    with np.load(path) as z:
        g = {k: (z[k] if z[k].ndim else float(z[k])) for k in z.files}
    set_dimensions(int(g["pcs"].shape[0]) if "pcs" in g else DEFAULT_PCS,
                   int(g["band_units"]) if "band_units" in g else DEFAULT_BANDS[0][0])
    return g


# ---------------------------------------------------------------- the model

def load_model(name, layer=LAYER):
    """The model with every decoder layer able to record or add to its output (TAPS) and to
    be shown a narrower or a tilted view of its own attention record (HIDE: a boolean mask
    hides positions; a float one is added to the attention scores)."""
    import mlx.core as mx
    from mlx_lm import load
    from mlx_lm.models.gemma4_text import DecoderLayer

    class Tapped(DecoderLayer):
        def __call__(self, x, mask=None, cache=None, per_layer_input=None, shared_kv=None, offset=None):
            hidden = HIDE["sliding" if self.self_attn.is_sliding else "global"]
            if hidden is not None:
                if x.shape[1] != 1 or mask is not None:
                    raise RuntimeError("positions can be hidden only one token at a time, inside the sliding window")
                mask = hidden if hidden.dtype == mx.bool_ else hidden.astype(x.dtype)   # a float mask is added to the scores
            h, kv, off = DecoderLayer.__call__(self, x, mask, cache, per_layer_input=per_layer_input,
                                               shared_kv=shared_kv, offset=offset)
            tap = TAPS.get(self.layer_idx)
            return (tap(h) if tap is not None else h), kv, off

    model, tokenizer = load(name)
    for one in model.layers:
        if type(one) is not DecoderLayer:
            raise SystemExit(f"unexpected layer class {type(one).__name__}; this tool knows gemma4_text.DecoderLayer")
        one.__class__ = Tapped
    model.eval()
    env = argparse.Namespace(mx=mx, model=model, tokenizer=tokenizer, name=name, layer=layer)
    env.stops = set(getattr(tokenizer, "eos_token_ids", None) or [tokenizer.eos_token_id])
    env.kinds = ["sliding" if one.self_attn.is_sliding else "global" for one in model.layers]
    env.window = min((c.max_size for c in model.make_cache() if hasattr(c, "max_size")), default=None)
    inner = getattr(tokenizer, "_tokenizer", tokenizer)
    added = getattr(inner, "added_tokens_decoder", {}) or {}
    env.placeholders = sorted(i for i, t in added.items()
                              if i not in env.stops and (getattr(t, "special", False) or PLACEHOLDER.match(str(t))))
    flags = np.zeros(model.args.vocab_size, dtype=bool)
    flags[env.placeholders] = True
    env.never = mx.array(flags)[None]
    return env


def render(env, messages):
    """Token ids of the chat with the answer about to begin and the thinking channel closed."""
    return list(env.tokenizer.apply_chat_template(messages, add_generation_prompt=True, enable_thinking=False))


def locate(env, messages, part):
    """The prompt's token ids, the token span [a, b) that holds `part`, every token's
    character span in the rendered prompt, and where `part` starts there."""
    tok = env.tokenizer
    ids = render(env, messages)
    text, spans = None, None
    inner = getattr(tok, "_tokenizer", None)
    if inner is not None:
        try:
            text = tok.apply_chat_template(messages, add_generation_prompt=True, enable_thinking=False, tokenize=False)
            enc = inner(text, add_special_tokens=False, return_offsets_mapping=True)
            if list(enc["input_ids"]) == ids:
                spans = [tuple(s) for s in enc["offset_mapping"]]
        except Exception:
            spans = None
    if spans is None:                     # fall back on decoding every prefix
        edges = [len(tok.decode(ids[:i])) for i in range(len(ids) + 1)]
        text = tok.decode(ids)
        spans = list(zip(edges[:-1], edges[1:]))
    start = text.index(part)
    end = start + len(part)
    inside = [i for i, (s, e) in enumerate(spans) if e > start and s < end]
    return ids, inside[0], inside[-1] + 1, spans, start


PAGE_HESITATION = {}


def page_hesitation(env, ids, a, b):
    """At each position of ids[a:b], how undecided the model is about the token that follows
    (bits), reading ids[:b] in one pass with nothing changed. Placeholder tokens are left out
    of the distribution, as when it writes."""
    key = sha(json.dumps([list(map(int, ids[:b])), a]))
    if key not in PAGE_HESITATION:
        mx = env.mx
        TAPS.clear()
        HIDE["sliding"] = HIDE["global"] = None
        logits = env.model(mx.array(list(map(int, ids[:b])))[None])[0, a:b, :].astype(mx.float32)
        logits = mx.where(env.never[0], -1e9, logits)
        logp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
        PAGE_HESITATION[key] = np.array(-(mx.exp(logp) * logp).sum(axis=-1) / math.log(2))
    return PAGE_HESITATION[key]


def lost_positions(spans, start, picks, a, b):
    lost = [(start + wa, start + wb) for wa, wb, gone in picks if gone]
    return [i for i in range(a, b) if any(spans[i][1] > wa and spans[i][0] < wb for wa, wb in lost)]


def write(env, ids, max_tokens, seed, lean=None, fade=None, read_upto=None, temperature=0.7, lean_layer=None):
    """Sample a continuation of `ids` and keep what the model was doing while it wrote.

    lean       a vector added at env.layer on every position from the last prompt token on
    lean_layer add it at this layer instead. The states kept are still those of env.layer;
               when the lean is added below that layer they are no longer a clean reading
               of the words alone (the addition has passed through them), so read the
               written tokens again with `read_ids` before measuring anything on them
    read_upto  read the first read_upto tokens in one pass and the rest of the prompt one
               token at a time (the route every page condition takes, faded or not)
    fade       {"dim": {"positions", "factor", "layers"}} scales the kept values at those
               positions after the first pass; {"hide": {"positions", "layers"}} keeps
               those positions out of attention from then on; {"look": {"positions",
               "bias", "layers"}} adds the bias to every head's attention score for those
               positions from then on. layers: all, sliding, global
    """
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler
    mx, model = env.mx, env.model
    sampler = make_sampler(temp=temperature, top_p=0.95, top_k=64) if temperature > 0 else make_sampler(temp=0.0)
    n = len(ids)
    first = read_upto if read_upto is not None else n - 1
    hide, dim, look = (fade or {}).get("hide"), (fade or {}).get("dim"), (fade or {}).get("look")
    if hide and look:
        raise ValueError("a fade hides positions or tilts attention toward them, not both")
    if (hide or look) and env.window and n + max_tokens > env.window:
        raise SystemExit(f"{n} prompt tokens and {max_tokens} to write do not fit the sliding window of {env.window}")
    cache = make_prompt_cache(model)
    tokens = mx.array(ids)
    vec = None if lean is None else mx.array(lean)
    box = {"adding": False}

    add_at = env.layer if lean_layer is None else int(lean_layer)

    def tap(h):                                  # at env.layer: keep the state, and add there if that is the lean's layer
        box["h"] = h[0, -1, :]
        return h + vec.astype(h.dtype) if (vec is not None and box["adding"] and add_at == env.layer) else h

    def push(h):                                 # at another layer: add only
        return h + vec.astype(h.dtype) if box["adding"] else h

    hesitation, surprise, states, out, sinks, ended = [], [], [], [], [], False
    TAPS.clear()
    HIDE["sliding"] = HIDE["global"] = None
    try:
        if first > 0:
            model(tokens[None, :first], cache=cache)
            mx.eval([c.state for c in cache])
        if dim:
            for c, kind in zip(cache, env.kinds):
                if dim["layers"] in ("all", kind):
                    scale = np.ones(c.values.shape[2], dtype=np.float32)
                    scale[[p for p in dim["positions"] if p < len(scale)]] = dim["factor"]
                    c.values = c.values * mx.array(scale)[None, None, :, None].astype(c.values.dtype)
            mx.eval([c.state for c in cache])
        visible = {}
        if hide:
            flags = np.ones((1, n + max_tokens + 1), dtype=bool)
            flags[0, hide["positions"]] = False
            for kind in ("sliding", "global"):
                if hide["layers"] in ("all", kind):
                    visible[kind] = mx.array(flags)
        if look:
            tilt = np.zeros((1, n + max_tokens + 1), dtype=np.float32)
            tilt[0, look["positions"]] = look["bias"]
            for kind in ("sliding", "global"):
                if look["layers"] in ("all", kind):
                    visible[kind] = mx.array(tilt)
        TAPS[env.layer] = tap
        if vec is not None and add_at != env.layer:
            TAPS[add_at] = push

        def step(position, token):
            for kind, flags in visible.items():
                HIDE[kind] = flags[:, :position + 1]
            return model(token[None], cache=cache)

        for position in range(first, n - 1):          # the rest of the prompt, one token at a time
            mx.eval(step(position, tokens[position:position + 1]))
        mx.random.seed(int(seed))
        y = tokens[n - 1:n]
        box["adding"] = True
        for i in range(max_tokens):
            logits = step(n - 1 + i, y)[:, -1, :].astype(mx.float32)
            sink = mx.exp(mx.logsumexp(mx.where(env.never, logits, -1e9), axis=-1) - mx.logsumexp(logits, axis=-1))
            logits = mx.where(env.never, -1e9, logits)
            logp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
            y = sampler(logp)
            token = int(y.item())
            if token in env.stops:
                ended = True
                break
            sinks.append(float(sink.item()))
            hesitation.append(float((-(mx.exp(logp) * logp).sum()).item()) / math.log(2))
            surprise.append(float(-logp[0, token].item()) / math.log(2))
            states.append(np.array(box["h"].astype(mx.float32)))
            out.append(token)
    finally:
        TAPS.clear()
        HIDE["sliding"] = HIDE["global"] = None
    return {"text": env.tokenizer.decode(out), "tokens": len(out), "ended": ended, "hesitation": hesitation,
            "surprise": surprise, "sink": sinks, "pieces": [env.tokenizer.decode([t]) for t in out], "ids": out,
            "states": np.stack(states) if states else np.zeros((0, 1), dtype=np.float32)}


def kept_text(result):
    """The entry as it is kept and shown again: whole if the model ended it, else cut back."""
    return result["text"].strip() if result["ended"] else trim(result["text"])


def prepared(env, text, max_tokens):
    """A stored entry as this instrument would have kept it: its first max_tokens tokens,
    cut back to a whole sentence if that shortened it."""
    tok = env.tokenizer
    body = list(tok.encode(text, add_special_tokens=False))
    return text.strip() if len(body) <= max_tokens else trim(tok.decode(body[:max_tokens]))


def read_entry(env, text):
    """The model's state, hesitation and surprise at each token of a stored entry, read as
    if it were being written after the no-page prompt (the contract and Mike's note)."""
    mx, model, tok = env.mx, env.model, env.tokenizer
    prompt = render(env, journal_messages())
    body = list(tok.encode(text, add_special_tokens=False))
    ids = prompt + body
    seen = {}
    TAPS.clear()
    TAPS[env.layer] = lambda h: (seen.__setitem__("h", h[0].astype(mx.float32)), h)[1]
    try:
        logits = model(mx.array(ids)[None])
    finally:
        TAPS.clear()
    a = len(prompt) - 1                              # the state at position i chooses token i + 1
    rows = logits[0, a:len(ids) - 1, :].astype(mx.float32)
    logp = rows - mx.logsumexp(rows, axis=-1, keepdims=True)
    hes = -(mx.exp(logp) * logp).sum(axis=-1) / math.log(2)
    sur = -mx.take_along_axis(logp, mx.array(body)[:, None], axis=-1)[:, 0] / math.log(2)
    states = seen["h"][a:len(ids) - 1, :]
    mx.eval(hes, sur, states)
    return {"states": np.array(states), "hesitation": np.array(hes).tolist(), "surprise": np.array(sur).tolist(),
            "tokens": len(body)}


def read_ids(env, body, layers):
    """The states at each of `layers` at each token of `body` (token ids), read in one pass
    after the no-page prompt with nothing added: {layer: (tokens, width) array}."""
    mx, model = env.mx, env.model
    prompt = render(env, journal_messages())
    ids = prompt + [int(t) for t in body]
    seen = {}

    def keep(layer):
        return lambda h: (seen.__setitem__(layer, h[0].astype(mx.float32)), h)[1]

    TAPS.clear()
    for layer in layers:
        TAPS[layer] = keep(layer)
    try:
        mx.eval(model(mx.array(ids)[None]))
    finally:
        TAPS.clear()
    a = len(prompt) - 1                              # the state at position i chooses token i + 1
    return {layer: np.array(seen[layer][a:len(ids) - 1, :]) for layer in layers}


def signals(result):
    h, s = result["hesitation"], result["surprise"]
    sink = result.get("sink") or []
    return {"hesitation_mean": round(sum(h) / len(h), 3) if h else None,
            "surprise_mean": round(sum(s) / len(s), 3) if s else None,
            "sink_steps": sum(v > 0.5 for v in sink), "sink_max": round(max(sink), 4) if sink else None,
            "hesitation": [round(v, 2) for v in h], "pieces": result.get("pieces")}


# ---------------------------------------------------------------- check

def check(a):
    env = load_model(a.model, a.layer)
    page = prepared(env, corpus(a.corpus, PAGE_TURNS)[0]["text"], 300)
    messages = journal_messages(page)
    ids, p0, p1, spans, start = locate(env, messages, page)
    span_text = env.tokenizer.decode(ids[p0:p1])
    print(f"layers {len(env.kinds)} ({env.kinds.count('sliding')} sliding, {env.kinds.count('global')} global); window {env.window}")
    names = [env.tokenizer.decode([i]) for i in env.placeholders]
    print(f"placeholder tokens never sampled: {len(names)}, such as {names[:6]} ... {names[-3:]}; stop tokens {[env.tokenizer.decode([i]) for i in env.stops]}")
    print(f"prompt {len(ids)} tokens; page at [{p0}, {p1}) = {p1 - p0} tokens; span starts {span_text[:36]!r} ends {span_text[-36:]!r}")
    print(f"                              page starts {page[:36]!r} ends {page[-36:]!r}")
    everything = list(range(p0, p1))
    routes = [
        ("one pass", {}),
        ("token by token after the page", {"read_upto": p1}),
        ("... hiding nothing", {"read_upto": p1, "fade": {"hide": {"positions": [], "layers": "all"}}}),
        ("... values x 1.0", {"read_upto": p1, "fade": {"dim": {"positions": everything, "factor": 1.0, "layers": "all"}}}),
        ("far: page hidden from sliding layers", {"read_upto": p1, "fade": {"hide": {"positions": everything, "layers": "sliding"}}}),
        ("near: page hidden from global layers", {"read_upto": p1, "fade": {"hide": {"positions": everything, "layers": "global"}}}),
        ("page hidden from every layer", {"read_upto": p1, "fade": {"hide": {"positions": everything, "layers": "all"}}}),
        ("values x 0", {"read_upto": p1, "fade": {"dim": {"positions": everything, "factor": 0.0, "layers": "all"}}}),
    ]
    texts = {}
    for label, kw in routes:
        t = time.time()
        r = write(env, ids, a.max_tokens, a.seed, temperature=0.0, **kw)
        texts[label] = r["text"]
        print(f"  {label:38} {time.time() - t:5.1f}s  {' '.join(r['text'].split())[:150]}")
    stepwise = [texts[label] for label, _ in routes[1:4]]
    shared = 0
    for x, y in zip(texts["one pass"], stepwise[0]):
        if x != y:
            break
        shared += 1
    print(f"the three neutral token-by-token routes give one text: {len(set(stepwise)) == 1}; "
          f"it shares its first {shared} of {len(stepwise[0])} characters with the one-pass route "
          f"(the two routes round differently; every page condition takes the token-by-token one)")
    t = time.time()
    r = write(env, render(env, journal_messages()), a.max_tokens, a.seed)
    per_token = (time.time() - t) / max(1, r["tokens"])
    again = read_entry(env, r["text"])
    m1, m2 = r["states"].mean(axis=0), again["states"].mean(axis=0)
    cos = float(m1 @ m2 / (np.linalg.norm(m1) * np.linalg.norm(m2)))
    print(f"no page, sampled: {r['tokens']} tokens at {per_token:.2f}s each; mean hesitation {np.mean(r['hesitation']):.2f} bits")
    print(f"states while writing against states when the same text is read again: {r['states'].shape[0]} and "
          f"{again['states'].shape[0]} positions, cosine of the two mean states {cos:.4f}, hesitation {np.mean(again['hesitation']):.2f}")


# ---------------------------------------------------------------- ground

def ground(a):
    set_dimensions(a.directions, a.units)
    env = load_model(a.model, a.layer)
    os.makedirs(a.out, exist_ok=True)
    entries = corpus(a.corpus, GROUND_TURNS, a.per_arm)
    if len(entries) <= PCS:
        raise SystemExit(f"{len(entries)} grounding entries cannot give {PCS} directions; give more (--per-arm) or fewer")
    print(f"reading {len(entries)} stored entries at layer {a.layer}", flush=True)
    read = []
    for i, e in enumerate(entries):
        e["text"] = prepared(env, e["text"], a.max_tokens)
        read.append(read_entry(env, e["text"]))
        if (i + 1) % 10 == 0:
            print(f"  {i + 1} read", flush=True)
    fit_ground(a, env, entries, read, a.out)
    for spec in a.also:
        # the same entries, read once, fitted again at other dimensions into a folder of their own
        directions, units, out = spec.split(":", 2)
        set_dimensions(int(directions), int(units))
        if len(entries) <= PCS:
            raise SystemExit(f"{len(entries)} grounding entries cannot give {PCS} directions")
        os.makedirs(out, exist_ok=True)
        print(f"fitting again: {PCS} directions, {BANDS[0][0]} units a band, into {out}", flush=True)
        fit_ground(a, env, entries, read, out)


def fit_ground(a, env, entries, read, out):
    """Everything `ground` saves, fitted from entries already read, at the dimensions now set."""
    means = np.stack([r["states"].mean(axis=0) for r in read])
    mu = means.mean(axis=0)
    nu = float(np.mean(np.concatenate([np.linalg.norm(r["states"], axis=1) for r in read])))
    _, s, vt = np.linalg.svd(means - mu, full_matrices=False)
    if vt.shape[0] < PCS:
        raise SystemExit(f"{len(means)} entries of width {means.shape[1]} give at most {vt.shape[0]} directions, not {PCS}")
    pcs = vt[:PCS]
    explained = float((s[:PCS] ** 2).sum() / (s ** 2).sum())
    coords = np.concatenate([(r["states"] - mu) @ pcs.T for r in read])
    hes = np.concatenate([np.asarray(r["hesitation"]) for r in read])
    sur = np.concatenate([np.asarray(r["surprise"]) for r in read])
    g = {"mu": mu.astype(np.float32), "nu": nu, "pcs": pcs.astype(np.float32), "pc_sd": coords.std(axis=0),
         "hes_mean": float(hes.mean()), "hes_sd": float(hes.std()), "sur_mean": float(sur.mean()), "sur_sd": float(sur.std())}

    # the reservoir hears every grounding entry in turn; its readout learns to give back the
    # running mean of what it heard (coordinates, and hesitation)
    reservoir = Reservoir(PCS + 2, seed=a.seed)
    xs, ys, ends = [], [], []
    running = np.zeros(PCS + 1)
    for r in read:
        for row in inputs(g, r["states"], r["hesitation"], r["surprise"]):
            x = reservoir.step(row)
            running = running + (row[:PCS + 1] - running) / EMA
            xs.append(np.append(x, 1.0))
            ys.append(running.copy())
        ends.append(len(xs) - 1)
    xs, ys = np.array(xs), np.array(ys)
    warm = 400

    def fit(lo, hi):
        x, y = xs[lo:hi], ys[lo:hi]
        return np.linalg.solve(x.T @ x + a.ridge * np.eye(x.shape[1]), x.T @ y).T

    split = int(len(xs) * 0.75)
    held = fit(warm, split)
    pred = xs[split:] @ held.T
    resid = ((ys[split:] - pred) ** 2).sum(axis=0)
    total = ((ys[split:] - ys[split:].mean(axis=0)) ** 2).sum(axis=0)
    r2 = 1 - resid / total
    g["w_out"] = fit(warm, len(xs))

    # how much of an entry's direction survives the squeeze into PCS directions, and into the reservoir
    dirs = np.stack([unit(m - mu) for m in means])
    inside = [float(np.linalg.norm(pcs @ d)) for d in dirs]
    echoes = [float(echo_direction(g, xs[i][:-1]) @ dirs[j]) for j, i in enumerate(ends) if i >= warm]
    cosines = dirs @ dirs.T
    off = cosines[~np.eye(len(dirs), dtype=bool)]
    same_arm = [cosines[i, j] for i in range(len(dirs)) for j in range(len(dirs)) if i != j and entries[i]["arm"] == entries[j]["arm"]]
    other_arm = [cosines[i, j] for i in range(len(dirs)) for j in range(len(dirs)) if entries[i]["arm"] != entries[j]["arm"]]
    if BANDS != DEFAULT_BANDS:
        g["band_units"] = BANDS[0][0]                # kept only when not the default, so a default file is as before
    np.savez(os.path.join(out, "ground.npz"), **g)
    meta = {"format": FORMAT, "model": a.model, "layer": a.layer, "width": int(mu.shape[0]), "created_at": now(),
            "entries": [{"id": e["id"], "sha256": sha(e["text"]), "tokens": r["tokens"]} for e, r in zip(entries, read)],
            "tokens": int(len(hes)), "nu": round(nu, 2), "directions": PCS,
            "between_entry_variance_in_directions": round(explained, 3),
            "entry_direction_inside_directions_mean_cosine": round(float(np.mean(inside)), 3),
            "entry_direction_norm_over_nu_mean": round(float(np.mean(np.linalg.norm(means - mu, axis=1))) / nu, 4),
            "entry_cosine_same_arm_mean": round(float(np.mean(same_arm)), 3),
            "entry_cosine_other_arm_mean": round(float(np.mean(other_arm)), 3),
            "entry_cosine_abs_mean": round(float(np.mean(np.abs(off))), 3),
            "hesitation": {"mean": round(g["hes_mean"], 3), "sd": round(g["hes_sd"], 3)},
            "surprise": {"mean": round(g["sur_mean"], 3), "sd": round(g["sur_sd"], 3)},
            "reservoir": {"units": sum(k for k, _ in BANDS), "bands": BANDS, "seed": a.seed, "inputs": PCS + 2,
                          "readout_target": f"running mean over {EMA:.0f} tokens of the heard coordinates and hesitation",
                          "ridge": a.ridge, "held_out_r2_coordinates_mean": round(float(r2[:PCS].mean()), 3),
                          "held_out_r2_coordinates_min": round(float(r2[:PCS].min()), 3),
                          "held_out_r2_hesitation": round(float(r2[PCS]), 3),
                          "echo_cosine_with_entry_direction_mean": round(float(np.mean(echoes)), 3)}}
    saved = os.path.join(os.path.dirname(out.rstrip("/")), "inject-12b", "vectors.safetensors")
    if a.vectors or os.path.exists(saved):
        other = float(env.mx.load(a.vectors or saved)["layer_norm"][a.layer].item())
        meta["nu_over_injection_layer_norm"] = round(nu / other, 3)
    with open(os.path.join(out, "ground.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    for k, v in meta.items():
        if k != "entries":
            print(f"  {k}: {v}")


# ---------------------------------------------------------------- E1: a lean and nothing else

def lean(a):
    env = load_model(a.model, a.layer)
    g = load_ground(a.ground)
    os.makedirs(a.out, exist_ok=True)
    sources = corpus(a.corpus, SOURCE_TURNS)[:a.sources]
    for s in sources:
        s["text"] = prepared(env, s["text"], a.max_tokens)
        s["dir"] = direction(g, read_entry(env, s["text"])["states"])
    with open(os.path.join(a.out, "sources.json"), "w", encoding="utf-8") as f:
        json.dump([{"id": s["id"], "text": s["text"], "sha256": sha(s["text"])} for s in sources], f, ensure_ascii=False, indent=1)
    path = os.path.join(a.out, "trials-lean.jsonl")
    done = {(r["source"], r["strength"], r["seed"]) for r in read_rows(path)}
    ids = render(env, journal_messages())
    plan = [(None, 0.0, seed) for seed in a.seeds]
    plan += [(s, strength, seed) for seed in a.seeds for strength in a.strengths
             for s in (sources[:a.ladder] if a.ladder else sources)]
    for s, strength, seed in plan:
        key = (s["id"] if s else None, strength, seed)
        if key in done:
            continue
        t = time.time()
        r = write(env, ids, a.max_tokens, seed, lean=lean_vector(g, s["dir"], strength) if s else None)
        d = direction(g, r["states"])
        row = {"format": FORMAT, "protocol": "lean", "model": a.model, "layer": a.layer, "source": key[0],
               "strength": strength, "seed": seed, "prompt_sha256": sha(json.dumps(ids)), "text": kept_text(r),
               "tokens": r["tokens"], "ended": r["ended"], **signals(r),
               "cos_sources": {x["id"]: round(float(d @ x["dir"]), 4) for x in sources},
               "seconds": round(time.time() - t, 1), "at": now()}
        append(path, row)
        print(f"lean {str(key[0]):28} x{strength:<5} seed {seed} · {r['tokens']} tok · {row['seconds']}s · "
              f"{' '.join(row['text'].split())[:90]}", flush=True)


# ---------------------------------------------------------------- E4: the lean at different depths

def depth(a):
    """The lean of E1, added at one layer after another; the entry it leaves is read clean at a.layer.

    For every layer asked for, the grounding entries and the sources are read once with every
    such layer tapped: the layer's mean state over the grounding entries, its mean norm, and
    each source's mean state there. A trial adds `strength x that layer's norm x the source's
    unit direction at that layer` at that layer while the model writes with no page. What is
    measured is always the same thing: the written tokens are read again with nothing added,
    and their mean state at a.layer, taken from the grounding mean of `ground.npz`, is
    compared with every source's direction at a.layer, exactly as E1 compared them."""
    env = load_model(a.model, a.layer)
    g = load_ground(a.ground)
    os.makedirs(a.out, exist_ok=True)
    tok = env.tokenizer
    layers = sorted(set(a.layers))
    every = sorted(set(layers) | {a.layer})
    sources = corpus(a.corpus, SOURCE_TURNS)
    for s in sources:
        s["text"] = prepared(env, s["text"], a.max_tokens)
    store = os.path.join(a.out, "depth.npz")
    if not os.path.exists(store):
        grounding = corpus(a.corpus, GROUND_TURNS)
        print(f"reading {len(grounding)} grounding entries and {len(sources)} sources at layers {every}", flush=True)
        means, norms = {L: [] for L in every}, {L: [] for L in every}
        for e in grounding:
            got = read_ids(env, tok.encode(prepared(env, e["text"], a.ground_tokens), add_special_tokens=False), every)
            for L in every:
                means[L].append(got[L].mean(axis=0))
                norms[L].append(np.linalg.norm(got[L], axis=1))
        kept = {"layers": np.array(every), "source_ids": np.array([s["id"] for s in sources])}
        report = {"format": FORMAT, "model": a.model, "read_at": a.layer, "grounding_entries": len(grounding),
                  "sources": [s["id"] for s in sources], "layers": {}}
        at_source = {L: [] for L in every}
        for s in sources:
            got = read_ids(env, tok.encode(s["text"], add_special_tokens=False), every)
            for L in every:
                at_source[L].append(got[L].mean(axis=0))
        for L in every:
            mu = np.mean(means[L], axis=0)
            nu = float(np.mean(np.concatenate(norms[L])))
            src = np.stack(at_source[L])
            dirs = np.stack([unit(m - mu) for m in src])
            i, j = np.triu_indices(len(dirs), 1)
            kept[f"mu_{L}"], kept[f"nu_{L}"], kept[f"src_{L}"] = mu.astype(np.float32), nu, src.astype(np.float32)
            report["layers"][str(L)] = {"norm": round(nu, 2),
                                        "source_from_mean_over_norm": round(float(np.mean(np.linalg.norm(src - mu, axis=1))) / nu, 4),
                                        "cosine_between_sources": round(float((dirs @ dirs.T)[i, j].mean()), 4)}
        mu_read = kept[f"mu_{a.layer}"]
        report["read_layer_mean_cosine_with_ground"] = round(float(unit(mu_read) @ unit(g["mu"])), 5)
        report["read_layer_norm_over_ground_norm"] = round(kept[f"nu_{a.layer}"] / float(g["nu"]), 4)
        np.savez(store, **kept)
        with open(os.path.join(a.out, "depth.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1)
        print("depth grounding: " + json.dumps(report), flush=True)
    with np.load(store) as z:
        z = {k: z[k] for k in z.files}
    if [str(x) for x in z["source_ids"]] != [s["id"] for s in sources]:
        raise SystemExit(f"{store} was made for other sources; move the folder aside to start over")
    missing = [L for L in every if f"mu_{L}" not in z]
    if missing:
        raise SystemExit(f"{store} has no layers {missing}; move the folder aside to start over")
    read_dirs = np.stack([unit(m - g["mu"]) for m in z[f"src_{a.layer}"]])
    with open(os.path.join(a.out, "sources.json"), "w", encoding="utf-8") as f:
        json.dump([{"id": s["id"], "text": s["text"], "sha256": sha(s["text"])} for s in sources], f, ensure_ascii=False, indent=1)
    path = os.path.join(a.out, "trials-depth.jsonl")
    done = {(r["added_at"], r["source"], r["strength"], r["seed"]) for r in read_rows(path)}
    ids = render(env, journal_messages())
    chosen = [k for k, s in enumerate(sources) if s["id"] in a.only] if a.only else list(range(min(a.sources, len(sources))))
    plan = [(None, None, 0.0, seed) for seed in a.seeds]
    plan += [(L, k, strength, seed) for seed in a.seeds for L in layers for strength in a.strengths for k in chosen]
    for L, k, strength, seed in plan:
        key = (L, sources[k]["id"] if k is not None else None, strength, seed)
        if key in done:
            continue
        t = time.time()
        vec = None
        if k is not None:
            vec = (unit(z[f"src_{L}"][k] - z[f"mu_{L}"]) * (strength * float(z[f"nu_{L}"]))).astype(np.float32)
        r = write(env, ids, a.max_tokens, seed, lean=vec, lean_layer=L)
        if not r["tokens"]:
            print(f"depth {key}: nothing written", flush=True)
            continue
        clean = unit(read_ids(env, r["ids"], [a.layer])[a.layer].mean(axis=0) - g["mu"])
        written = direction(g, r["states"])
        row = {"format": FORMAT, "protocol": "depth", "model": a.model, "layer": a.layer, "read_at": a.layer, "added_at": L,
               "source": key[1], "strength": strength, "seed": seed, "prompt_sha256": sha(json.dumps(ids)),
               "text": kept_text(r), "tokens": r["tokens"], "ended": r["ended"], **signals(r),
               "cos_sources": {s["id"]: round(float(clean @ read_dirs[n]), 4) for n, s in enumerate(sources)},
               "cos_sources_while_writing": {s["id"]: round(float(written @ read_dirs[n]), 4) for n, s in enumerate(sources)},
               "seconds": round(time.time() - t, 1), "at": now()}
        append(path, row)
        print(f"depth layer {str(L):>4} {str(key[1]):28} x{strength:<5} seed {seed} · {r['tokens']} tok · {row['seconds']}s · "
              f"{' '.join(row['text'].split())[:80]}", flush=True)


# ---------------------------------------------------------------- E2: a faded record

def faded(env, page, condition, closing, seed_tag):
    """The prompt ids and the keyword arguments of `write` for one page under one condition."""
    c = parse_condition(condition)
    info = {"condition": c["name"], "kind": c["kind"], "amount": c.get("amount")}
    if c["kind"] == "none":
        return render(env, journal_messages(None, closing)), {}, info
    picks = pick_words(page, c["amount"], seed_tag) if c["kind"] in ("mask", "blank", "tear") else None
    shown = tear(page, picks) if c["kind"] == "tear" else page
    ids, p0, p1, spans, start = locate(env, journal_messages(shown, closing), shown)
    everything = list(range(p0, p1))
    kw = {"read_upto": p1}
    if c["kind"] == "far":
        kw["fade"] = {"hide": {"positions": everything, "layers": "sliding"}}
    elif c["kind"] == "near":
        kw["fade"] = {"hide": {"positions": everything, "layers": "global"}}
    elif c["kind"] == "gone":
        kw["fade"] = {"hide": {"positions": everything, "layers": "all"}}
    elif c["kind"] == "dim":
        where = c.get("where")
        some = (heading_positions(spans, start, p0) if where == "heading"
                else list(range(1, p0)) if where == "before" else everything)
        if where:
            info["where"], info["positions_scaled"] = where, len(some)
        kw["fade"] = {"dim": {"positions": some, "factor": c["amount"],
                              "layers": where if where in ("sliding", "global") else "all"}}
    elif c["kind"] in ("keep", "look"):
        words = set(lost_positions(spans, start, pick_words(page, 1.0, seed_tag), p0, p1))
        pieces = [env.tokenizer.decode([ids[i]]) for i in everything]
        hes = page_hesitation(env, ids, p0, p1) if c["which"] in ("crux", "fork", "calm", "chosen") else None
        kept = kept_positions(c["which"], c.get("count"), everything, words, pieces, seed_tag, hes)
        info["positions_kept"] = len(kept)
        info["which"] = c["which"]
        if c["which"] != "page":
            info["kept_pieces"] = [pieces[i - p0] for i in kept][:80]
            info["kept_breaks"] = sum(i not in words for i in kept)
            info["kept_stops"] = sum(bool(STOP_PIECE.match(pieces[i - p0].strip())) for i in kept)
            # the three tokens after each named position: what the page went on to say there
            info["after_kept"] = [env.tokenizer.decode(ids[i + 1:min(i + 4, p1)]) for i in kept][:80]
        if hes is not None:
            info["hesitation_page"] = round(float(np.mean(hes)), 3)
            info["hesitation_kept"] = round(float(np.mean([hes[i - p0] for i in kept])), 3) if kept else None
        if c["kind"] == "keep":
            stay = set(kept)
            kw["fade"] = {"hide": {"positions": [i for i in everything if i not in stay], "layers": "all"}}
        else:
            info["bias"] = c["bias"]
            kw["fade"] = {"look": {"positions": kept, "bias": c["bias"], "layers": "all"}}
    elif c["kind"] in ("mask", "blank"):
        some = lost_positions(spans, start, picks, p0, p1)
        info["positions_lost"] = len(some)
        kw["fade"] = ({"hide": {"positions": some, "layers": "all"}} if c["kind"] == "mask"
                      else {"dim": {"positions": some, "factor": 0.0, "layers": "all"}})
    if picks is not None:
        info["lost_words"] = [page[wa:wb] for wa, wb, gone in picks if gone]
    info["page_tokens"] = p1 - p0
    return ids, kw, info


def fade(a):
    env = load_model(a.model, a.layer)
    g = load_ground(a.ground)
    os.makedirs(a.out, exist_ok=True)
    pages = corpus(a.corpus, PAGE_TURNS)[:a.pages]
    for p in pages:
        p["text"] = prepared(env, p["text"], a.page_tokens)
        p["dir"] = direction(g, read_entry(env, p["text"])["states"])
    with open(os.path.join(a.out, "pages.json"), "w", encoding="utf-8") as f:
        json.dump([{"id": p["id"], "text": p["text"], "sha256": sha(p["text"])} for p in pages], f, ensure_ascii=False, indent=1)
    protocol, closing = QUESTIONS["read" if a.question else a.ask] if (a.question or a.ask) else ("fade", NOTE)
    path = os.path.join(a.out, f"trials-{protocol}.jsonl")
    done = {(r["page"], r["condition"], r["seed"]) for r in read_rows(path)}
    for seed in a.seeds:
        for p in pages:
            for condition in a.conditions:
                if (p["id"], condition, seed) in done:
                    continue
                t = time.time()
                ids, kw, info = faded(env, p["text"], condition, closing, p["id"])
                r = write(env, ids, a.max_tokens, seed, **kw)
                d = direction(g, r["states"]) if r["tokens"] else None
                row = {"format": FORMAT, "protocol": protocol, "model": a.model, "layer": a.layer, "page": p["id"],
                       **info, "seed": seed, "prompt_tokens": len(ids), "text": kept_text(r), "tokens": r["tokens"],
                       "ended": r["ended"], **signals(r),
                       "cos_pages": {x["id"]: round(float(d @ x["dir"]), 4) for x in pages} if d is not None else {},
                       "seconds": round(time.time() - t, 1), "at": now()}
                append(path, row)
                print(f"{protocol} {p['id']:26} {condition:10} · {r['tokens']} tok · {row['seconds']}s · "
                      f"{' '.join(row['text'].split())[:90]}", flush=True)


# ---------------------------------------------------------------- chains

class Arm:
    def __init__(self, name, out, width):
        self.name, self.dir = name, os.path.join(out, name)
        os.makedirs(self.dir, exist_ok=True)
        self.rows = read_rows(self.path("entries.jsonl"))
        n = len(self.rows)
        self.dirs = self.load("dirs.npy", (0, width))[:n]              # each entry's own direction
        self.leans = self.load("leans.npy", (0, width))[:n]            # the unit direction returned at each turn (zeros: none)
        self.states = self.load("reservoir.npy", (0, sum(k for k, _ in BANDS)))[:n]   # the reservoir after each entry
        self.means = self.load("means.npy", (0, width))[:n]            # each entry's mean state, before any centre is taken
        if min(len(self.dirs), len(self.leans), len(self.states), len(self.means)) < n:
            raise SystemExit(f"{self.dir}: arrays are shorter than entries.jsonl; move the folder aside to start over")
        # What the reservoir heard, token by token, so that other reservoirs can be played the same
        # input later without the model. heard_ends[i] is how many rows of `heard` exist once entry i
        # is in; entries written before this was kept add none.
        ends = self.load("heard_ends.npy", (0,))[:n].astype(np.int64)
        self.heard_ends = np.concatenate([ends, np.full(n - len(ends), ends[-1] if len(ends) else 0, dtype=np.int64)])
        self.heard = self.load("heard.npy", (0, PCS + 2))[:int(self.heard_ends[-1]) if n else 0]
        self.reservoir = Reservoir(PCS + 2)
        if n:
            self.reservoir.x = self.states[-1].copy()

    def path(self, name):
        return os.path.join(self.dir, name)

    def load(self, name, empty):
        return np.load(self.path(name)) if os.path.exists(self.path(name)) else np.zeros(empty, dtype=np.float32)

    def keep(self, row, d, leaned, state, mean_state, heard=None):
        """Arrays first, the row last: the row is what says the turn happened."""
        if heard is not None and len(heard):
            self.heard = np.vstack([self.heard, np.asarray(heard, dtype=np.float32)])
        self.heard_ends = np.append(self.heard_ends, len(self.heard))
        np.save(self.path("heard.npy"), self.heard)
        np.save(self.path("heard_ends.npy"), self.heard_ends)
        self.means = np.vstack([self.means, mean_state[None].astype(np.float32)])
        np.save(self.path("means.npy"), self.means)
        self.dirs = np.vstack([self.dirs, d[None].astype(np.float32)])
        self.leans = np.vstack([self.leans, leaned[None].astype(np.float32)])
        self.states = np.vstack([self.states, state[None].astype(np.float32)])
        np.save(self.path("dirs.npy"), self.dirs)
        np.save(self.path("leans.npy"), self.leans)
        np.save(self.path("reservoir.npy"), self.states)
        append(self.path("entries.jsonl"), row)
        self.rows.append(row)


def returned(arm, turn, g, a, arms, ctx):
    """What comes back to an arm at a turn: (unit direction or None, strength, record).
    ctx: the fresh replies' mean readout ("y") and settledness ("settled"), and the regulated arm's gain."""
    spec = ARMS[arm.name]
    kind = spec.get("lean")
    if kind is None or turn == 1:
        return None, 0.0, {}
    record, strength = {"lean": kind}, a.strength * spec.get("scale", 1.0)
    previous = arm.states[turn - 2]
    if kind == "latest":
        index = turn - 2
    elif kind == "random":
        index = random.Random(f"{a.seed}:{arm.name}:{turn}").choice(candidates(turn))
    elif kind in ("near", "far"):
        pool = candidates(turn)
        keys = slow(arm.states[:turn - 1])
        centre = keys.mean(axis=0)
        now_key = unit(keys[-1] - centre)
        likeness = {j: float(unit(keys[j] - centre) @ now_key) for j in pool}
        index = (max if kind == "near" else min)(likeness, key=likeness.get) if len(pool) > 1 else pool[0]
        record["likeness"] = {str(j + 1): round(v, 3) for j, v in likeness.items()}
    if kind in ("latest", "random", "near", "far"):
        d = arm.dirs[index]
        record["source_turn"] = index + 1
        if spec.get("tail"):
            # leans[turn - 2] is what was passed at the turn before (zeros at turn 1, so turn 2 is the plain lean)
            d = unit(d.astype(np.float64) + spec["tail"] * arm.leans[turn - 2]).astype(np.float32)
            record["tail"] = spec["tail"]
    elif kind == "echo":
        d = echo_direction(g, previous, ctx["y"])
    elif kind == "yoked":
        other = arms[spec["of"]]
        if len(other.leans) < turn:
            return "wait", 0.0, {}
        d = other.leans[turn - 1]
        record["of"] = spec["of"]
    record["cos_previous_entry"] = round(float(d @ arm.dirs[turn - 2]), 4)
    if spec.get("strength") == "regulated":
        settled = -float(read_out(g, previous)[PCS]) - ctx["settled"]   # above zero: less hesitant than fresh replies
        strength = strength * min(1.4, max(0.5, 1 + ctx["gain"] * settled))
        record["settled"] = round(settled, 3)
    record["strength"] = round(strength, 4)
    return d, strength, record


def fresh_centre(env, g, a):
    """What an entry written with nothing returned looks like, measured before the chains.

    A chain's entries are replies to one unchanging note. Taken from the mean of the grounding
    entries (stored entries from the middle of long December runs), any two such replies point
    the same way (cosine 0.72 in the four-turn bench of December 16), so a lean made that way
    is mostly one constant vector and only partly the entry it came from. Here `--fresh`
    replies are written with nothing returned, at seeds no arm uses. Their mean state becomes
    the centre the chains' directions are taken from; the reservoir's mean readout over them
    the centre of its echo; its mean settledness over them the level the regulated arm reads
    against. Kept in the chains' folder; a rerun loads it.
    """
    path = os.path.join(a.out, "fresh.npz")
    if os.path.exists(path):
        with np.load(path) as z:
            return {k: (z[k] if z[k].ndim else float(z[k])) for k in z.files}
    ids = render(env, journal_messages())
    rows_path = os.path.join(a.out, "fresh.jsonl")
    if os.path.exists(rows_path):
        os.remove(rows_path)                     # an interrupted measurement starts over
    reservoir = Reservoir(PCS + 2)
    means, outs = [], []
    for k in range(1, a.fresh + 1):
        t = time.time()
        seed = turn_seed(a.seed, k, bump=2)
        r = write(env, ids, a.max_tokens, seed)
        if not r["tokens"]:
            continue
        for u in inputs(g, r["states"], r["hesitation"], r["surprise"]):
            reservoir.step(u)
        means.append(r["states"].mean(axis=0))
        outs.append(read_out(g, reservoir.x))
        append(rows_path, {"format": FORMAT, "fresh": k, "seed": seed, "model": a.model, "layer": a.layer,
                           "text": kept_text(r), "tokens": r["tokens"], "ended": r["ended"], **signals(r),
                           "seconds": round(time.time() - t, 1), "at": now()})
        print(f"fresh {k:2} · {r['tokens']} tok · {time.time() - t:.1f}s · {' '.join(r['text'].split())[:80]}", flush=True)
    if len(means) < 4:
        raise SystemExit("fewer than four fresh replies were written; no centre can be taken")
    means, outs = np.stack(means).astype(np.float64), np.stack(outs)
    mu = means.mean(axis=0)

    def pairs(d):
        i, j = np.triu_indices(len(d), 1)
        return float((d @ d.T)[i, j].mean())

    specific = means - mu
    later = outs[1:]                             # the reservoir starts empty: the first reply only charges it
    settled = -later[:, PCS]
    found = {"replies": int(len(means)), "max_tokens": a.max_tokens,
             "cosine_between_replies_from_grounding_mean": round(pairs(np.stack([unit(m - g["mu"]) for m in means])), 4),
             "cosine_between_replies_from_their_own_mean": round(pairs(np.stack([unit(m) for m in specific])), 4),
             "centre_shift_over_nu": round(float(np.linalg.norm(mu - g["mu"])) / float(g["nu"]), 4),
             "reply_from_own_centre_over_nu": round(float(np.mean(np.linalg.norm(specific, axis=1))) / float(g["nu"]), 4),
             f"share_of_a_reply_inside_the_{PCS}_directions": round(float(np.mean(
                 np.linalg.norm(specific @ g["pcs"].T, axis=1) / np.linalg.norm(specific, axis=1))), 4),
             "settled_mean": round(float(settled.mean()), 4), "settled_sd": round(float(settled.std(ddof=1)), 4),
             "written_at": now()}
    with open(os.path.join(a.out, "fresh.json"), "w", encoding="utf-8") as f:
        json.dump(found, f, indent=1)
    np.savez(path, mu=mu.astype(np.float32), y=later.mean(axis=0), settled_mean=float(settled.mean()),
             settled_sd=float(settled.std(ddof=1)), replies=float(len(means)))
    print("fresh centre: " + json.dumps(found), flush=True)
    with np.load(path) as z:
        return {k: (z[k] if z[k].ndim else float(z[k])) for k in z.files}


def chains(a):
    env = load_model(a.model, a.layer)
    g = load_ground(a.ground)
    os.makedirs(a.out, exist_ok=True)
    width = int(g["mu"].shape[0])
    for name in a.arms:
        if name not in ARMS:
            raise SystemExit(f"unknown arm {name!r}; known: {', '.join(ARMS)}")
        if ARMS[name].get("of") and ARMS[name]["of"] not in a.arms[:a.arms.index(name)]:
            raise SystemExit(f"{name} needs {ARMS[name]['of']} earlier in --arms")
    arms = {name: Arm(name, a.out, width) for name in a.arms}
    fresh = fresh_centre(env, g, a)
    centres = {"fresh": fresh["mu"].astype(np.float64), "ground": np.asarray(g["mu"], dtype=np.float64)}
    # one standard deviation of settledness over the fresh replies moves the regulated strength by 15%
    gain = a.gain if a.gain is not None else 0.15 / max(fresh["settled_sd"], 1e-6)
    ctx = {"y": fresh["y"], "settled": fresh["settled_mean"], "gain": gain}

    def from_centre(name, mean_state):
        return unit(np.asarray(mean_state, dtype=np.float64) - centres[ARMS[name].get("centre", "fresh")]).astype(np.float32)

    with open(os.path.join(a.out, "chains.json"), "w", encoding="utf-8") as f:
        json.dump({"format": FORMAT, "model": a.model, "layer": a.layer, "seed": a.seed, "arms": a.arms, "arm_specs": ARMS,
                   "strength": a.strength, "dim": a.dim, "gain": round(float(gain), 4), "gain_given": a.gain,
                   "fresh_replies": int(fresh["replies"]), "settled_mean": fresh["settled_mean"], "settled_sd": fresh["settled_sd"],
                   "centre": "directions are taken from the mean state of the fresh replies (fresh.npz); "
                             "an arm whose spec says centre: ground takes them from the grounding mean",
                   "max_tokens": a.max_tokens, "ground": a.ground,
                   "contract_sha256": sha(CONTRACT), "note": NOTE, "later": LATER, "written_at": now()}, f, indent=1)
    deadline = time.time() + a.max_hours * 3600
    for _ in range(a.turns):                     # a round: every arm writes its own next turn
        moved = False
        for arm in arms.values():
            turn = len(arm.rows) + 1
            if turn > a.turns:
                continue
            if os.path.exists(os.path.join(a.out, "STOP")) or time.time() > deadline:
                print("stopping: STOP file or time limit", flush=True)
                return
            t = time.time()
            spec = ARMS[arm.name]
            seed = turn_seed(a.seed, turn, spec.get("bump", 0))
            first = next((other for other in arms.values() if other.rows), None)
            if turn == 1 and first is not None:
                # nothing differs before the first entry, so it is written once and shared
                row = dict(first.rows[0], arm=arm.name, shared_from=first.name)
                arm.keep(row, from_centre(arm.name, first.means[0]), first.leans[0], first.states[0], first.means[0],
                         first.heard[:int(first.heard_ends[0])])
                arm.reservoir.x = first.states[0].copy()
                moved = True
                continue
            d, strength, record = returned(arm, turn, g, a, arms, ctx)
            if isinstance(d, str):               # a yoked arm whose source has not written this turn yet
                continue
            page = arm.rows[-1]["text"] if (spec.get("page") and turn > 1) else None
            kw = {}
            if page:
                ids, p0, p1, _, _ = locate(env, journal_messages(page), page)
                kw["read_upto"] = p1
                everything = list(range(p0, p1))
                if spec["page"] == "far":
                    kw["fade"] = {"hide": {"positions": everything, "layers": "sliding"}}
                elif spec["page"] == "dim":
                    kw["fade"] = {"dim": {"positions": everything, "factor": a.dim, "layers": "all"}}
                record = {"page": spec["page"], "page_tokens": p1 - p0, "source_turn": turn - 1}
            else:
                ids = render(env, journal_messages())
            r = write(env, ids, a.max_tokens, seed, lean=lean_vector(g, d, strength) if d is not None else None, **kw)
            if not r["tokens"]:
                print(f"{arm.name} turn {turn}: nothing written; arm left where it is", flush=True)
                continue
            mean_state = r["states"].mean(axis=0)
            own = from_centre(arm.name, mean_state)
            heard = inputs(g, r["states"], r["hesitation"], r["surprise"])
            for u in heard:
                arm.reservoir.step(u)
            state = arm.reservoir.x.copy()
            row = {"format": FORMAT, "arm": arm.name, "turn": turn, "seed": seed, "model": a.model, "layer": a.layer,
                   "prompt_tokens": len(ids), "prompt_sha256": sha(json.dumps(ids)), "returned": record,
                   "text": kept_text(r), "tokens": r["tokens"], "ended": r["ended"], **signals(r), "ids": r["ids"],
                   "cos_lean": round(float(own @ d), 4) if d is not None else None,
                   "cos_previous": round(float(own @ arm.dirs[-1]), 4) if len(arm.dirs) else None,
                   "settled_after": round(-float(read_out(g, state)[PCS]) - ctx["settled"], 3),
                   "seconds": round(time.time() - t, 1), "at": now()}
            arm.keep(row, own, d if d is not None else np.zeros(width, dtype=np.float32), state, mean_state, heard)
            moved = True
            print(f"{arm.name:12} turn {turn:3} · {r['tokens']} tok · {row['seconds']}s · {json.dumps(record)[:70]} · "
                  f"{' '.join(row['text'].split())[:70]}", flush=True)
        if not moved:
            break
    print("all turns written", flush=True)


# ---------------------------------------------------------------- command line

def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)

    def common(name, help_text, needs_ground=True):
        s = sub.add_parser(name, help=help_text)
        s.add_argument("--out", required=name != "check")
        s.add_argument("--corpus", required=name != "chains",
                       help="folder of December 15 12B arm folders (each with entries.jsonl)")
        s.add_argument("--model", default=MODEL)
        s.add_argument("--layer", type=int, default=LAYER)
        s.add_argument("--seed", type=int, default=SEED)
        s.add_argument("--max-tokens", type=int, default=320)
        if needs_ground:
            s.add_argument("--ground", required=True, help="ground.npz written by `ground`")
        return s

    s = common("check", "the instrument against itself", needs_ground=False)
    s.set_defaults(run=check, max_tokens=40)
    s = common("ground", "mean state, norm, directions, statistics and the reservoir's readout", needs_ground=False)
    s.add_argument("--ridge", type=float, default=1.0)
    s.add_argument("--directions", type=int, default=DEFAULT_PCS,
                   help="directions between entries the reservoir hears (default 16, as built); every later step takes it from ground.npz")
    s.add_argument("--units", type=int, default=DEFAULT_BANDS[0][0],
                   help="units in each of the reservoir's three bands (default 32, as built); kept in ground.npz when not 32")
    s.add_argument("--per-arm", type=int, default=None,
                   help="up to this many entries from each arm, spread over its turns, in place of the fixed grounding turns")
    s.add_argument("--also", nargs="*", default=[],
                   help="DIRECTIONS:UNITS:OUT; fit again from the same reading at these dimensions into OUT (one reading, two grounds)")
    s.add_argument("--vectors", help="vectors.safetensors of inject_thought.py, to report the two norms' ratio")
    s.set_defaults(run=ground)
    s = common("lean", "E1: entries written with only a lean")
    s.add_argument("--strengths", type=float, nargs="+", default=[0.15, 0.3, 0.45, 0.6])
    s.add_argument("--sources", type=int, default=12)
    s.add_argument("--ladder", type=int, default=0, help="use only the first N sources (a calibration ladder)")
    s.add_argument("--seeds", type=int, nargs="+", default=[SEED])
    s.set_defaults(run=lean)
    s = common("depth", "E4: the lean added at one layer after another, read clean at --layer")
    s.add_argument("--layers", type=int, nargs="+", default=[7, 13, 19, 25, 31, 34, 40])
    s.add_argument("--strengths", type=float, nargs="+", default=[0.15, 0.3, 0.6])
    s.add_argument("--sources", type=int, default=5, help="use the first N sources as leans (all are candidates)")
    s.add_argument("--only", nargs="*", default=[], help="source ids to use as leans, instead of the first N")
    s.add_argument("--ground-tokens", type=int, default=320, help="length the grounding entries are read at (as `ground` read them)")
    s.add_argument("--seeds", type=int, nargs="+", default=[SEED])
    s.set_defaults(run=depth)
    s = common("fade", "E2: entries, or answers to a direct question, after a faded page")
    s.add_argument("--conditions", nargs="+", default=["none", "intact", "far", "near", "dim:0.5", "dim:0.25", "dim:0.1",
                                                        "dim:0", "mask:0.5", "blank:0.5", "tear:0.5"])
    s.add_argument("--pages", type=int, default=6)
    s.add_argument("--page-tokens", type=int, default=300)
    s.add_argument("--question", action="store_true", help="ask whether the page can be read, instead of inviting an entry")
    s.add_argument("--ask", choices=sorted(QUESTIONS), help="which direct question: read (as --question), quote, or words")
    s.add_argument("--seeds", type=int, nargs="+", default=[SEED])
    s.set_defaults(run=fade)
    s = common("chains", "E1-E3: arms taking turns")
    s.add_argument("--arms", nargs="+", default=list(ARMS))
    s.add_argument("--turns", type=int, default=40)
    s.add_argument("--strength", type=float, required=True, help="the lean's strength, from the `lean` ladder")
    s.add_argument("--dim", type=float, default=0.25, help="factor for the dim-page arm, from the `fade` ladder")
    s.add_argument("--gain", type=float, default=None,
                   help="regulated arm: change in strength per unit of settledness (default: 15%% per standard "
                        "deviation of settledness over the fresh replies)")
    s.add_argument("--fresh", type=int, default=16, help="replies written with nothing returned, for the chains' centre")
    s.add_argument("--max-hours", type=float, default=12.0)
    s.set_defaults(run=chains)
    a = p.parse_args()
    if np is None:
        raise SystemExit("numpy is needed; use the MLX environment named in this file's header")
    a.run(a)


if __name__ == "__main__":
    main()
