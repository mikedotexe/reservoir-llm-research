"""Local frozen Qwen writer. Greedy counterfactuals never enter the writer's history."""

import hashlib
from pathlib import Path


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def token_seed(seed, stage, index):
    return int(digest(f"scope-attention-v1/{seed}/{stage}/{index}")[:12], 16)


def replay_layout(prompt_length, tokens, position, torch):
    """Every alternative can see its own token and exactly the original earlier prefix."""
    total = prompt_length + tokens
    rows = position.size(0)
    device = position.device
    actual = torch.arange(total, device=device)
    targets = actual[prompt_length + 8 :]
    n = total + len(targets)
    allowed = torch.zeros(rows, n, n, dtype=torch.bool, device=device)
    allowed[:, :total, :total] = actual[:, None] >= actual
    allowed[:, total:, :total] = targets[:, None] > actual
    allowed[:, total:, total:] = torch.eye(
        len(targets), dtype=torch.bool, device=device
    )
    allowed[:, :, :total] &= position[:, None, :] >= 0
    allowed.diagonal(dim1=-2, dim2=-1).fill_(True)
    ids = torch.cat((position, position[:, prompt_length + 8 :]), dim=1).clamp_min(0)
    bias = torch.zeros((rows, 1, n, n), dtype=torch.float32, device=device)
    return ids, bias.masked_fill_(~allowed[:, None], torch.finfo(torch.float32).min)


def summarize(observed, expected):
    """Eight consecutive windows, each giving four signed attention share changes."""
    if len(observed) != len(expected) or len(expected) < 8:
        raise ValueError("need at least eight positions after the opening")
    out = []
    for window in range(8):
        left = len(observed) * window // 8
        right = len(observed) * (window + 1) // 8
        out.append(
            [
                sum(observed[j][k] - expected[j][k] for j in range(left, right))
                / (right - left)
                for k in range(4)
            ]
        )
    return out


class Writer:
    def __init__(self, path: Path, threads=6):
        import torch, transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer

        torch.set_num_threads(threads)
        if not path.is_dir():
            raise ValueError("supply a local Qwen2 model directory")
        tok = AutoTokenizer.from_pretrained(
            path, local_files_only=True, trust_remote_code=False
        )
        self.tok = tok
        self.model = AutoModelForCausalLM.from_pretrained(
            path,
            dtype=torch.float32,
            attn_implementation="eager",
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
        ).eval()
        if self.model.config.model_type != "qwen2":
            raise ValueError("This capture method requires a Qwen2 causal decoder")
        self.torch = torch
        self.eos = tok.eos_token_id
        self.vocab = min(len(tok), self.model.config.vocab_size)
        self.forbidden = [
            j for j in tok.all_special_ids if j != self.eos and j < self.vocab
        ]
        self.identity = dict(
            torch=str(torch.__version__),
            transformers=transformers.__version__,
            files={
                p.name: _sha(p)
                for p in sorted(path.iterdir())
                if p.name.endswith((".safetensors", ".json", ".txt"))
            },
            architecture=self.model.config.model_type,
            layers=self.model.config.num_hidden_layers,
            heads=self.model.config.num_attention_heads,
            threads=threads,
        )

    def write(self, prompts, seeds, limit, temperature):
        with self.torch.inference_mode():
            return self._generate(prompts, seeds, limit, temperature)

    def _generate(self, prompts, seeds, limit, temperature):
        torch = self.torch
        if (
            not 16 <= limit <= 160
            or not 0 < temperature <= 2
            or len(prompts) != len(seeds)
            or not prompts
        ):
            raise ValueError("invalid sampling specification")
        rendered = [
            self.tok.apply_chat_template(
                [dict(role="user", content=p)],
                tokenize=False,
                add_generation_prompt=True,
            )
            for p in prompts
        ]
        source = [self.tok.encode(p, add_special_tokens=False) for p in rendered]
        width = max(map(len, source))
        if width + limit > min(self.model.config.max_position_embeddings, 1024):
            raise ValueError("prompt too long")
        pad = torch.tensor([width - len(seq) for seq in source])
        prefix = torch.tensor(
            [[self.eos] * i + seq for i, seq in zip(pad.tolist(), source)]
        )
        generators = [torch.Generator().manual_seed(s) for s in seeds]
        batch = len(source)
        steps = torch.arange(width)[None, :] - pad[:, None]
        mask = steps >= 0
        pos = steps.clamp_min(0)
        ids = prefix
        cache = None
        done = torch.zeros(batch, dtype=torch.bool)
        lengths = torch.full((batch,), limit)
        tokens = []
        greedy = []
        for step in range(limit):
            out = self.model(
                input_ids=ids,
                attention_mask=mask,
                position_ids=pos,
                past_key_values=cache,
                use_cache=True,
                logits_to_keep=1,
            )
            cache = out.past_key_values
            logits = out.logits[:, -1, : self.vocab].clone()
            if not torch.isfinite(logits).all():
                raise ValueError("nonfinite logits")
            logits[:, self.forbidden] = -torch.inf
            if step < 16:
                logits[:, self.eos] = -torch.inf
            top = logits.argmax(-1)
            noise = torch.stack(
                [
                    torch.empty(self.vocab).exponential_(1, generator=g)
                    for g in generators
                ]
            )
            sample = (logits - temperature * noise.log()).argmax(-1)
            finished = (sample == self.eos) & ~done
            lengths[finished] = step
            done |= finished
            if done.all():
                break
            ids = sample.masked_fill(done, self.eos)[:, None]
            tokens.append(ids)
            greedy.append(top[:, None])
            pos = pos[:, -1:] + 1
            mask = torch.cat((mask, torch.ones(batch, 1, dtype=torch.bool)), dim=1)
        del cache, out
        sampled = torch.cat(tokens, dim=1)
        best = torch.cat(greedy, dim=1)
        # Replay the realized sequences and isolate each greedy alternative at
        # its original position. No alternative participates in the next draw.
        masses = self._measure(prefix, pad, sampled, best)
        result = []
        for j, n in enumerate(lengths.tolist()):
            seq = sampled[j, :n].tolist()
            text = self.tok.decode(
                seq, skip_special_tokens=False, clean_up_tokenization_spaces=False
            )
            if not text.strip():
                raise ValueError("empty writing")
            a, b = masses[j, :, : n - 8].unbind()
            shared = sampled[j, 8:n] == best[j, 8:n]
            if shared.any() and (a[shared] - b[shared]).abs().max() > 2e-6:
                raise ValueError("equal-token branches differ")

            def shares(x):
                if not torch.isfinite(x).all() or (x.sum(-1) <= 0).any():
                    raise ValueError("empty attention")
                return (x / x.sum(-1, keepdim=True)).tolist()

            result.append(
                dict(
                    text=text,
                    text_sha256=digest(text),
                    prompt=prompts[j],
                    rendered_prompt=rendered[j],
                    prompt_ids=source[j],
                    seed=seeds[j],
                    tokens=seq,
                    greedy_tokens=best[j, :n].tolist(),
                    stopped=bool(done[j]),
                    observed_mass=a.tolist(),
                    greedy_mass=b.tolist(),
                    trace=summarize(shares(a), shares(b)),
                )
            )
        return result

    def _measure(self, prefix, pad, sampled, best):
        torch = self.torch
        w = prefix.shape[1]
        n = sampled.shape[1]
        full = torch.cat((prefix, sampled, best[:, 8:]), dim=1)
        positions, bias = replay_layout(
            w, n, torch.arange(w + n)[None, :] - pad[:, None], torch
        )
        # Alternative rows are isolated from one another and from actual queries.
        out = self.model.model(
            input_ids=full,
            position_ids=positions,
            attention_mask=bias,
            use_cache=False,
            output_attentions=True,
        )
        if not out.attentions or any(layer is None for layer in out.attentions):
            raise ValueError("missing attention weights")
        total = sum(
            layer[:, :, w + 8 :, w : w + 8].double().mean(1) for layer in out.attentions
        ) / len(out.attentions)
        return total.reshape(len(pad), 2, n - 8, 4, 2).sum(-1)


def _sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()
