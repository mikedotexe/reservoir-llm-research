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
    if type(after.get("one_invitation")) is int and after["one_invitation"] == 1:
        result["one_invitation"] = 1
        if type(after.get("open_page")) is int and after["open_page"] == 1:
            result["open_page"] = 1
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
