"""Count visible steering and memory use in a continuous writer log without printing prose."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desktop.ReservoirScope.layer_writer.memory_flow import BOUNDARIES, SCREENS, memory_snapshot


def categories(rows, key, allowed):
    names = [r.get(key) for r in rows if isinstance(r, dict)]
    return dict(Counter(n if isinstance(n, str) and n in allowed else "unknown" for n in names))


def audit(rows):
    underneath = [r.get("underneath") or {} for r in rows]
    after = [u.get("after_response") or {} for u in underneath]
    geometry = [r.get("geometry") or {} for r in rows]
    notes = [g["custom_note_injected"] for g in geometry if isinstance(g.get("custom_note_injected"), str)
             and g["custom_note_injected"].strip()]
    snapshots = [memory_snapshot(r) or {} for r in rows]
    banks = [s for s in snapshots if s.get("enabled")]
    examples = [a["lmhead_pivots"] for a in after if isinstance(a.get("lmhead_pivots"), list)]
    pivots = [p for group in examples for p in group]
    attempts = [a["attempts"] for a in after if isinstance(a.get("attempts"), list) and a["attempts"]]
    screens = [r for a in attempts for r in a]
    transitions = [s for s in banks if "transition_writes" in s]
    reads = [s for s in banks if "queries" in s and "transition_writes" not in s]
    last = snapshots[-1] if snapshots else {}
    measured = lambda key: sum(s[key] for s in reads) if reads and all(key in s for s in reads) else None
    return {
        "turns": len(rows),
        "tokens_in_returned_turns": sum(r["tokens"] for r in rows),
        "starts": categories(underneath, "transition_bridge",
                             {"genesis", "human_note", "post_eos_fresh_breath", "mid_flight_second_wind", "continuation"}),
        "turns_flagged_ended": [r["turn"] for r in rows if r["ended"]],
        "enabled_snapshots": len(banks),
        "observed_episodic_snapshots": sum("before" in s for s in banks),
        "zero_episodic_snapshots": sum(s.get("before") == 0 for s in banks),
        "final_spatial_episodes": last.get("spatial"),
        "final_landmarks": last.get("landmarks"),
        "last_enabled_snapshot_habit_writes": banks[-1].get("habit_before") if banks else None,
        "turns_with_note_field": sum("custom_note_injected" in g for g in geometry),
        "injected_notes": len(notes),
        "injected_notes_with_bold_marker": sum("**" in text for text in notes),
        "turns_with_gesture_field": sum(isinstance(g.get("inline_gestures"), list) for g in geometry),
        "keep_turns": sum("keep" in g["inline_gestures"] for g in geometry if isinstance(g.get("inline_gestures"), list)),
        "bold_marker_in_reply": sum("**" in (r.get("text") or "") for r in rows),
        "turns_with_query_logging": len(reads),
        "total_measured_queries": measured("queries"),
        "total_measured_boosts": measured("boosts"),
        "total_measured_sample_matches": measured("sampled_matches"),
        "final_identifier_token_writes": None if "transition_writes" in last else last.get("after"),
        "final_transition_writes": last.get("after") if "transition_writes" in last else None,
        "transition_read_steps": sum(s.get("read_steps", 0) for s in transitions) if transitions else None,
        "peak_shift_ppm": max((s["peak_shift_ppm"] for s in transitions if "peak_shift_ppm" in s), default=None),
        "context_rolls": last.get("rolls"),
        "turns_with_pivot_logging": len(examples),
        "turns_with_recorded_pivots": sum(bool(p) for p in examples),
        "turns_at_eight_example_cap": sum(len(p) == 8 for p in examples),
        "recorded_top_changes": len(pivots),
        "sampled_text_matches_adjusted_top": sum(p["sampled"] == p["crystal_top1"] for p in pivots),
        "sampled_text_matches_unadjusted_top": sum(p["sampled"] == p["kv_top1"] for p in pivots),
        "turns_with_attempt_logging": len(attempts),
        "retries_on_logged_turns": sum(len(a)-1 for a in attempts) if attempts else None,
        "boundaries_on_logged_attempts": categories(screens, "boundary", BOUNDARIES),
        "screen_on_logged_attempts": categories(screens, "screen", SCREENS),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("writer_log", type=Path)
    with parser.parse_args().writer_log.open(encoding="utf-8") as stream:
        print(json.dumps(audit([json.loads(line) for line in stream if line.strip()]), indent=2))
