"""Subject state and prose-free measurements for Scope's continuous output path.

The spatial reservoir's episode count and the output crystal's token-write
counter are separate quantities. Only new logs include post-response counts.
No MLX, tokenizer, model or writer is imported to read historical records.
"""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SubjectWindow:
    """One clause on one continuous attention cache, split across app segments."""
    states: list[Any] = field(default_factory=list)
    in_bold: bool = False

    @classmethod
    def continue_from(cls, previous, *, reset: bool):
        if previous is None or reset:
            return cls()
        return cls(list(previous.states), previous.in_bold)

    def observe(self, piece: str, state: Any, eligible: bool) -> None:
        if "\n" in piece:
            self.states.clear()
            self.in_bold = False
        if "**" in piece:
            self.in_bold ^= bool(piece.count("**") % 2)
        elif eligible and state is not None and not self.in_bold:
            self.states.append(state)
            del self.states[:-8]


def output_counts(queries: int, boosts: list[dict]) -> dict:
    """A match to the boost leader does not establish a causal effect."""
    return {"queries": queries, "boosts": len(boosts),
            "sampled_matches": sum(hit["leader_id"] == hit["chosen_id"] for hit in boosts)}


BOUNDARIES = {"token_budget", "sampled_stop", "spelled_markup", "rest_gesture",
              "repeat_trim", "stop_probability", "sentence_pause"}
SCREENS = {"ok", "empty_breath", "markup_debris", "terminal_signoff_or_eof",
           "empty_paren_symbol_collapse", "insufficient_prose_or_stage_collapse",
           "low_entropy_induction_loop", "duplicate_recent_breath"}


def memory_snapshot(record: dict) -> dict | None:
    """Expose a bounded allowlist, including on explicit resume of an older log."""
    info = record.get("underneath") or {}
    after = info.get("after_response") or {}
    geom = record.get("geometry") or {}
    head = info.get("lmhead_crystal")
    result = {}

    def count(source, key, dest=None):
        value = source.get(key)
        if type(value) is int and 0 <= value <= 2**53 - 1:
            result[dest or key] = value

    if record.get("engine") == "chronotope3d":
        count(geom, "crystal_episodes", "spatial")
        count(geom, "kerr_landmarks_count", "landmarks")
    if isinstance(head, dict) and type(head.get("enabled")) is bool:
        result["enabled"] = head["enabled"]
        if head["enabled"]:
            count(head, "episodic_writes", "before")
            count(head, "habit_writes", "habit_before")
            flow = after.get("memory")
            if isinstance(flow, dict):
                for key in ("note_candidates", "note_writes", "reply_candidates", "reply_writes",
                            "after", "habit_after", "habit_restored", "queries", "boosts", "sampled_matches"):
                    count(flow, key)
    flow = after.get("memory")
    if isinstance(flow, dict):
        for key in ("gap_ticks", "prefix_tokens", "context_limit", "rolls",
                    "kv_requests", "kv_misses", "kv_restored", "read_steps",
                    "leader_changes", "peak_shift_ppm", "transition_writes"):
            count(flow, key)
        checks, changes = flow.get("draw_checks"), flow.get("draw_changes")
        if (type(checks) is int and type(changes) is int and 0 <= changes <= checks
                and checks > 0 and checks == result.get("read_steps")):
            count(flow, "draw_checks")
            count(flow, "draw_changes")
    if type(after.get("one_invitation")) is int and after["one_invitation"] == 1:
        result["one_invitation"] = 1
        if type(after.get("open_page")) is int and after["open_page"] == 1:
            result["open_page"] = 1
            if (type(after.get("learned_memory")) is int and after["learned_memory"] == 1
                    and isinstance(flow, dict)):
                result["learned_memory"] = 1
                for key in ("learned_pages", "learned_examples", "learned_steps"):
                    count(flow, key)
                event = flow.get("prime_event")
                if (type(after.get("prime_mover")) is int and after["prime_mover"] == 1
                        and type(event) is int and event in (1, 2, 3, 4)
                        and after.get("prime_event") == event):
                    result.update(prime_mover=1, prime_event=event)
                    for key, bound in (("prime_ticks", 32), ("prime_peak", 96), ("prime_pages", 16)):
                        if type(flow.get(key)) is int and 0 <= flow[key] <= bound:
                            count(flow, key)
                    checks, changes = flow.get("prime_draw_checks"), flow.get("prime_draw_changes")
                    if (result.get("prime_pages", 0) > 0 and type(checks) is int and type(changes) is int
                            and 0 <= changes <= checks and checks > 0 and checks == result.get("read_steps")):
                        result.update(prime_draw_checks=checks, prime_draw_changes=changes)
                checks = flow.get("learned_draw_checks")
                changes = flow.get("learned_draw_changes")
                if (type(checks) is int and type(changes) is int and 0 <= changes <= checks
                        and checks > 0 and checks == result.get("read_steps")):
                    count(flow, "learned_draw_checks")
                    count(flow, "learned_draw_changes")
                    examples = after.get("learned_changed_draws")
                    if isinstance(examples, list) and len(examples) == min(8, changes):
                        steps = [x.get("step") for x in examples if isinstance(x, dict)]
                        if (steps and len(steps) == len(examples)
                                and all(type(i) is int and 0 <= i < checks for i in steps)
                                and steps == sorted(set(steps))):
                            result["learned_changed_positions"] = [i + 1 for i in steps]
    for flag in ("model_only_start", "gestures_enabled"):
        if type(after.get(flag)) is bool:
            result[flag] = after[flag]
    attempts = after.get("attempts")
    if isinstance(attempts, list) and attempts and isinstance(attempts[-1], dict):
        result["attempts"] = len(attempts)
        last = attempts[-1]
        for key in ("stop_mask_steps", "bracket_mask_steps", "stop_penalty_steps"):
            count(last, key)
        if isinstance(last.get("boundary"), str) and last["boundary"] in BOUNDARIES:
            result["boundary"] = last["boundary"]
    return result or None


@dataclass
class TokenWindow:
    """A bounded history of accepted IDs. Each slice has its original leading frame.

    A frame between assistant turns can be replaced by the initial header only
    at the left edge. A human check-in travels with its entire reply slice.
    No decoding, summary generation, landmarks, or heuristic text selection.
    """
    header: tuple[int, ...]
    blocks: list[tuple[tuple[int, ...], bool, tuple[int, ...]]] = field(default_factory=list)
    rolls: int = 0
    pending: tuple[tuple[int, ...], bool] = field(init=False)

    def keep_latest_reply(self) -> bool:
        """At a fresh turn, keep the previous reply, its note and trailing silences.

        Operate only on a staged copy. Empty leading frames between slices
        indicate the same capped reply, so never split them to enforce age.
        The hard token cap remains the responsibility of begin().
        """
        i = len(self.blocks) - 1
        while i >= 0 and not self.blocks[i][2]:
            i -= 1
        while i > 0 and not self.blocks[i][0] and not self.blocks[i][1]:
            i -= 1
        if i <= 0:
            return False
        self.blocks = self.blocks[i:]
        _, human, tokens = self.blocks[0]
        if not human:
            self.blocks[0] = ((), False, tokens)
        self.rolls += 1
        return True

    def begin(self, frame, *, note: bool, limit: int, reserve: int) -> tuple[list[int], bool]:
        """Return the exact prefix including the pending input, and whether KV must reset."""
        frame = tuple(frame)
        if not self.header or reserve < 1 or len(self.header) + len(frame) + reserve > limit:
            raise ValueError("Context too small for header, check-in and generation budget")
        used = len(self.header) + sum(len(f) + len(t) for f, _, t in self.blocks)
        rolled = used + len(frame) + reserve > limit
        if rolled:
            # Bound prefill when the old and new caches coexist. Keep whole
            # slices, then fill spare room *only* within the same response.
            available = min(limit // 2, limit - len(self.header) - len(frame) - reserve)
            first = len(self.blocks)
            continues = not frame and not note
            for leading, human, body in reversed(self.blocks):
                size = len(leading) + len(body)
                if size > available:
                    # No intervening frame means this split came from a length
                    # limit. Keep the IDs up to the cut, without re-encoding.
                    if available and continues and not human and body:
                        first -= 1
                        self.blocks[first] = ((), False, body[-available:])
                    break
                available -= size
                first -= 1
                continues = not leading and not human
            self.blocks = self.blocks[first:]
            if self.blocks:
                f, human, t = self.blocks[0]
                if not human:
                    self.blocks[0] = ((), False, t)
            elif not note:
                frame = ()
            self.rolls += 1
        self.pending = (frame, note)
        ids = list(self.header)
        for f, _, t in self.blocks:
            ids.extend(f)
            ids.extend(t)
        ids.extend(frame)
        return ids, rolled

    def accept(self, tokens) -> None:
        frame, note = self.pending
        self.blocks.append((frame, note, tuple(tokens)))


def contextual_read(mx, runtime, crystal, key, room, gain):
    """Signed, bounded association. No session-average word direction or peak normalization."""
    context, _ = crystal.query_episodic_h6(key)
    amplitude = mx.linalg.norm(context)
    # Both components vanish with the cue. The room cannot supply an
    # independent instruction to move away from, or return to, any word.
    joint = (context + amplitude * room) / (2.0 * mx.maximum(1.0, amplitude))
    return gain * runtime.project_direction_to_logits(joint)


def redistribute_content(mx, scores, delta, mask, temperature):
    """Move scores only inside the content group, preserving its total sampled mass.

    Return total variation distance for this one conditional distribution.
    With greedy decoding both distributions are point masses.
    """
    if temperature <= 0:
        adjusted = mx.where(mask, scores + delta, scores)
        return adjusted, (mx.argmax(scores) != mx.argmax(adjusted)).astype(mx.float32)

    def partition(x):
        return mx.logsumexp(mx.where(mask, x, -1e30) / temperature)

    shifted = scores + delta
    correction = temperature * (partition(shifted) - partition(scores))
    adjusted = mx.where(mask, shifted - correction, scores)
    base = scores / temperature
    log_z = mx.logsumexp(base)
    tv = 0.5 * mx.sum(mx.abs(mx.exp(adjusted / temperature - log_z) - mx.exp(base - log_z)))
    return adjusted, tv


def witnessed_sample(mx, sampler, logp, muted_scores, temperature, *other_controls):
    """Draw exactly once. Check a stateless replay and each same-draw control.

    Only for the unfiltered, single-stream Open page sampler. Never rewind
    the process RNG. If key splitting or the sampled result disagrees, the
    observation is unavailable. Do not substitute a second independent draw.
    """
    state = getattr(mx.random, "state", None)
    key = state[0] if state is not None and temperature > 0 else None
    chosen = sampler(logp)
    controls = (muted_scores, *other_controls)
    if temperature == 0:
        return chosen, (mx.argmax(logp[0]), *(mx.argmax(x[0]) for x in controls))
    if key is None:
        return chosen, ()
    try:
        successor, noise = mx.random.split(key)
        def replay(scores):
            return mx.random.categorical(scores * (1.0 / temperature), key=noise)
        actual = replay(logp)
        alternatives = tuple(replay(x - mx.logsumexp(x, axis=-1, keepdims=True)) for x in controls)
        valid = mx.all(mx.random.state[0] == successor)
        return chosen, (mx.where(valid, actual.astype(mx.int32), -1), *alternatives)
    except (AttributeError, TypeError, ValueError):
        return chosen, ()


@dataclass
class DrawEvidence:
    """Local changes at observed prefixes, without changing the next input."""
    checked: int = 0
    changed: int = 0
    examples: list[dict] = field(default_factory=list)
    invalid: bool = False

    def observe(self, step, observed, pair, before, after):
        if not pair or int(pair[0].item()) != observed:
            self.invalid = True
            return None
        muted = int(pair[1].item())
        self.checked += 1
        if muted != observed:
            self.changed += 1
            if len(self.examples) < 8:
                self.examples.append(dict(step=step, sampled_id=observed, muted_id=muted,
                                          before_id=before, after_id=after))
        return muted

    def summary(self, steps):
        # A missing or inconsistent witness must never look like a zero effect.
        if not self.checked or self.invalid or self.checked != steps:
            return {}
        return dict(draw_checks=self.checked, draw_changes=self.changed)
