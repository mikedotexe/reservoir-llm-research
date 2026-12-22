"""Unprompted forks of a fixed replay, invoked via scope_page_replay --forks."""
import numpy as np

from probes.scope_listener import frame, record, SEEDS
from probes.scope_page_replay import redistribute

LIMIT = 256
ARMS = ("base", "pooled", "routed", "rotated")


def withhold(prefix, note):
    """Replace the upcoming note and its role markers with an ordinary next turn."""
    _, user, end, assistant, _ = frame("Qwen")
    bridge = end + user + note + end + assistant
    if not note or prefix[-len(bridge):] != bridge:
        raise ValueError("These forks require a complete final note to withhold")
    return prefix[:-len(bridge)] + end + assistant


def generate(reader, after, prefix, note, pages, head, eligible, destination, guard, model):
    ids = withhold(prefix, note)
    if head is None or len(pages) < 2 or max(pages) >= after:
        raise ValueError("Need at least two old pages, excluding the retained reply")
    mx = reader.mx
    for seed in SEEDS:
        for arm in ARMS:
            cache = reader.cache_fn(reader.net)
            sequence = ids
            tokens = []
            stop = None
            for u in np.random.default_rng(seed).random(LIMIT):
                guard()
                hidden = reader.net.model(mx.array([sequence]), cache=cache)[0, -1]
                z = reader.net.model.embed_tokens.as_linear(hidden[None, :])
                scores = np.array(z.astype(mx.float32), dtype=np.float64)
                if arm != "base":
                    delta = np.zeros_like(scores)
                    values = head.read(np, np.array(hidden.astype(mx.float32)))
                    delta[:, head.columns] = values[ARMS.index(arm)-1]
                    scores = redistribute(scores, delta, eligible)
                cdf = np.cumsum(np.exp(scores[0] - scores.max()))
                if not np.isfinite(cdf[-1]) or cdf[-1] <= 0:
                    raise ValueError("Invalid scores")
                token = min(len(cdf)-1, int(np.searchsorted(cdf, u*cdf[-1], side="right")))
                if token in frame("Qwen")[-1]:
                    stop = token
                    break
                tokens.append(token)
                sequence = [token]
            path = destination / f"{after}-{seed}-{arm}.json"
            record(path, dict(after=after, seed=seed, arm=arm, model=model, pages=pages, prefix=ids,
                              tokens=tokens, text=reader.decode(tokens), cap=LIMIT, stop=stop))
            print(path.name, len(tokens), stop, flush=True)
