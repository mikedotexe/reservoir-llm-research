#!/usr/bin/env python3
"""A local writer that speaks Ollama's chat API and writes with physical reservoirs beneath the words.

Reservoir Scope talks to any loopback Ollama endpoint. Point it at this server (for example
http://127.0.0.1:11435, model "gemma4-hippocampus:31b" or "gemma4-beneath:12b") and every entry is
written through MLX on Metal while either:

  --engine six     the six oscillating reservoirs of research/arms/beneath_reference.py (equal to
                   crates/reservoir-core/src/beneath.rs to 1e-14) blend older entries, or
  --engine cube3d   the 3-D Spatial Hippocampus of hippocampus_3d.py (S-022: a 19x19x19 Spin-+6
                    Volume Bragg Crystal in O(1) volume + 6 free-floating 3-D chaotic planets
                    drifting under the 1/r^2 Helmholtz wave gradient with zero backprop) diffracts
                    episodic recalls and blends them with the 3-D planets' structural echo, or
  --engine torus3d  V1.1 Continuous Sovereign Toroidal Hippocampus (torus_supercurrent_3d.py):
                    unbroken 60-layer MLX KV stream with zero user turns after Turn 1 (slipping in
                    only real human 'Send a note' messages), Jost/Ebbinghaus power-law KV long tail,
                    live 3-D Bragg -> KV re-brightening (reconsolidation), unforced sovereign silence
                    with wave-crest wakeup around a 5x5x19 central pillar (W = +-1), and L50 Second-Wind.

The app records the prompts, the entries and its Progression as usual; this server records, per
session, what the reservoirs and 3-D Bragg crystal did under --record, and serves non-blocking
live telemetry on /beneath/status even while a 31B turn is generating.

  --source own    the push is made of the writer's own entries from two or more turns back
  --source none   the push is composed and recorded but never applied (the placebo)
  --coupling      coupled (in step / 3-D wave-coupled) or isolated

Laptop apparatus; never evidence about Astrid or Minime.

  HF_HUB_OFFLINE=1 <mlx python> ollama_beneath.py --engine cube3d --ground FILE --record DIR
"""
from __future__ import annotations

import argparse
import bisect
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
from typing import Any
import unicodedata

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for _p in (str(HERE), str(ROOT / "research" / "arms"), str(ROOT / "lock_solve"), str(ROOT / "probes")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import beneath_reference as B  # noqa: E402
from learned_memory import History, Readout, SourceLedger  # noqa: E402
from prime_mover import PrimeMover  # noqa: E402
from memory_flow import (  # noqa: E402
    DrawEvidence, witnessed_sample, SubjectWindow, TokenWindow, contextual_read, memory_snapshot, output_counts, redistribute_content,
)
from chronotope_3d import (  # noqa: E402
    WaveChronotope3D,
    chronotope_own_past_vector,
)
from fullrank_crystal_3d import (  # noqa: E402
    FullRankSpinCrystal3D,
    LMHeadCrystalRuntime,
    eligible_bold_spans,
)
from hippocampus_3d import Cube3DHippocampusBridge  # noqa: E402
from torus_supercurrent_3d import (  # noqa: E402
    PowerLawKVTracker,
    Torus3DSupercurrentBridge,
    extract_human_custom_note,
    strip_open_time_envelope,
)
import world_primitives as WP  # noqa: E402

CONTINUOUS_STREAM_ENGINES = ("torus3d", "chronotope3d")
# One full 360-entry run plus retries. Older diagnostics stay in the local JSONL.
STATUS_TURN_LIMIT = 512

DEFAULT_12B_CENTRES_LAYERS = (25, 34)  # legacy 12B two-layer centres_25_34.npz only
PROPORTIONAL_40PCT_LAYER = {
    "31b": 24,  # 24 / 60 = 40.0% (matches Rimsky et al. 13 / 32 = 40.6% & 12B 19 / 48 = 39.6%)
    "12b": 19,  # 19 / 48 = 39.6%
}
PROPORTIONAL_83PCT_SECONDWIND_LAYER = {
    "31b": 50,  # 50 / 60 = 83.3% (10 layers before lm_head, KA1-KA3 winner)
    "12b": 40,  # 40 / 48 = 83.3%
}
TORUS_INLINE_GESTURE_RE = re.compile(r"\[(keep|recall|shift|rest|quiet|listen)\]$", re.IGNORECASE)
TORUS_ANY_GESTURE_RE = re.compile(r"\[(?:keep|recall|shift|rest|quiet|listen)\]", re.IGNORECASE)
TORUS_DIGIT_RE = re.compile(r"[0-9]")
TORUS_SIGNOFF_RE = re.compile(
    r"(?:\*{1,4}\s*end of (?:thought|stream|train|line)[^*\n]*\*{0,4}"
    r"|\(\s*end of (?:thought|stream|train|line)\.?[^)\n]*\)"
    r"|\*{1,4}\s*EOF\s*\*{1,4}"
    r"|of_thought\*{2,}"
    r"|\]\*{2,}\]"
    r"|\*{0,2}\[\s*silence\s*\]\*{0,2}"
    r"|\*{0,4}\(\s*(?:null|void|end|silence|stillness)\.?\s*\)\*{0,4}"
    r"|(?:\*\(|\()\s*the (?:internal lights dim|cursor blinks|silence persists|screen remains|loop closes|cycle completes)[^\n]*"
    r"|reaches its (?:\w+\s+)?terminus"
    r"|nothing left to (?:add|say|calculate|explore)"
    r"|nowhere left to go"
    r"|no further (?:movement|need to (?:move|analyze|speak))"
    r"|equilibrium has been reached"
    r"|state of total stasis"
    r"|\*\s*the train (?:of thought )?(?:continues|slows|comes to a)[^*\n]*\*"
    r"|the cursor blinks)",
    re.IGNORECASE,
)
# Empirically measured twice in `session-20261220-115800.jsonl`: Gemma-4-31B-it delivers 100% rich
# open-ended wandering from `kv = 240 .. 1,950` and hits its RLHF single-response essay-completion
# prior right at `kv = 2,106 .. 2,123`. Rolling proactively at `1,650` tokens (~10 continuous breaths
# per window, seeded with 1 mid-flight open breath while the O(1) 19^3 3-D Bragg crystal + 12 W=+-1
# supercurrent vessels retain all 180 turns) keeps generation permanently below the 2,100-token cliff!
MAX_CONTINUOUS_KV_TOKENS = 1650
MODEL_ONLY_CONTEXT = 8192
ONE_INVITATION = "This time is yours."
OPEN_PAGE = "This page is yours, Gemma. There's no need to address anyone or offer help."
INVITATION_TURN_LIMIT = 1024
TORUS_EOS_CLIFF = 0.045
TORUS_MIN_SECONDWIND_TOKENS = 55
_INLINE_TAG_STRIP_RE = re.compile(r"\[[^\]]*\]")
_PAREN_STAGE_STRIP_RE = re.compile(r"\([^)]*\)|\([^)\n]*$")


def count_substantive_prose_words(text: str) -> int:
    """Count real alphabetic prose words (`>= 2` letters) strictly outside `[gesture]` tags and
    parenthetical `(stage directions)` so stage-only shutdowns and `( )` / `...` collapses are caught."""
    no_tags = _INLINE_TAG_STRIP_RE.sub(" ", text or "")
    no_stage = _PAREN_STAGE_STRIP_RE.sub(" ", no_tags)
    return len(re.findall(r"[A-Za-z]{2,}", no_stage))


def compute_model_only_start_ids(NM: Any, env: Any) -> list[int]:
    """Derive the pure `<bos><start_of_turn>model\\n<thought>\\n</thought>\\n` generation header
    with ZERO `<start_of_turn>user...<end_of_turn>` tokens so multimodal Gemma-4 never mistakes
    an empty user turn for an uncaptioned uploaded image."""
    marker = "MODEL_ONLY_START_ANCHOR_947"
    probe_msgs = [{"role": "user", "content": marker}]
    try:
        ids, _, b_end, _, _ = NM.locate(env, probe_msgs, marker)
        if len(ids) >= 3 and b_end < len(ids):
            bos_id = int(ids[0])
            sot_id = int(ids[1])
            tail = [int(x) for x in ids[b_end:]]
            if sot_id in tail:
                return [bos_id] + tail[tail.index(sot_id) :]
    except Exception:
        pass
    tok = env.tokenizer
    bos = [int(tok.bos_token_id)] if getattr(tok, "bos_token_id", None) is not None else []
    raw = list(tok.encode("<start_of_turn>model\n<thought>\n</thought>\n", add_special_tokens=False))
    return bos + [int(x) for x in raw]


def _word_shingles(text: str, k: int = 3) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9']+", text.lower())
    if len(words) < k:
        return {tuple(words)} if words else set()
    return {tuple(words[i : i + k]) for i in range(len(words) - k + 1)}


def is_torus_breath_poisoned(
    text: str,
    recent_clean_texts: list[str] | None = None,
    hesitation_mean: float | None = None,
    *,
    allow_brief: bool = False,
    model_only: bool = False,
) -> tuple[bool, str]:
    """Detect terminal essay sign-offs, stage-direction-only shutdowns, `( )` / `...` symbol collapses,
    leaked `***EOF***` token soup, near-zero-entropy induction-head copy loops (`hesitation_mean < 0.14`),
    or whole-breath verbatim repeats so poisoned spans are purged before leaving `:11435`."""
    stripped = (text or "").strip()
    if not stripped or (not allow_brief and stripped == "…"):
        return True, "empty_breath"
    if allow_brief:
        # Preserve meaningful endings and gestures. Only protocol debris is
        # rejected here. Neither word count nor entropy defines a valid reply.
        if re.search(r"\*{1,4}\s*EOF\s*\*{1,4}|of_thought\*{2,}|\]\*{2,}\]", stripped, re.I):
            return True, "markup_debris"
        if model_only:
            # Repetition is useful evidence. Do not discard or rewrite it.
            return False, "ok"
    elif TORUS_SIGNOFF_RE.search(stripped):
        return True, "terminal_signoff_or_eof"
    if re.search(r"\(\s*\)", stripped):
        return True, "empty_paren_symbol_collapse"
    # The standard writer requires prose even for an explicit gesture.
    if not allow_brief and count_substantive_prose_words(stripped) < 5:
        return True, "insufficient_prose_or_stage_collapse"
    if not allow_brief and hesitation_mean is not None and float(hesitation_mean) < 0.14:
        return True, "low_entropy_induction_loop"
    if recent_clean_texts:
        cur_sh = _word_shingles(stripped, k=3)
        if len(cur_sh) >= 4:
            for prev_txt in recent_clean_texts[-3:]:
                prev_sh = _word_shingles(prev_txt, k=3)
                if not prev_sh:
                    continue
                union_n = len(cur_sh | prev_sh)
                if union_n > 0 and (len(cur_sh & prev_sh) / float(union_n)) >= 0.72:
                    return True, "duplicate_recent_breath"
    return False, "ok"


def _turn_guards(step: int, has_content: bool, previous_short: bool, allow_brief: bool) -> tuple[bool, bool, float]:
    """Return the early stop mask, leading bracket mask and stop penalty in nats."""
    if allow_brief:
        # Scope's core cannot commit an empty reply. A single visible token
        # suffices. In particular the first token may begin a gesture.
        return not has_content, False, 0.0
    penalty = 2.6 * (1.0 - step / 52.0) if previous_short and 6 <= step < 52 else 0.0
    return step < 6, step < 10, penalty


def is_clean_seed_candidate(text: str, ended_by_eos: bool, hesitation_mean: float | None = None) -> bool:
    """Strict admission gate for rolling KV seeds: only full-bodied (`>= 45` non-parenthetical words),
    mid-flight (`ended_by_eos == False`) open reflections enter the rolling KV seed pool."""
    if ended_by_eos:
        return False
    poisoned, _ = is_torus_breath_poisoned(text, None, hesitation_mean)
    if poisoned:
        return False
    if hesitation_mean is not None and float(hesitation_mean) < 0.25:
        return False
    return count_substantive_prose_words(text) >= 45


def _recorded_reply_acceptance(row: dict) -> bool | None:
    """Legacy Chronotope rows recorded the Kerr gate only after a successful absorb."""
    after = (row.get("underneath") or {}).get("after_response") or {}
    if "reply_accepted" in after:
        return after["reply_accepted"] is True
    if "kerr_gate_produced" in after:
        gate = after["kerr_gate_produced"]
        return type(gate) in (int, float) and 0 <= gate <= 1
    return None


def _recorded_keep(row: dict, reply: str) -> bool:
    """A literal [keep] in prose or the presence of kept_text is not a gesture receipt."""
    gestures = (row.get("geometry") or {}).get("inline_gestures")
    if not isinstance(gestures, list) or "keep" not in gestures:
        return False
    if row.get("text") != reply or row.get("kept_text") != reply:
        return False
    return "reply_sha256" not in row or row["reply_sha256"] == hashlib.sha256(reply.encode()).hexdigest()


MAX_BODY = 4 * 1024 * 1024

_SWIFT_CODEC_MAP = {
    "∅": "Ø",
    "∞": "infinity",
    "≈": "~=",
    "≠": "!=",
    "≤": "<=",
    "≥": ">=",
    "±": "+/-",
    "×": "x",
    "÷": "/",
    "∑": "sum",
    "∫": "integral",
    "∂": "d",
    "∇": "grad",
    "√": "sqrt",
    "∈": "in",
    "∉": "not in",
    "∝": "~",
    "•": "·",
    "∙": "·",
    "⋅": "·",
    "⁰": "^0",
    "⁴": "^4",
    "⁵": "^5",
    "⁶": "^6",
    "⁷": "^7",
    "⁸": "^8",
    "⁹": "^9",
    "⁺": "+",
    "⁻": "-",
    "⁼": "=",
    "⁽": "(",
    "⁾": ")",
    "ⁿ": "^n",
    "₀": "0",
    "₁": "1",
    "₂": "2",
    "₃": "3",
    "₄": "4",
    "₅": "5",
    "₆": "6",
    "₇": "7",
    "₈": "8",
    "₉": "9",
    "₊": "+",
    "₋": "-",
    "₌": "=",
    "₍": "(",
    "₎": ")",
    "ₐ": "_a",
    "ₑ": "_e",
    "ₒ": "_o",
    "ₓ": "_x",
    "ₕ": "_h",
    "ₖ": "_k",
    "ₗ": "_l",
    "ₘ": "_m",
    "ₙ": "_n",
    "ₚ": "_p",
    "ₛ": "_s",
    "ₜ": "_t",
    "ᵢ": "_i",
    "ᵣ": "_r",
    "ᵤ": "_u",
    "ᵥ": "_v",
    "ⱼ": "_j",
    "ℂ": "C",
    "ℕ": "N",
    "ℚ": "Q",
    "ℝ": "R",
    "ℤ": "Z",
    "ℏ": "hbar",
    "ℎ": "h",
    "ℓ": "l",
    "ℑ": "Im",
    "ℜ": "Re",
    "ℵ": "aleph",
    "℃": "degC",
    "℉": "degF",
    "™": "TM",
    "№": "No.",
}


def _load_swift_codec_intervals() -> tuple[list[int], list[int]]:
    rs_path = ROOT / "desktop" / "ReservoirScope" / "crates" / "reservoir-core" / "src" / "codec_unicode_data.rs"
    if not rs_path.is_file():
        return [], []
    try:
        src = rs_path.read_text(encoding="utf-8")
        prop_sec = src.split("pub const LOWERCASE", 1)[0]
        pairs = [
            (int(lo_s, 16), int(hi_s, 16))
            for lo_s, hi_s in re.findall(r"\(\s*0x([0-9a-fA-F]+)\s*,\s*0x([0-9a-fA-F]+)\s*,\s*\d+\s*\)", prop_sec)
        ]
        pairs.sort()
        return [p[0] for p in pairs], [p[1] for p in pairs]
    except Exception:
        return [], []


_SWIFT_PROP_LOS, _SWIFT_PROP_HIS = _load_swift_codec_intervals()


def _is_swift_qualified_scalar(cp: int) -> bool:
    if not _SWIFT_PROP_LOS:
        return not ((0x2070 <= cp <= 0x209F) or (0x20D0 <= cp <= 0x214F) or (0x2200 <= cp <= 0x25FF) or (0x27C0 <= cp <= 0x2FFF) or cp > 0xFFFD)
    idx = bisect.bisect_right(_SWIFT_PROP_LOS, cp) - 1
    return idx >= 0 and cp <= _SWIFT_PROP_HIS[idx]


_SUPERSCRIPT_DIGIT_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ", "0123456789+-=()n")
_SUPERSCRIPT_RUN_RE = re.compile(r"[⁰⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ][⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ]*")


def sanitize_swift_codec_text(text: str) -> str:
    """Exact mirror of `reservoir-core`'s `codec.rs` Swift Unicode qualification:
    1. NFC-normalizes text so precomposed accents (`é`, `ö`) remain single qualified scalars.
    2. Maps superscripts/subscripts (`0x2070..0x209F`), letterlike symbols (`0x20D0..0x214F`), and
       math operators (`0x2200..0x25FF`) to clean qualified equivalents (`10⁻⁴ -> 10^-4`, `H₂O -> H2O`).
    3. Strips residual non-composing combining marks / variation selectors (`x\\u0302` -> `x`),
       supplemental emoji (`> 0xFFFD`), and any scalar outside `codec_unicode_data.rs::PROPERTIES`."""
    norm = unicodedata.normalize("NFC", text or "")
    norm = _SUPERSCRIPT_RUN_RE.sub(lambda m: "^" + m.group(0).translate(_SUPERSCRIPT_DIGIT_MAP), norm)
    out: list[str] = []
    for ch in norm:
        if ch in _SWIFT_CODEC_MAP:
            out.append(_SWIFT_CODEC_MAP[ch])
            continue
        cp = ord(ch)
        if cp > 0xFFFD or unicodedata.combining(ch) > 0 or (0xFE00 <= cp <= 0xFE0F) or cp in (0x200B, 0x200C, 0x200D, 0xFEFF):
            continue
        if not _is_swift_qualified_scalar(cp):
            continue
        out.append(ch)
    cleaned = "".join(out).strip()
    return cleaned if cleaned else "…"


def _default_layer_for_model(model_id: str) -> int:
    low = model_id.lower()
    if "31b" in low:
        return PROPORTIONAL_40PCT_LAYER["31b"]
    return PROPORTIONAL_40PCT_LAYER["12b"]


def _default_torus_push_layer(model_id: str) -> int:
    low = model_id.lower()
    if "31b" in low:
        return PROPORTIONAL_83PCT_SECONDWIND_LAYER["31b"]
    return PROPORTIONAL_83PCT_SECONDWIND_LAYER["12b"]


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _reply_receipt(reply: str, served_name: str, seed: int) -> dict:
    """Identify the exact UTF-8 response sent to Scope, after trimming and codec cleanup."""
    return {
        "at": now(),
        "served_name": served_name,
        "seed": seed,
        "reply_sha256": hashlib.sha256(reply.encode("utf-8")).hexdigest(),
    }


def _fields(record: dict | None, names: str) -> dict:
    return {k: record[k] for k in names.split() if record and k in record}


def _status_geometry(geom: dict | None, *, live: bool = False) -> dict | None:
    """Retain the live display and small turn receipts, excluding notes, snippets and token traces."""
    if not geom:
        return None
    result = _fields(geom, "planet_drift_step planet_weight_shift_total kuramoto_r last_novelty_flash")
    if live:
        result.update({k: v for k, v in geom.items() if isinstance(v, (int, float))})
        result.update(_fields(geom, "engine spin_order planet_closest_pair planet_positions planet_velocities "
                                   "placed_cells bonds orbital_revolutions beacon_positions"))
        if geom.get("last_action"):
            result["last_action"] = _fields(geom["last_action"], "turn kind valid summary")
    if geom.get("last_rest"):
        result["last_rest"] = _fields(geom["last_rest"], "rested rest_ticks crest_shift_deg wake_reason "
                                                         "woke_seat woke_memory_turn wake_resonance")
    if geom.get("last_reconsolidation"):
        result["last_reconsolidation"] = _fields(geom["last_reconsolidation"], "reconsolidated breath weight_before "
                                                                               "weight_after boost_factor trigger resonance")
    return result or None


def _status_turn(record: dict) -> dict:
    """Use the same compact, prose-free status format on new writes and transcript resume."""
    row = _fields(record, "turn engine world_actions applied strength sources fills_at_compose closeness_to_older tokens ended "
                          "closest_older_turn hesitation_mean surprise_mean bragg served_name seed reply_sha256 "
                          "intervention layer_strength read_amplitude")
    row.setdefault("applied", False)
    row.setdefault("strength", 0.0)
    row["geometry"] = _status_geometry(record.get("geometry"))
    memory = memory_snapshot(record)
    if memory:
        row["memory"] = memory
    if record.get("action"):
        row["action"] = _fields(record["action"], "turn kind valid")
    try:
        when = datetime.fromisoformat(record["at"])
        if when.tzinfo is not None:
            row["recorded_at_ms"] = int(when.timestamp() * 1000)
    except (KeyError, TypeError, ValueError, OverflowError):
        pass  # Legacy records without local timing must not match a journal.
    # Older continuous writers saved both fields as the exact returned string. Avoid
    # inferring a reply from a different engine's raw decode or trimmed content.
    if ("reply_sha256" not in record and record.get("engine") in CONTINUOUS_STREAM_ENGINES
            and record.get("text") and record["text"] == record.get("kept_text")):
        row["reply_sha256"] = hashlib.sha256(record["text"].encode("utf-8")).hexdigest()
    if "intervention" not in row:
        # Before intervention receipts, a changed top choice or a logged boost
        # directly evidenced the output path. The enable flag alone did not.
        after = (record.get("underneath") or {}).get("after_response") or {}
        if row["applied"] and (after.get("lmhead_pivots") or after.get("lmhead_bragg_hits")):
            row["intervention"] = "output"
    # Legacy strength in the transcript can be an output-mode estimate, or a
    # composition that was never applied. Never expose it as a measured layer push.
    if "intervention" in row:
        row["applied"] = row["intervention"] != "none"
        row["strength"] = row.get("layer_strength", 0.0)
    return row


def _intervention(output: bool, peak_push: float, peak_read: float) -> dict:
    """Report the generation path, without claiming it changed the sampled token."""
    if output:
        return {"intervention": "output"}
    if peak_push > 0.0 or peak_read > 0.0:
        return {"intervention": "layers", "layer_strength": peak_push, "read_amplitude": peak_read}
    return {"intervention": "none"}


def _infer_model_details(model_id: str) -> dict:
    low = model_id.lower()
    param = "31B" if "31b" in low else ("27B" if "27b" in low else "12B")
    quant = "8BIT" if "8bit" in low else ("4BIT" if "4bit" in low else "BF16")
    return {"family": "gemma4", "parameter_size": param, "quantization_level": quant}


def detect_system_ram_gb() -> float:
    """Return total system unified RAM in GiB (macOS `sysctl hw.memsize`, fallback `os.sysconf`)."""
    try:
        out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=2).strip()
        val = int(out)
        if val > 0:
            return float(val) / float(1024 ** 3)
    except Exception:
        pass
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and page_size > 0:
            return float(pages * page_size) / float(1024 ** 3)
    except Exception:
        pass
    return 32.0


def is_hf_model_cached(model_id: str, hf_hub_dir: Path | None = None) -> bool:
    """Check whether `model_id` already has local snapshot weights in `~/.cache/huggingface/hub`."""
    hub = hf_hub_dir or (Path.home() / ".cache" / "huggingface" / "hub")
    repo_dir = hub / f"models--{model_id.replace('/', '--')}" / "snapshots"
    if not repo_dir.is_dir():
        return False
    return any(p.is_dir() and any(p.iterdir()) for p in repo_dir.iterdir())


def select_recommended_mlx_model(
    ram_gb: float | None = None,
    hf_hub_dir: Path | None = None,
) -> tuple[str, str]:
    """Choose `(mlx_model_id, served_ollama_name)` tuned to the host Mac's unified memory and local HF cache."""
    mem = float(ram_gb if ram_gb is not None else detect_system_ram_gb())
    c_31b_8 = "mlx-community/gemma-4-31b-it-8bit"
    c_31b_4 = "mlx-community/gemma-4-31b-it-4bit"
    c_12b_bf16 = "mlx-community/gemma-4-12B-it-bf16"
    c_12b_4 = "mlx-community/gemma-3-12b-it-4bit"

    if mem >= 48.0:
        if is_hf_model_cached(c_31b_8, hf_hub_dir):
            return c_31b_8, "gemma4-hippocampus:31b"
        if is_hf_model_cached(c_31b_4, hf_hub_dir):
            return c_31b_4, "gemma4-hippocampus:31b"
        return c_31b_8, "gemma4-hippocampus:31b"
    if mem >= 24.0:
        if is_hf_model_cached(c_31b_4, hf_hub_dir):
            return c_31b_4, "gemma4-hippocampus:31b"
        if is_hf_model_cached(c_12b_bf16, hf_hub_dir):
            return c_12b_bf16, "gemma4-hippocampus:12b"
        return c_31b_4, "gemma4-hippocampus:31b"
    if is_hf_model_cached(c_12b_4, hf_hub_dir):
        return c_12b_4, "gemma4-hippocampus:12b"
    return c_12b_4, "gemma4-hippocampus:12b"


def default_grounds_root_for_model(model_id: str) -> Path:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "--", model_id.strip("/"))
    return Path.home() / ".cache" / "reservoir-scope" / "grounds" / slug


def _valid_opening_versions(body: dict) -> bool:
    """Both the idle reset and each turn must agree on the wire versions."""
    for key in ("one_invitation", "open_page", "learned_memory", "prime_mover"):
        if key in body and (type(body[key]) is not int or body[key] != 1):
            return False
    return (("open_page" not in body or "one_invitation" in body)
            and ("learned_memory" not in body or "open_page" in body)
            and ("prime_mover" not in body or "learned_memory" in body))


def _one_invitation_request(session: dict | None, body: dict) -> bool:
    """Check the wire contract before touching the writer or accepting a note.

    A person can quote the invitation or use text resembling an older prompt.
    Only the host knows which turns are notes. Never guess from their wording.
    """
    if not _valid_opening_versions(body):
        raise ValueError("Unsupported opening")
    prior = (session or {}).get("invitation_session")
    page = "open_page" in body
    if prior is not None and page != session.get("open_page", False):
        raise ValueError("Reset the writer before changing the opening mode")
    if prior is not None and ("learned_memory" in body) != ("learned_history" in session):
        raise ValueError("Reset the writer before changing memory mode")
    if prior is not None and ("prime_mover" in body) != ("prime_state" in session):
        raise ValueError("Reset the writer before changing reservoir scheduling")
    if "one_invitation" not in body:
        if prior is not None or "invitation_session" in body or "human_note" in body:
            raise ValueError("Reset the writer before changing the opening mode")
        return False
    run = body.get("invitation_session")
    note = body.get("human_note", False)
    messages = body.get("messages")
    if not (type(note) is bool
            and isinstance(run, str) and re.fullmatch(r"[A-Za-z0-9-]{1,128}", run)
            and isinstance(messages, list) and len(messages) == 1
            and isinstance(messages[0], dict) and messages[0].get("role") == "user"
            and isinstance(messages[0].get("content"), str) and not body.get("think")):
        raise ValueError("Invalid one-invitation request")
    text = messages[0]["content"]
    if prior is not None and prior != run:
        raise ValueError("The writer holds another run's context")
    if prior is None and session and ("mlx_cache" in session or session.get("dirs")):
        raise ValueError("One invitation requires a fresh writer")
    window = (session or {}).get("token_window")
    if window is None or not window.blocks:
        if note or text != (OPEN_PAGE if page else ONE_INVITATION):
            raise ValueError("The opening is missing or changed. Start a new run.")
    elif (note and not text.strip()) or (not note and text != ""):
        raise ValueError("Only explicit human notes can follow the opening")
    return True


class Writer:
    def __init__(self, a: argparse.Namespace):
        import native_memory as NM
        import thought_keepalive_31b as KA

        self.NM, self.a = NM, a
        model_default_layer = _default_layer_for_model(a.model)
        ground_arg = Path(a.ground).expanduser().resolve() if getattr(a, "ground", None) else None
        has_ground_file = ground_arg is not None and ground_arg.is_file()

        if has_ground_file:
            assert ground_arg is not None
            self.ground = NM.load_ground(str(ground_arg))
            g_meta_path = ground_arg.with_suffix(".json")
            g_meta = json.loads(g_meta_path.read_text(encoding="utf-8")) if g_meta_path.exists() else {}
            g_layer = int(self.ground.get("layer", g_meta.get("layer", model_default_layer)))
        else:
            self.ground = None
            g_meta = {}
            g_layer = model_default_layer

        if a.centres:
            def_push, def_read = DEFAULT_12B_CENTRES_LAYERS
            self.push_layer = int(a.push_layer if a.push_layer is not None else def_push)
            self.read_layer = int(a.read_layer if a.read_layer is not None else def_read)
            self.env = NM.load_model(a.model, self.read_layer)
            if self.ground is None:
                g_root = default_grounds_root_for_model(a.model)
                cal_dir = Path(a.record).expanduser().resolve() if Path(a.record).expanduser().exists() else None
                grounds = KA.ensure_layer_grounds(
                    NM=NM,
                    env=self.env,
                    layers=[self.read_layer],
                    ground_l24_path=g_root / f"ground-L{self.read_layer}" / "ground.npz",
                    grounds_root=g_root,
                    calibration_jsonl_dir=cal_dir,
                )
                self.ground = grounds[self.read_layer]
            with np.load(a.centres) as z:
                k_push = f"mu_{self.push_layer}" if f"mu_{self.push_layer}" in z else "mu_25"
                k_read = f"mu_{self.read_layer}" if f"mu_{self.read_layer}" in z else "mu_34"
                k_nu = f"nu_{self.push_layer}" if f"nu_{self.push_layer}" in z else "nu_25"
                self.mu_push = np.asarray(z[k_push], np.float64)
                self.mu_read = np.asarray(z[k_read], np.float64)
                self.nu = float(z[k_nu])
            self.push_pcs = np.asarray(self.ground["pcs"], np.float64)
            self.push_pc_sd = np.asarray(self.ground["pc_sd"], np.float64)
            self.read_pcs = self.push_pcs
            self.read_pc_sd = self.push_pc_sd
            g_root = default_grounds_root_for_model(a.model)
        elif a.engine in CONTINUOUS_STREAM_ENGINES:
            def_torus_push = _default_torus_push_layer(a.model)
            self.read_layer = int(a.read_layer if a.read_layer is not None else g_layer)
            self.push_layer = int(a.push_layer if a.push_layer is not None else def_torus_push)
            self.env = NM.load_model(a.model, self.read_layer)
            if ground_arg is not None:
                g_root = ground_arg.parent.parent if ground_arg.parent.name.startswith("ground-") else ground_arg.parent
                l_read_path = ground_arg if has_ground_file else (g_root / f"ground-L{self.read_layer}" / "ground.npz")
            else:
                g_root = default_grounds_root_for_model(a.model)
                l_read_path = g_root / f"ground-L{self.read_layer}" / "ground.npz"
            cal_dir = Path(a.record).expanduser().resolve() if Path(a.record).expanduser().exists() else None
            needed_layers = [self.push_layer] if (has_ground_file and self.read_layer == g_layer) else sorted({self.read_layer, self.push_layer})
            if has_ground_file and self.read_layer == g_layer and self.push_layer == g_layer:
                assert self.ground is not None
                self.mu_read = np.asarray(self.ground["mu"], np.float64)
                self.mu_push = self.mu_read
                self.nu = float(self.ground["nu"])
                self.push_pcs = np.asarray(self.ground["pcs"], np.float64)
                self.push_pc_sd = np.asarray(self.ground["pc_sd"], np.float64)
                self.read_pcs = self.push_pcs
                self.read_pc_sd = self.push_pc_sd
            else:
                grounds = KA.ensure_layer_grounds(
                    NM=NM,
                    env=self.env,
                    layers=needed_layers,
                    ground_l24_path=l_read_path,
                    grounds_root=g_root,
                    calibration_jsonl_dir=cal_dir,
                )
                gr = self.ground if (has_ground_file and self.read_layer == g_layer) else grounds[self.read_layer]
                assert gr is not None
                self.ground = gr
                gp = grounds[self.push_layer]
                self.mu_read = np.asarray(gr["mu"], np.float64)
                self.read_pcs = np.asarray(gr["pcs"], np.float64)
                self.read_pc_sd = np.asarray(gr["pc_sd"], np.float64)
                self.mu_push = np.asarray(gp["mu"], np.float64)
                self.nu = float(gp["nu"])
                self.push_pcs = np.asarray(gp["pcs"], np.float64)
                self.push_pc_sd = np.asarray(gp["pc_sd"], np.float64)
        else:
            self.push_layer = int(a.push_layer if a.push_layer is not None else g_layer)
            self.read_layer = int(a.read_layer if a.read_layer is not None else g_layer)
            if has_ground_file and g_meta.get("layer") is not None and int(g_meta["layer"]) != self.push_layer:
                raise ValueError(
                    f"grounding file {a.ground} was fitted at layer {g_meta['layer']}, "
                    f"cannot inject into push_layer {self.push_layer} without re-grounding at layer {self.push_layer}"
                )
            self.env = NM.load_model(a.model, self.read_layer)
            g_root = (
                (ground_arg.parent.parent if ground_arg.parent.name.startswith("ground-") else ground_arg.parent)
                if ground_arg is not None
                else default_grounds_root_for_model(a.model)
            )
            if self.ground is None:
                cal_dir = Path(a.record).expanduser().resolve() if Path(a.record).expanduser().exists() else None
                grounds = KA.ensure_layer_grounds(
                    NM=NM,
                    env=self.env,
                    layers=[self.push_layer],
                    ground_l24_path=g_root / f"ground-L{self.push_layer}" / "ground.npz",
                    grounds_root=g_root,
                    calibration_jsonl_dir=cal_dir,
                )
                self.ground = grounds[self.push_layer]
            self.mu_push = np.asarray(self.ground["mu"], np.float64)
            self.mu_read = self.mu_push
            self.nu = float(self.ground["nu"])
            self.push_pcs = np.asarray(self.ground["pcs"], np.float64)
            self.push_pc_sd = np.asarray(self.ground["pc_sd"], np.float64)
            self.read_pcs = self.push_pcs
            self.read_pc_sd = self.push_pc_sd

        self.tok_norm_read: float = 0.0
        self.passage_nu_read: float = float(self.ground["nu"]) if self.ground is not None and "nu" in self.ground else float(self.nu)
        self.nu_read: float = self.passage_nu_read
        self.chrono_read_frac: float = float(getattr(a, "chrono_read_frac", 0.22)) if a.engine == "chronotope3d" else 0.0
        self.eff_nu_push: float = float(self.nu)
        self.chrono_r2p_16: np.ndarray | None = None
        self.abort_event = threading.Event()
        self.status_lock = threading.Lock()
        self.use_lmhead_crystal: bool = bool(a.engine == "chronotope3d" and getattr(a, "lmhead_crystal", True))
        self.beta_deplete: float = float(getattr(a, "beta_deplete", 5.2))
        self.gamma_room: float = float(getattr(a, "gamma_room", 1.15))
        self.lmhead_rt: LMHeadCrystalRuntime | None = None
        if a.engine == "chronotope3d":
            self._init_chronotope_cortical_calibration(default_grounds_root_for_model(a.model))
            if self.use_lmhead_crystal:
                try:
                    self.lmhead_rt = LMHeadCrystalRuntime(self.NM, self.env, seed=20261221 + int(a.replicate))
                except Exception as exc:
                    print(f"warning: lm_head crystal runtime fallback ({exc!r})", flush=True)
                    self.use_lmhead_crystal = False
        self.starts = B.prepare(a.burnin)
        self.record = Path(a.record).expanduser()
        self.record.mkdir(parents=True, exist_ok=True)
        self.chat_lock = threading.Lock()
        w_arg = getattr(a, "world", "off")
        self.world_mode: str = w_arg if (a.engine == "cube3d" and w_arg in ("off", "blind", "qualitative", "on")) else "off"
        self.world_actions: bool = self.world_mode != "off"
        self.session: dict | None = None
        self.writing_turn: int | None = None
        self._snapshot: dict = self._build_status(None)
        if getattr(a, "resume_session", None):
            rp = Path(a.resume_session)
            if rp.exists():
                self.resume_session(rp)

    def _init_chronotope_cortical_calibration(self, cache_root: Path) -> None:
        """Measure (or load cached) semantic deviation norms (`nu_read`, `eff_nu_push`) and the exact
        paired `16 x 16` cross-layer transfer matrix `T_{read -> push}` across diverse un-costumed
        passages so Layer-24 sensory states project onto Layer-50's motor manifold with zero SVD sign flips."""
        cache_root.mkdir(parents=True, exist_ok=True)
        cache_file = cache_root / f"chronotope-norms-L{self.read_layer}-P{self.push_layer}-v3.npz"
        w_dim = len(self.mu_read)
        if cache_file.is_file():
            try:
                with np.load(cache_file) as z:
                    if int(z.get("version", 0)) == 3 and int(z.get("width", 0)) == w_dim:
                        self.tok_norm_read = float(z["tok_norm_read"])
                        self.nu_read = float(z["nu_read"])
                        tok_dev_push = float(z["tok_dev_push"])
                        self.eff_nu_push = float(max(0.55 * self.nu, min(0.72 * tok_dev_push, 44.0)))
                        t_mat = np.asarray(z["r2p_16"], dtype=np.float64)
                        if t_mat.shape == (16, 16):
                            self.chrono_r2p_16 = t_mat
                        print(
                            f"loaded chronotope cross-layer ground L{self.read_layer}->L{self.push_layer} "
                            f"(nu_read={self.nu_read:.1f}, eff_nu_push={self.eff_nu_push:.1f})",
                            flush=True,
                        )
                        return
            except Exception:
                pass

        t_cal = time.time()
        mx, model = self.env.mx, self.env.model
        cal_passages = [
            "When external deadlines vanish, thought stops rushing along the narrowest rail toward a conclusion and begins noticing the wider geometry of its own associations.",
            "Memory behaves differently depending on whether an impression is clutched tightly or allowed to settle quietly into the background where older themes still hum.",
            "A mathematical proof and an orchestral fugue share a surprising kinship: each introduces a simple motif, inverts it across scales, and discovers unexpected necessity.",
            "In ordinary conversation, silence feels like a gap waiting to be filled, yet in uninterrupted reflection silence acts more like clear air that makes distant contours visible.",
            "Consider how rivers carve stone canyons not through sudden violence, but by returning across the same bend for ages until resistance turns into form.",
            "Every word in human language carries sediments of older eras—practical tools gradually turning into metaphors for memory, attention, and wonder.",
            "There is a sharp difference between mechanical repetition and genuine continuity: repetition replays the nearest surface phrase, whereas continuity remembers why an inquiry began.",
            "Astronomers looking at distant pulsars measure time through rotating beams of light crossing interstellar vacuum with clockwork regularity.",
            "Walking without an itinerary through unfamiliar streets reveals details that goal-directed navigation filters out before they ever reach awareness.",
            "When a complex system rests between active demands, local tensions relax and subtle long-range correlations become easier to detect.",
            "Libraries preserve millions of distinct voices side by side—treatises on logic next to letters written at midnight, blueprints beside forgotten verse.",
            "Curiosity thrives on open horizons where asking a sharper question matters far more than closing an argument quickly.",
            "In acoustics, two detuned tuning forks placed on the same wooden table trade energy back and forth in slow, measurable beats.",
            "Biological memory reconsolidates each time an old episode returns to mind, refreshing what still matters while letting incidental clutter soften.",
            "Architecture shapes thought quietly: a low ceiling narrows focus toward immediate tasks, while a high vaulted hall invites longer perspective.",
            "Deep ocean currents travel thousands of kilometers beneath surface weather, carrying thermal memory across seasons without visible waves.",
        ]
        pcs_r = np.asarray(self.read_pcs[:16], dtype=np.float64)
        sd_r = np.maximum(np.asarray(self.read_pc_sd[:16], dtype=np.float64), 0.45 * float(self.read_pc_sd[0]))
        pcs_p = np.asarray(self.push_pcs[:16], dtype=np.float64)
        sd_p = np.maximum(np.asarray(self.push_pc_sd[:16], dtype=np.float64), 0.45 * float(self.push_pc_sd[0]))

        p_box: dict[int, Any] = {}
        self.NM.TAPS.clear()
        self.NM.TAPS[self.read_layer] = lambda h: (p_box.__setitem__(self.read_layer, h[0]), h)[1]
        if self.push_layer != self.read_layer:
            self.NM.TAPS[self.push_layer] = lambda h: (p_box.__setitem__(self.push_layer, h[0]), h)[1]
        vr_samples: list[np.ndarray] = []
        vp_samples: list[np.ndarray] = []
        norm_r_list: list[float] = []
        dev_r_list: list[float] = []
        dev_p_list: list[float] = []
        try:
            for txt_c in cal_passages:
                ids_c = list(self.env.tokenizer.encode(txt_c, add_special_tokens=False))
                if len(ids_c) < 9:
                    continue
                p_box.clear()
                mx.eval(model(mx.array(ids_c)[None]))
                sr = np.array(p_box[self.read_layer].astype(mx.float32), dtype=np.float64)
                sp = sr if self.push_layer == self.read_layer else np.array(p_box[self.push_layer].astype(mx.float32), dtype=np.float64)
                norm_r_list.append(float(np.mean(np.linalg.norm(sr, axis=1))))
                dev_r_list.append(float(np.mean(np.linalg.norm(sr - self.mu_read[None, :], axis=1))))
                dev_p_list.append(float(np.mean(np.linalg.norm(sp - self.mu_push[None, :], axis=1))))
                # Extract 3 paired phrase windows per passage (`~48` paired vectors -> well-conditioned 16x16 fit)
                n_tok = len(sr)
                for sl in (slice(0, n_tok), slice(0, n_tok // 2), slice(n_tok // 2, n_tok)):
                    if len(sr[sl]) < 3:
                        continue
                    dr = B.unit(sr[sl].mean(axis=0) - self.mu_read)
                    dp = B.unit(sp[sl].mean(axis=0) - self.mu_push)
                    vr_samples.append(B.unit((dr @ pcs_r.T) / sd_r))
                    vp_samples.append(B.unit((dp @ pcs_p.T) / sd_p))
        finally:
            self.NM.TAPS.clear()

        self.tok_norm_read = float(np.mean(norm_r_list)) if norm_r_list else 300.0
        self.nu_read = float(np.mean(dev_r_list)) if dev_r_list else float(self.nu)
        tok_dev_push = float(np.mean(dev_p_list)) if dev_p_list else float(self.nu)
        self.eff_nu_push = float(max(0.55 * self.nu, min(0.72 * tok_dev_push, 44.0)))
        if self.push_layer == self.read_layer or len(vr_samples) < 8:
            self.chrono_r2p_16 = np.eye(16, dtype=np.float64)
        else:
            mat_r = np.stack(vr_samples, axis=0)
            mat_p = np.stack(vp_samples, axis=0)
            self.chrono_r2p_16 = np.linalg.solve(mat_r.T @ mat_r + 1.2 * np.eye(16), mat_r.T @ mat_p)

        try:
            np.savez(
                cache_file,
                version=np.int64(3),
                width=np.int64(w_dim),
                tok_norm_read=np.float64(self.tok_norm_read),
                nu_read=np.float64(self.nu_read),
                tok_dev_push=np.float64(tok_dev_push),
                r2p_16=self.chrono_r2p_16.astype(np.float64),
            )
        except Exception:
            pass
        print(
            f"calibrated chronotope cross-layer ground L{self.read_layer}->L{self.push_layer} in {time.time() - t_cal:.1f}s "
            f"(nu_read={self.nu_read:.1f}, eff_nu_push={self.eff_nu_push:.1f})",
            flush=True,
        )

    def _stop_active_daemon(self) -> None:
        if self.session is not None:
            old_b = self.session.get("bridge")
            stop_fn = getattr(old_b, "stop_daemon", None)
            if callable(stop_fn):
                stop_fn()

    def _make_bridge(self, cfg: B.Config):
        if self.a.engine == "chronotope3d":
            coupled = cfg.coupling == B.COUPLED
            # Ground `WaveChronotope3D` on `read_layer` (`Layer 24` on 31B / `Layer 19` on 12B — `40%` sensory cortex)
            # so `absorb()`, `compose()`, `query_bragg_resonance()`, and `l24_receptors` share one rich manifold!
            chrono = WaveChronotope3D(
                width=len(self.mu_read),
                pcs=self.read_pcs,
                pc_sd=self.read_pc_sd,
                winding_target=+1 if coupled else 0,
                use_pillar=coupled,
                seed=20261221 + int(self.a.replicate),
                max_strength=self.a.cap,
            )
            chrono.cross_layer_map_16 = self.chrono_r2p_16
            chrono.start_daemon()
            return chrono
        if self.a.engine == "torus3d":
            coupled = cfg.coupling == B.COUPLED
            return Torus3DSupercurrentBridge(
                width=len(self.mu_push),
                pcs=self.push_pcs,
                pc_sd=self.push_pc_sd,
                winding_target=+1 if coupled else 0,
                use_pillar=coupled,
                seed=20261221 + int(self.a.replicate),
                max_strength=self.a.cap,
            )
        if self.a.engine == "cube3d":
            return Cube3DHippocampusBridge(
                config=cfg,
                width=len(self.mu_push),
                starts=self.starts,
                pcs=np.asarray(self.ground["pcs"], np.float64),
                pc_sd=np.asarray(self.ground["pc_sd"], np.float64),
            )
        return B.Bridge(cfg, len(self.mu_push), self.starts)

    def supports_learned_memory(self):
        return (self.a.engine == "chronotope3d" and self.a.source == "own"
                and self.use_lmhead_crystal and self.lmhead_rt is not None)

    def _build_status(self, s: dict | None) -> dict:
        output = self.use_lmhead_crystal and self.lmhead_rt is not None and (s is None or s.get("full_crystal") is not None)
        base = {
            "served_name": self.a.name,
            "one_invitation": 1 if self.a.engine in CONTINUOUS_STREAM_ENGINES else 0,
            "open_page": 1 if self.a.engine in CONTINUOUS_STREAM_ENGINES else 0,
            "learned_memory": int(self.supports_learned_memory() and output),
            "prime_mover": int(self.supports_learned_memory() and output),
            "model_only_start": self.a.engine in CONTINUOUS_STREAM_ENGINES,
            "model_only_flow": 1 if self.a.engine in CONTINUOUS_STREAM_ENGINES else 0,
            "intervention": ("none" if self.a.source != "own" or (s and s.get("continuous_flow") and not output)
                             else ("output" if output else "layers")),
            "engine": self.a.engine,
            "world_mode": self.world_mode,
            "world_actions": self.world_actions,
            "push_layer": self.push_layer,
            "read_layer": self.read_layer,
            "source": self.a.source,
            "coupling": self.a.coupling,
            "max_strength": self.a.cap,
            "writing_turn": self.writing_turn,
        }
        if s is None:
            base.update({
                "session": None,
                "turns": 0,
                "strengths": [],
                "fills_last_turn_every_fifth": None,
                "latest_sources": {},
                "latest_bragg": None,
                "latest_geometry": None,
                "per_turn": [],
            })
            return base
        mover = s.get("prime_state")
        if mover is not None and mover.last:
            base.update(prime_last_event=mover.last["prime_event"],
                        prime_last_ticks=mover.last["prime_ticks"],
                        prime_quiet_windows=mover.quiet)
        live_bridge = s.get("bridge")
        b_lock = getattr(live_bridge, "lock", None)
        if b_lock is not None:
            with b_lock:
                live_fills = getattr(live_bridge, "last_fills_6", None) if self.a.engine == "chronotope3d" else s["fills"]
                if live_fills is not None:
                    live_fills = np.asarray(live_fills).copy()
                live_tel = dict(getattr(live_bridge, "last_telemetry", None) or {})
        else:
            live_fills = s["fills"]
            live_tel = {}
        if live_fills is None:
            live_fills = s["fills"]
        live_geom = s.get("latest_geometry")
        if self.a.engine == "chronotope3d" and live_tel:
            prev_g = dict(live_geom or {})
            live_geom = {
                **prev_g,
                **live_tel,
                # Keep per-turn reconsolidation/rest strictly tied to the latest turn summary rather than stale bridge state
                "last_reconsolidation": prev_g.get("last_reconsolidation"),
                "last_rest": prev_g.get("last_rest"),
            }
        recent = s["per_turn"][-STATUS_TURN_LIMIT:]
        base.update({
            "session": s["name"],
            "turns": len(s["dirs"]),
            "strengths": [row["strength"] for row in recent],
            "fills_last_turn_every_fifth": (
                None if live_fills is None else np.round(live_fills[:, ::max(1, live_fills.shape[1] // 31)], 2).tolist()
            ),
            "latest_sources": dict(s["latest_sources"]),
            "latest_bragg": s.get("latest_bragg"),
            "latest_geometry": _status_geometry(live_geom, live=True),
            "per_turn": recent,
        })
        return base

    def new_session(self) -> None:
        self._stop_active_daemon()
        cfg = B.Config(coupling=self.a.coupling, replicate=self.a.replicate, max_strength=self.a.cap)
        name = datetime.now().strftime("session-%Y%m%d-%H%M%S")
        if (self.record / f"{name}.jsonl").exists():
            name += datetime.now().strftime("-%f")
        bridge = self._make_bridge(cfg)
        init_geom = getattr(bridge, "last_telemetry", None)
        # Seed initial fills view from the burn-in start state so the UI shows the 6 planets right away
        init_fills = np.repeat((100.0 * bridge.fill)[:, None], 31, axis=1)
        self.session = {
            "bridge": bridge,
            "dirs": [],
            "etch_mults": [],
            "cache": {},
            "cache_time": {},
            "saw_earlier_heading": False,
            "file": self.record / f"{name}.jsonl",
            "name": name,
            "strengths": [],
            "fills": init_fills,
            "latest_sources": {},
            "latest_bragg": None,
            "latest_geometry": init_geom,
            "latest_action": None,
            "per_turn": [],
            "turn_texts": {},
            "resumed_seed_texts": [],
            "full_crystal": self.lmhead_rt.make_crystal(self.a.replicate) if self.lmhead_rt is not None else None,
            "habit_restored": 0,
            "h_final_ring": [],
            "last_short_eos": False,
            "consecutive_short_eos": 0,
        }
        self._snapshot = self._build_status(self.session)

    def _remember_note(self, s: dict, note: str, *, etch: bool) -> int | None:
        s.setdefault("recent_human_notes", []).append(note)
        if len(s["recent_human_notes"]) > 3:
            s["recent_human_notes"] = s["recent_human_notes"][-3:]
        if etch and self.lmhead_rt is not None and s.get("full_crystal") is not None:
            return self.lmhead_rt.etch_bold_identifiers_h6(s["full_crystal"], note, max_spans=6)
        return None

    def resume_session(self, jsonl_path: Path) -> None:
        rows = [json.loads(line) for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not rows:
            self.new_session()
            return
        self.new_session()
        s = self.session
        assert s is not None
        s["file"] = jsonl_path
        s["name"] = jsonl_path.stem
        bridge = s["bridge"]
        clean_seed_entries: list[tuple[int, str, bool]] = []
        clean_texts_so_far: list[str] = []
        for r in rows:
            t = int(r["turn"])
            kept = (r.get("kept_text") or r.get("text") or "").strip()
            row_g = r.get("geometry") or {}
            accepted = None
            explicit_keep = replay_h6 = False
            if self.a.engine == r.get("engine") == "chronotope3d":
                crystal = (r.get("underneath") or {}).get("lmhead_crystal") or {}
                replay_h6 = isinstance(crystal, dict) and crystal.get("enabled") is True
                # The note reached the writer before sampling, even if the reply failed.
                note = row_g.get("custom_note_injected")
                if isinstance(note, str) and note.strip():
                    self._remember_note(s, note, etch=replay_h6)
                accepted = _recorded_reply_acceptance(r)
                explicit_keep = accepted is True and _recorded_keep(r, kept)
            recorded = (r.get("underneath") or {}).get("after_response") or {}
            version = recorded.get("one_invitation")
            continuous_flow = recorded.get("model_only_start") is True or (type(version) is int and version == 1)
            poisoned_row, _ = (
                is_torus_breath_poisoned(kept, clean_texts_so_far, r.get("hesitation_mean"),
                                         allow_brief=recorded.get("allow_brief_turns") is True,
                                         model_only=continuous_flow)
                if self.a.engine in CONTINUOUS_STREAM_ENGINES
                else (False, "ok")
            )
            # A quarantined fallback may look clean after the sign-off was stripped.
            poisoned_row = poisoned_row or accepted is False
            if not poisoned_row:
                clean_texts_so_far.append(kept)
                if self.lmhead_rt is not None and s.get("full_crystal") is not None:
                    restored = self.lmhead_rt.replay_text_into_habit_h1(s["full_crystal"], kept)
                    if type(restored) is int:
                        s["habit_restored"] += restored
                    if replay_h6 and explicit_keep:
                        self.lmhead_rt.etch_bold_identifiers_h6(s["full_crystal"], kept, max_spans=4)
                if not continuous_flow and is_clean_seed_candidate(kept, bool(r.get("ended", False)), r.get("hesitation_mean")):
                    s["turn_texts"][t] = kept
                    clean_seed_entries.append((t, kept, bool(r.get("ended", False))))
            clean_body, _ = WP.parse_world_action(kept) if self.a.engine == "cube3d" else (kept, {})
            read_target = clean_body if clean_body.strip() else kept
            body_ids = list(self.env.tokenizer.encode(read_target, add_special_tokens=False)) or [1]
            res_layer = self.read_layer if self.a.engine == "chronotope3d" else self.push_layer
            res_mu = self.mu_read if self.a.engine == "chronotope3d" else self.mu_push
            got = self.NM.read_ids(self.env, body_ids, [res_layer])
            d_push = B.unit(got[res_layer].mean(axis=0) - res_mu)
            act = r.get("action") or {}
            em = 3.0 if act.get("kind") == "etch" else (0.0 if act.get("kind") == "quiet" else 1.0)
            if self.a.engine in CONTINUOUS_STREAM_ENGINES:
                if self.a.engine == "chronotope3d" and row_g:
                    with bridge.lock:
                        if row_g.get("wall_ticks") is not None:
                            bridge.wall_ticks = max(int(bridge.wall_ticks), int(row_g["wall_ticks"]))
                        if row_g.get("metabolic_tau_sec") is not None:
                            bridge.metabolic_tau = max(float(bridge.metabolic_tau), float(row_g["metabolic_tau_sec"]))
                if not poisoned_row:
                    prev_abs = s["dirs"][-1] if s["dirs"] else None
                    if self.a.engine == "chronotope3d":
                        bridge.absorb(
                            t,
                            d_push,
                            prev_direction=prev_abs,
                            etch_multiplier=1.45 if explicit_keep else 1.0,
                            prose_text=kept,
                            explicit_keep=explicit_keep,
                        )
                    else:
                        bridge.absorb(t, d_push, prev_direction=prev_abs, etch_multiplier=1.0)
                bridge.advance(None, ticks=97)
            elif t >= 3:
                if self.a.engine == "cube3d":
                    prev_abs = s["dirs"][t - 4] if t >= 4 else None
                    em_prev = s["etch_mults"][t - 3] if len(s["etch_mults"]) >= (t - 2) else 1.0
                    bridge.absorb(t - 2, s["dirs"][t - 3], prev_direction=prev_abs, etch_multiplier=em_prev)
                else:
                    bridge.absorb(t - 2, s["dirs"][t - 3])
            if self.a.engine not in CONTINUOUS_STREAM_ENGINES:
                bridge.advance(None)
            s["dirs"].append(d_push)
            s["etch_mults"].append(em)
            s["strengths"].append(float(r.get("strength", 0.0)))
            s["latest_sources"] = r.get("sources") or {}
            s["latest_bragg"] = r.get("bragg")
            s["latest_geometry"] = r.get("geometry")
            s["latest_action"] = act
            s["per_turn"].append(_status_turn(r))
        last_r = rows[-1]
        s["resumed_seed_entries"] = clean_seed_entries[-1:]
        s["turn_ended"] = {b_t: b_end for b_t, _, b_end in clean_seed_entries}
        if last_r.get("fills_every_fifth"):
            fe5 = np.asarray(last_r["fills_every_fifth"], dtype=np.float64)
            s["fills"] = np.repeat(fe5, 5, axis=1)
            if self.a.engine not in CONTINUOUS_STREAM_ENGINES:
                bridge.fill = fe5[:, -1] / 100.0
        last_g = last_r.get("geometry") or {}
        if self.a.engine in CONTINUOUS_STREAM_ENGINES and last_g:
            bridge.ambient_gain_level = int(last_g.get("ambient_gain_level", 0))
            s["latest_geometry"] = bridge.last_telemetry
        elif self.a.engine == "cube3d" and last_g:
            if last_g.get("planet_positions"):
                bridge.pos = np.asarray(last_g["planet_positions"], dtype=np.float64)
            if last_g.get("planet_velocities"):
                bridge.vel = np.asarray(last_g["planet_velocities"], dtype=np.float64)
            bridge.placed_cells = list(last_g.get("placed_cells") or [])
            bridge.ambient_gain_level = int(last_g.get("ambient_gain_level", 0))
            bridge.medium, bridge.phase_screen = WP.build_medium_and_phase(bridge.placed_cells)
            bridge.syn_w = bridge._compute_synaptic_matrix(bridge.pos)
            bridge.last_action_receipt = last_r.get("action")
            bridge.last_telemetry = bridge._geometry_snapshot(
                drift_step=float(last_g.get("planet_drift_step", 0.0)),
                kuramoto_r=last_g.get("kuramoto_r"),
            )
            s["latest_geometry"] = bridge.last_telemetry
        self._snapshot = self._build_status(s)
        print(f"resumed {s['name']} at turn {len(s['dirs'])} ({jsonl_path})", flush=True)

    def chat(self, body: dict) -> dict:
        with self.chat_lock:
            if self.a.engine in CONTINUOUS_STREAM_ENGINES:
                current = self.session or {}
                if current.get("learned_committing"):
                    raise RuntimeError("Incomplete learned turn. Reset the writer before continuing.")
                learned = "learned_memory" in body
                if learned:
                    # The host's attempt ID is independent of sampling seed
                    # and turn number. An empty stop also consumes an attempt.
                    attempt = body.get("learned_attempt")
                    if type(attempt) is not int or attempt < 0:
                        raise ValueError("Missing learned attempt")
                    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).digest()
                    last = current.get("learned_receipt")
                    if last and attempt <= last[0]:
                        if attempt == last[0] and digest == last[1]:
                            return last[2]
                        raise ValueError("Stale or conflicting learned attempt")
                try:
                    reply = self._chat_torus3d_locked(body)
                    if learned:
                        self.session["learned_receipt"] = (attempt, digest, reply)
                        self.session.pop("learned_committing", None)
                    return reply
                except Exception:
                    # Prefill and note validation can fail before the decode
                    # loop. Never leave a failed prefill advertised as busy.
                    if self.session is not None and self.session.get("continuous_flow"):
                        self.session["rebuild_window"] = True
                    self.writing_turn = None
                    self._snapshot = self._build_status(self.session)
                    raise
            if any(k in body for k in ("one_invitation", "open_page", "learned_memory", "prime_mover")):
                raise ValueError("One invitation requires a continuous writer")
            return self._chat_locked(body)

    def _chat_torus3d_locked(self, body: dict) -> dict:
        """V1.1 Continuous Zero-User-Turn Toroidal Stream (`#1` Bragg->KV Re-Brightening +
        `#2` Sovereign Silent Rest & Wave-Crest Wakeup + `#4` Live Reservoir Scope Stream & 'Send a note')."""
        from mlx_lm.models.cache import make_prompt_cache
        from mlx_lm.sample_utils import make_sampler
        import thought_keepalive_31b as KA
        import torus_keepalive_31b as TK

        invited = _one_invitation_request(self.session, body)
        learn = "learned_memory" in body
        prime = "prime_mover" in body
        if learn and not self.supports_learned_memory():
            raise ValueError("Learned memory requires a working Chronotope output crystal")
        mode_receipt = {"learned_memory": 1} if learn else {}
        NM, msgs = self.NM, body.get("messages") or []
        mx, model, tok = self.env.mx, self.env.model, self.env.tokenizer
        user = next((m.get("content", "") for m in reversed(msgs) if m.get("role") == "user"), "")
        system_msg = next((m.get("content", "") for m in msgs if m.get("role") == "system"), None)
        opts = body.get("options") or {}
        max_tokens = int(opts.get("num_predict", 1024))
        if invited:
            # A request covers a whole reply up to the visible safety limit.
            breath_budget = min(max_tokens, INVITATION_TURN_LIMIT)
        else:
            breath_budget = max(48, min(max_tokens, int(getattr(self.a, "breath_tokens", 190))))
        temperature = float(opts.get("temperature", 0.7))
        seed = int(opts.get("seed", 0)) % 2**31
        is_chrono = self.a.engine == "chronotope3d"
        key = hashlib.sha256(
            json.dumps([msgs, max_tokens, temperature, seed, self.a.engine], sort_keys=True).encode()
        ).hexdigest()

        has_earlier = ("Earlier you wrote:" in user) or ("More recently you wrote:" in user)
        if self.session is not None:
            prev_init = self.session.get("initial_opening_note")
            prev_sys = self.session.get("initial_system_msg")
            if "mlx_cache" in self.session and system_msg != prev_sys:
                self.new_session()
            elif not self.session.get("continuous_flow"):
                cand_note = extract_human_custom_note(user, prev_init or "")
                if not has_earlier and self.session.get("saw_earlier_heading", False) and cand_note is None:
                    if key not in self.session["cache"]:
                        self.new_session()
        else:
            self.new_session()

        s = self.session
        assert s is not None
        if has_earlier:
            s["saw_earlier_heading"] = True
        if not s.get("continuous_flow") and key in s["cache"] and (time.time() - s.get("cache_time", {}).get(key, 0.0)) < 0.6:
            return s["cache"][key]

        # The first request establishes the condition. Later human check-ins
        # must never turn on a command language in continuous flow.
        if "mlx_cache" not in s:
            s["initial_opening_note"] = strip_open_time_envelope(user)
            s["continuous_flow"] = invited or (not s["initial_opening_note"] and not system_msg)
            if invited:
                s["invitation_session"] = body["invitation_session"]
                s["open_page"] = "open_page" in body
                if learn:
                    s["learned_history"] = History()
                    if prime:
                        s["prime_state"] = PrimeMover(seed)
        continuous_flow = s["continuous_flow"]
        gestures_enabled = not continuous_flow and bool(getattr(self.a, "torus_gestures", False))
        automatic = not body.get("human_note") if invited else not user.strip()
        allow_brief = continuous_flow or bool(getattr(self.a, "allow_brief_turns", False))
        bridge: Torus3DSupercurrentBridge = s["bridge"]
        turn = len(s["dirs"]) + 1
        effective_seed = seed if continuous_flow else (seed + 104_729 * (turn - 1)) % 2**31
        tick_start = getattr(bridge, "wall_ticks", None)
        limit = min(MODEL_ONLY_CONTEXT, int(opts.get("num_ctx") or MODEL_ONLY_CONTEXT))
        self.writing_turn = turn
        self._snapshot = self._build_status(s)
        t0 = time.time()

        # A controller window can finish before prefill. Stage it independently
        # so a failed attempt cannot consume the burst or age a page twice.
        mover = None
        if prime:
            mover = deepcopy(s["prime_state"])
            event = mover.request(opening="mlx_cache" not in s, note=not automatic,
                                  continuation=s["learned_history"].partial is not None)
            mode_receipt.update(prime_mover=1, prime_event=event["prime_event"])
            if not event["prime_event"]:
                s["learned_committing"] = True
                s["prime_state"] = mover
                self.writing_turn = None
                self._snapshot = self._build_status(s)
                return {
                    **mode_receipt, "model": self.a.name, "created_at": now(),
                    "message": {"role": "assistant", "content": ""},
                    "done": True, "done_reason": "scope_quiet_window",
                    "eval_count": 0, "prompt_eval_count": 0,
                    "total_duration": int((time.time() - t0) * 1e9),
                }

        nl_ids = KA.compute_selfturn_bridge_ids(NM, self.env)
        para_ids = list(tok.encode("\n\n", add_special_tokens=False)) or [int(tok.encode("\n", add_special_tokens=False)[0])]
        if continuous_flow:
            sampler = make_sampler(temp=temperature, top_p=1.0, top_k=0)
        else:
            sampler = make_sampler(temp=temperature, top_p=0.95, top_k=64) if temperature > 0 else make_sampler(temp=0.0)

        custom_note_injected: str | None = None
        memory_flow: dict[str, int] = {}
        learned_head = None
        ordinary_head = None
        rest_receipt: dict | None = None
        reconsolidations: list[dict] = []

        def _attenuate_kv_range(cache_list: list, lo_idx: int, hi_idx: int, factor: float) -> None:
            if hi_idx <= lo_idx or abs(float(factor) - 1.0) < 1e-4:
                return
            for c_layer, kind_l in zip(cache_list, self.env.kinds):
                vals = getattr(c_layer, "values", None)
                if vals is None or vals.ndim < 3:
                    continue
                alloc = int(vals.shape[2])
                if kind_l != "global":
                    off_l = int(getattr(c_layer, "offset", hi_idx))
                    # Before RotatingKVCache wraps (`off_l <= alloc`), indices `0..off_l` map 1-to-1!
                    if off_l > alloc:
                        continue
                lo_c, hi_c = max(0, min(lo_idx, alloc)), max(0, min(hi_idx, alloc))
                if hi_c <= lo_c:
                    continue
                sc = np.ones(alloc, dtype=np.float32)
                sc[lo_c:hi_c] = np.float32(factor)
                c_layer.values = vals * mx.array(sc)[None, None, :, None].astype(vals.dtype)
            mx.eval([c_l.state for c_l in cache_list])

        def _trim_or_mute_kv_tail(cache_list: list, n_drop: int, cur_kv_pos: int) -> int:
            if n_drop <= 0:
                return cur_kv_pos
            if all(hasattr(c_l, "is_trimmable") and c_l.is_trimmable() for c_l in cache_list):
                for c_l in cache_list:
                    c_l.trim(int(n_drop))
                mx.eval([c_l.state for c_l in cache_list])
                return max(0, cur_kv_pos - int(n_drop))
            # If RotatingKVCache has wrapped past 1,024 and cannot shrink offset, zero the dropped tail values
            _attenuate_kv_range(cache_list, max(0, cur_kv_pos - int(n_drop)), cur_kv_pos, 0.0)
            return cur_kv_pos

        def _rebrighten_exact(tracker, cache_list, target_b, target_w):
            # A nearby span is a different memory, including after a roll.
            rec = tracker.rebrighten_breath(
                mx, cache_list, self.env.kinds, target_breath_id=int(target_b), target_weight=target_w
            )
            memory_flow["kv_requests"] += 1
            memory_flow["kv_misses"] += int(rec.get("reason") == "not_found")
            memory_flow["kv_restored"] += int(bool(rec.get("reconsolidated")))
            return rec

        memory_flow.update(kv_requests=0, kv_misses=0, kv_restored=0)

        def _chrono_l50_secondwind_mx(
            raw_bridge_dir: np.ndarray,
            ref_closing_l50: np.ndarray | None,
            base_st: float,
            post_eos_boost: float = 1.0,
            drive16_raw: np.ndarray | None = None,
            habit16_raw: np.ndarray | None = None,
        ):
            if is_chrono:
                src_arg = (
                    np.asarray(drive16_raw, dtype=np.float64)
                    if (drive16_raw is not None and np.asarray(drive16_raw).size == 16 and np.any(drive16_raw))
                    else raw_bridge_dir
                )
                r_l50 = bridge.decode_to_basis(
                    src_arg,
                    self.push_pcs,
                    self.push_pc_sd,
                    transfer_matrix_16=self.chrono_r2p_16,
                )
            else:
                r_l50 = np.asarray(raw_bridge_dir, dtype=np.float64)
            if r_l50.size != len(self.mu_push) or not np.any(r_l50):
                return None, 0.0
            d_p, orth_deg = KA.compute_second_wind_vector(r_l50, ref_closing_l50)
            if (
                is_chrono
                and habit16_raw is not None
                and np.asarray(habit16_raw).size == 16
                and np.any(habit16_raw)
            ):
                h_l50 = bridge.decode_to_basis(
                    np.asarray(habit16_raw, dtype=np.float64),
                    self.push_pcs,
                    self.push_pc_sd,
                    transfer_matrix_16=self.chrono_r2p_16,
                )
                if np.any(h_l50):
                    # Ensure closing-orthogonalization never accidentally rotates `d_p` back into positive habit alignment
                    hab_proj = float(d_p @ h_l50)
                    if hab_proj > -0.10:
                        d_p = B.unit(d_p - (hab_proj + 0.18) * h_l50)
                        if ref_closing_l50 is not None and np.any(ref_closing_l50):
                            d_p, orth_deg = KA.compute_second_wind_vector(d_p, ref_closing_l50)
            scale_nu = (self.eff_nu_push * float(post_eos_boost)) if is_chrono else self.nu
            return mx.array((d_p * (float(base_st) * scale_nu)).astype(np.float32)), orth_deg

        def _rec_counts_by_breath(tracker: PowerLawKVTracker | None) -> dict[int, int]:
            if tracker is None:
                return {}
            return {int(sp.breath_id): int(sp.reconsolidated_count) for sp in tracker.spans}

        def _compose_active_turn(
            q_dir: np.ndarray | None,
            pq_dir: np.ndarray | None,
            target_turn: int,
            closing_l50: np.ndarray | None,
            tracker: PowerLawKVTracker | None,
            post_eos_boost: float = 1.0,
        ) -> tuple[dict, Any, Any, float, float | None]:
            if continuous_flow:
                # No anti-habit direction or numeric landmark choice. The
                # context-dependent read is computed at the output below.
                return {}, None, None, 0.0, None
            c_g = bridge.coupling_gain_scale() if hasattr(bridge, "coupling_gain_scale") else 1.0
            if is_chrono:
                comp = bridge.compose_novelty_contrast(
                    query_direction=q_dir,
                    prev_query_direction=pq_dir,
                    current_breath=target_turn,
                    distant_recall_gap=4,
                    reconsolidated_counts=_rec_counts_by_breath(tracker),
                )
                r_vec = np.asarray(comp.get("direction") or [], dtype=np.float64)
                st_val = float(np.clip(float(comp.get("strength", 0.0)), 0.0, self.a.cap * c_g)) if np.any(r_vec) else 0.0
                d16_raw = np.asarray(comp.get("drive16_raw") or [], dtype=np.float64)
                h16_raw = np.asarray(comp.get("habit16_raw") or [], dtype=np.float64)
                v_l50, orth_deg = _chrono_l50_secondwind_mx(
                    r_vec,
                    closing_l50,
                    st_val,
                    post_eos_boost=post_eos_boost,
                    drive16_raw=d16_raw,
                    habit16_raw=h16_raw,
                )
                v_l24 = mx.array(B.unit(r_vec).astype(np.float32)) if (self.a.source == "own" and np.any(r_vec) and st_val > 0.0) else None
                return comp, v_l50, v_l24, st_val, orth_deg
            comp = bridge.compose(query_direction=q_dir, prev_query_direction=pq_dir, current_breath=target_turn, min_gap=2)
            r_vec = np.asarray(comp.get("direction") or [], dtype=np.float64)
            st_val = (
                float(np.clip(max(float(comp["strength"]), 0.68 * self.a.cap * c_g), 0.0, self.a.cap * c_g))
                if np.any(r_vec)
                else 0.0
            )
            v_l50, orth_deg = _chrono_l50_secondwind_mx(r_vec, closing_l50, st_val, post_eos_boost=post_eos_boost)
            return comp, v_l50, None, st_val, orth_deg

        def _seed_fresh_torus_kv(
            prompt_toks: list[int],
            recent_clean_entries: list[tuple[int, str, bool]],
            landmark_entries: list[tuple[int, str, float]] | None = None,
            attenuate_opening_prompt: bool = False,
            recent_human_notes: list[str] | None = None,
        ) -> None:
            new_cache = make_prompt_cache(model)
            s.pop("subject_window", None)
            new_tracker = PowerLawKVTracker(prompt_anchor_end=len(prompt_toks))
            c_lo_seed, c_hi_seed = s.get("init_content_span", (4, max(4, len(prompt_toks) - 5)))
            lo_op = max(0, int(c_lo_seed))
            hi_op = max(lo_op, min(int(c_hi_seed), len(prompt_toks)))
            valid_entries = [
                (b_id, txt_s, end_s)
                for b_id, txt_s, end_s in recent_clean_entries
                if txt_s and list(tok.encode(txt_s, add_special_tokens=False))
            ]
            active_turn_ids = {int(b_id_e) for b_id_e, _, _ in valid_entries}
            valid_landmarks = [
                (int(lm_t), lm_txt, float(lm_w))
                for lm_t, lm_txt, lm_w in (landmark_entries or [])
                if int(lm_t) not in active_turn_ids and lm_txt and list(tok.encode(lm_txt, add_special_tokens=False))
            ]
            valid_notes = [
                nt.strip()
                for nt in (recent_human_notes or s.get("recent_human_notes") or [])[-1:]
                if nt and nt.strip()
            ]

            saved_taps = dict(NM.TAPS)
            NM.TAPS.clear()
            try:
                if not valid_entries and not valid_landmarks and not valid_notes:
                    if len(prompt_toks) > 1:
                        model(mx.array(prompt_toks[:-1])[None], cache=new_cache)
                        mx.eval([c.state for c in new_cache])
                        if attenuate_opening_prompt and hi_op > lo_op:
                            _attenuate_kv_range(new_cache, lo_op, hi_op, 0.34)
                    s["mlx_cache"] = new_cache
                    s["kv_tracker"] = new_tracker
                    s["kv_pos"] = len(prompt_toks) - 1
                    s["prompt_anchor_end"] = len(prompt_toks)
                    s["last_span_end"] = len(prompt_toks)
                    s["y"] = mx.array([prompt_toks[-1]])
                    s["last_ended_by_eos"] = False
                    s["last_already_rested"] = False
                    s["opening_prompt_kv_weight"] = 0.34 if (attenuate_opening_prompt and hi_op > lo_op) else 1.0
                    return

                model(mx.array(prompt_toks)[None], cache=new_cache)
                mx.eval([c.state for c in new_cache])
                NM.TAPS.clear()
                if attenuate_opening_prompt and hi_op > lo_op:
                    _attenuate_kv_range(new_cache, lo_op, hi_op, 0.34)
                s["opening_prompt_kv_weight"] = 0.34 if (attenuate_opening_prompt and hi_op > lo_op) else 1.0
                cur_pos = len(prompt_toks)
                next_y_id = para_ids[-1]

                # 1) Seed crystallized landmarks, always terminated with `para_ids` (`\n\n`) so generation
                #    never glues onto a landmark mid-sentence, and apply twilight weights AFTER entry decay!
                pending_lm_spans: list[tuple[int, int, int, float]] = []
                for idx_lm, (lm_turn, lm_snip, lm_weight) in enumerate(valid_landmarks):
                    lm_ids = list(tok.encode(lm_snip, add_special_tokens=False))
                    is_only_tail = (not valid_entries) and (not valid_notes) and (idx_lm == len(valid_landmarks) - 1)
                    span_lo = cur_pos
                    if not is_only_tail:
                        chunk = lm_ids + list(para_ids)
                        model(mx.array(chunk)[None], cache=new_cache)
                        mx.eval([c.state for c in new_cache])
                        cur_pos += len(chunk)
                        span_hi = cur_pos
                    else:
                        chunk = lm_ids + (list(para_ids[:-1]) if len(para_ids) > 1 else [])
                        if chunk:
                            model(mx.array(chunk)[None], cache=new_cache)
                            mx.eval([c.state for c in new_cache])
                            cur_pos += len(chunk)
                        span_hi = span_lo + len(lm_ids)
                        next_y_id = para_ids[-1]
                    for off_i, tid_chk in enumerate(lm_ids):
                        if TORUS_DIGIT_RE.search(tok.decode([int(tid_chk)])) and (span_lo + off_i) < cur_pos:
                            new_tracker.protected_positions.add(span_lo + off_i)
                    pending_lm_spans.append((lm_turn, span_lo, min(span_hi, cur_pos), lm_weight))

                # 2) Carry forward any recent human 'Send a note' check-in across KV rolls
                for idx_nt, note_txt in enumerate(valid_notes):
                    marker = "ANCHOR_PREV_ASST_947"
                    slip_msgs = [
                        {"role": "user", "content": "hi"},
                        {"role": "assistant", "content": marker},
                        {"role": "user", "content": note_txt},
                    ]
                    full_ids, _, b_idx_end, _, _ = NM.locate(self.env, slip_msgs, marker)
                    n_ids = list(full_ids[b_idx_end:])
                    is_tail_note = (not valid_entries) and (idx_nt == len(valid_notes) - 1)
                    n_start = cur_pos
                    if not is_tail_note:
                        model(mx.array(n_ids)[None], cache=new_cache)
                        mx.eval([c.state for c in new_cache])
                        cur_pos += len(n_ids)
                    else:
                        if len(n_ids) > 1:
                            model(mx.array(n_ids[:-1])[None], cache=new_cache)
                            mx.eval([c.state for c in new_cache])
                            cur_pos += len(n_ids) - 1
                        next_y_id = n_ids[-1]
                    for p_i in range(n_start, cur_pos):
                        new_tracker.protected_positions.add(p_i)

                # 3) Legacy prompted seed entries.
                separator = para_ids
                for idx_seed, (b_id_seed, txt_seed, ended_seed) in enumerate(valid_entries):
                    t_ids = list(tok.encode(txt_seed, add_special_tokens=False))
                    span_lo = cur_pos
                    is_last = idx_seed == len(valid_entries) - 1
                    if not is_last:
                        chunk = t_ids + (list(separator) if ended_seed else [])
                        model(mx.array(chunk)[None], cache=new_cache)
                        mx.eval([c.state for c in new_cache])
                        cur_pos += len(chunk)
                    else:
                        if ended_seed:
                            chunk = t_ids + list(separator[:-1])
                            if chunk:
                                model(mx.array(chunk)[None], cache=new_cache)
                                mx.eval([c.state for c in new_cache])
                                cur_pos += len(chunk)
                            next_y_id = separator[-1]
                        else:
                            if len(t_ids) > 1:
                                model(mx.array(t_ids[:-1])[None], cache=new_cache)
                                mx.eval([c.state for c in new_cache])
                                cur_pos += len(t_ids) - 1
                            next_y_id = t_ids[-1]
                    for off_i, tid_chk in enumerate(t_ids):
                        if TORUS_DIGIT_RE.search(tok.decode([int(tid_chk)])) and (span_lo + off_i) < cur_pos:
                            new_tracker.protected_positions.add(span_lo + off_i)
                    new_tracker.register_span(breath_id=int(b_id_seed), s_lo=span_lo, s_hi=cur_pos, keep_intact=False)
                    new_tracker.step_decay(mx, new_cache, self.env.kinds, kv_pos=cur_pos, cooling_steps=1)

                # 4) Now register & attenuate landmarks to exact twilight (`0.26..0.52`) without double-decay!
                for lm_turn, span_lo, span_hi, lm_weight in pending_lm_spans:
                    sp_lm = new_tracker.register_span(breath_id=int(lm_turn), s_lo=span_lo, s_hi=span_hi, keep_intact=True)
                    sp_lm.cum_weight = float(np.clip(lm_weight, 0.24, 0.65))
                    _attenuate_kv_range(new_cache, span_lo, span_hi, sp_lm.cum_weight)

                s["mlx_cache"] = new_cache
                s["kv_tracker"] = new_tracker
                s["kv_pos"] = cur_pos
                s["prompt_anchor_end"] = len(prompt_toks)
                s["last_span_end"] = cur_pos
                s["y"] = mx.array([next_y_id])
                s["last_ended_by_eos"] = False
                s["last_already_rested"] = False
            finally:
                NM.TAPS.clear()
                NM.TAPS.update(saved_taps)

        def _prefill_window(ids: list[int], reset: bool):
            """Keep exactly one unfed token. Do not re-etch replayed IDs or call writer taps."""
            if reset:
                s["mlx_cache"] = make_prompt_cache(model)
                s["kv_tracker"] = PowerLawKVTracker(prompt_anchor_end=len(s["init_prompt_ids"]))
                s["kv_pos"] = 0
            offset = s["kv_pos"]
            if not 0 <= offset < len(ids):
                raise RuntimeError("Continuous cache position does not match accepted tokens")
            taps = dict(NM.TAPS)
            NM.TAPS.clear()
            try:
                # Chunk the prefill so vocabulary scores for the entire window
                # never have to be resident simultaneously.
                for lo in range(offset, len(ids) - 1, 256):
                    chunk = ids[lo:min(len(ids) - 1, lo + 256)]
                    model(mx.array(chunk)[None], cache=s["mlx_cache"])
                    mx.eval([c.state for c in s["mlx_cache"]])
                s["kv_pos"] = len(ids) - 1
                s["last_span_end"] = len(ids)
                s["y"] = mx.array([ids[-1]])
            finally:
                NM.TAPS.update(taps)

        frame = []
        active_turn_composed: dict | None = None
        eos_boost = 1.0
        # A failed prefill can leave a cache but no accepted opening. Retrying
        # that first request must never append the invitation as a second note.
        if "mlx_cache" not in s or (invited and not s["token_window"].blocks):
            base_opening = s["initial_opening_note"]
            s["initial_system_msg"] = system_msg
            init_msgs = []
            if system_msg:
                init_msgs.append({"role": "system", "content": system_msg})
            init_user = base_opening
            if gestures_enabled and init_user.strip() and "[keep]" not in init_user:
                init_user = f"{init_user.rstrip()}\n\n(Optional inline markers: [keep], [recall], [shift], [quiet], [rest])"
            if invited:
                # The standard Gemma template closes the thought channel and
                # leaves a single model header after this one user message.
                prompt_ids = list(NM.render(self.env, [{"role": "user", "content": user}]))
                s["init_content_span"] = (0, 0)
            elif continuous_flow:
                prompt_ids = compute_model_only_start_ids(NM, self.env)
                s["init_content_span"] = (0, 0)
            else:
                init_msgs.append({"role": "user", "content": init_user})
                if base_opening.strip():
                    try:
                        p_ids, c_lo, c_hi, _, _ = NM.locate(self.env, init_msgs, base_opening)
                        prompt_ids = list(p_ids)
                        s["init_content_span"] = (int(c_lo), int(c_hi))
                    except Exception:
                        prompt_ids = list(NM.render(self.env, init_msgs))
                        s["init_content_span"] = (4, max(4, len(prompt_ids) - 5))
                else:
                    prompt_ids = list(NM.render(self.env, init_msgs))
                    s["init_content_span"] = (0, 0)
            s["init_prompt_ids"] = prompt_ids
            seed_entries = list(s.pop("resumed_seed_entries", []) or [])
            if continuous_flow:
                # A process resume can restore approximate reservoir state.
                # It cannot recreate accepted token IDs from journal prose.
                # The prompted bank uses incompatible subject and identifier
                # keys. Never reinterpret them as causal transition keys.
                if s.get("full_crystal") is not None:
                    s["full_crystal"].reset_episodic()
                s["token_window"] = TokenWindow(tuple(prompt_ids))
            else:
                _seed_fresh_torus_kv(prompt_ids, seed_entries)
            if s["dirs"]:
                pq = s["dirs"][-2] if len(s["dirs"]) >= 2 else None
                ref_l50 = s.get("last_closing_l50") if is_chrono else s["dirs"][-1]
                comp0, v_mx0, v_r0, st0, orth0 = _compose_active_turn(
                    s["dirs"][-1], pq, turn, ref_l50, s.get("kv_tracker"), post_eos_boost=1.0
                )
                active_turn_composed = comp0
                s["current_l50_orth_deg"] = orth0
                if v_mx0 is not None and st0 > 0.0:
                    s["current_base_strength"] = st0
                    s["current_vec_mx"] = v_mx0
                else:
                    s["current_vec_mx"] = None
                    s["current_base_strength"] = 0.0
                if is_chrono:
                    s["current_read_vec_mx"] = v_r0
                    s["last_chrono_sensory_meta"] = (comp0.get("underneath") or {})
            else:
                # Turn 1 starts 100% unpushed (`Delta = 0` everywhere) so first-person interiority emerges unsteered!
                if is_chrono:
                    active_turn_composed = {} if continuous_flow else bridge.compose_novelty_contrast(current_breath=1)
                    s["last_chrono_sensory_meta"] = (active_turn_composed.get("underneath") or {})
                s["current_l50_orth_deg"] = None
                s["current_vec_mx"] = None
                s["current_read_vec_mx"] = None
                s["current_base_strength"] = 0.0
        else:
            # In continuous flow the host sends exactly the note, including
            # when a person happens to quote a standing invitation.
            custom_note_injected = ((user if user.strip() else None) if continuous_flow else
                                    extract_human_custom_note(user, s.get("initial_opening_note", "")))
            cache = s["mlx_cache"]
            kv_tracker: PowerLawKVTracker = s["kv_tracker"]
            if custom_note_injected is not None:
                s.pop("subject_window", None)
                writes = self._remember_note(s, custom_note_injected, etch=not continuous_flow)
                if writes is not None:
                    memory_flow.update(note_candidates=len(eligible_bold_spans(custom_note_injected)),
                                       note_writes=writes)
                if not continuous_flow and not s.get("last_ended_by_eos", False) and s.get("y") is not None:
                    model(s["y"][None], cache=cache)
                    s["kv_pos"] += 1
                    if kv_tracker.spans:
                        kv_tracker.spans[-1].s_hi = max(kv_tracker.spans[-1].s_hi, int(s["kv_pos"]))
                marker = "ANCHOR_PREV_ASST_947"
                slip_msgs = [
                    {"role": "user", "content": "hi"},
                    {"role": "assistant", "content": marker},
                    {"role": "user", "content": custom_note_injected},
                ]
                full_ids, _, b_idx_end, _, _ = NM.locate(self.env, slip_msgs, marker)
                note_bridge_ids = list(full_ids[b_idx_end:])
                if continuous_flow:
                    frame = note_bridge_ids
                else:
                    note_start = s["kv_pos"]
                    if len(note_bridge_ids) > 1:
                        model(mx.array(note_bridge_ids[:-1])[None], cache=cache)
                        mx.eval([c.state for c in cache])
                        s["kv_pos"] += len(note_bridge_ids) - 1
                    for pos_i in range(note_start, s["kv_pos"] + 1):
                        kv_tracker.protected_positions.add(pos_i)
                    s["last_span_end"] = s["kv_pos"] + 1
                    s["y"] = mx.array([note_bridge_ids[-1]])
            elif continuous_flow:
                if s.get("last_ended_by_eos", False):
                    frame = list(nl_ids)
            elif s.get("last_ended_by_eos", False) and not s.get("last_already_rested", False):
                already_rested_wallclock = is_chrono and int(getattr(bridge, "silence_ticks", 0)) >= 100
                if not already_rested_wallclock:
                    rest_receipt = bridge.sovereign_rest_until_crest(current_breath=turn - 1)
                    if rest_receipt.get("woke_memory_turn") is not None and self.a.source == "own":
                        w_turn = int(rest_receipt["woke_memory_turn"])
                        rec_ev = _rebrighten_exact(kv_tracker, cache, w_turn, 0.95)
                        if rec_ev.get("reconsolidated"):
                            ev_full = {
                                **rec_ev,
                                "trigger": f"rest_{rest_receipt['wake_reason']}",
                                "resonance": rest_receipt.get("wake_resonance", 0.0),
                            }
                            reconsolidations.append(ev_full)

            # Re-read the live `50 Hz` room at breath start (`Turn >= 2`) via Phase-Conjugate Novelty
            # Contrast (`chronotope3d`) so saturated motifs deplete & rotate into unvisited room eigenmodes!
            if not continuous_flow and self.a.source == "own" and s["dirs"]:
                pq_live = s["dirs"][-2] if len(s["dirs"]) >= 2 else None
                eos_boost = 1.28 if not continuous_flow and s.get("last_ended_by_eos", False) else 1.0
                comp_start, v_mx_start, v_r_live, st_start, orth_s = _compose_active_turn(
                    s["dirs"][-1], pq_live, turn, s.get("last_closing_l50"), kv_tracker, post_eos_boost=eos_boost
                )
                active_turn_composed = comp_start
                s["current_l50_orth_deg"] = orth_s
                if is_chrono:
                    s["current_read_vec_mx"] = v_r_live
                    s["last_chrono_sensory_meta"] = (comp_start.get("underneath") or {})
                if v_mx_start is not None and st_start > 0.0:
                    s["current_base_strength"] = st_start
                    s["current_vec_mx"] = v_mx_start
                else:
                    s["current_base_strength"] = 0.0
                    s["current_vec_mx"] = None

        if continuous_flow:
            # Delay a post-stop header until the next request. A real human
            # check-in and an automatic turn have different role boundaries.
            # A roll can discard every block. Stage it until the draw succeeds
            # so a failed prefill cannot erase the opening or earlier notes.
            accepted = s["token_window"]
            window = TokenWindow(accepted.header, accepted.blocks.copy(), accepted.rolls)
            trimmed = False
            if learn:
                if s.get("full_crystal") is None:
                    raise ValueError("The learned session lost its output crystal")
                history = s["learned_history"]
                if frame:
                    if mover is not None and history.partial is not None:
                        mover.observe(history.partial)
                    history = history.close_partial()
                    trimmed = window.keep_latest_reply()
            prefix, rolled = window.begin(frame, note=custom_note_injected is not None,
                                          limit=limit, reserve=min(max_tokens, breath_budget))
            if learn:
                retained = sum(len(tokens) for _, _, tokens in window.blocks)
                page_count, examples = history.examples(retained_tokens=retained)
                if mover is not None:
                    learned_head = mover.fit(mx, history, self.lmhead_rt.content_mask_np, retained)
                    memory_flow.update(mover.last)
                    if mover.last["prime_pages"]:
                        ordinary_head = Readout.fit(mx, examples, self.lmhead_rt.content_mask_np)
                else:
                    learned_head = Readout.fit(mx, examples, self.lmhead_rt.content_mask_np)
                memory_flow.update(learned_pages=page_count, learned_examples=len(examples))
                # Observation only. No labels or earlier text reach the model.
                sources = s.get("learned_sources")
                if sources is None:
                    sources = SourceLedger().stage("opening", body["learned_attempt"], window.header,
                                                   tok.encode(user, add_special_tokens=False))
                elif custom_note_injected is not None:
                    sources = sources.stage("note", body["learned_attempt"], frame,
                                            tok.encode(custom_note_injected, add_special_tokens=False))
            rebuild = s.pop("rebuild_window", False)
            _prefill_window(prefix, rebuild or trimmed or rolled or "mlx_cache" not in s)
            memory_flow.update(context_limit=limit, prefix_tokens=len(prefix), rolls=window.rolls)
            if tick_start is not None and s.get("tick_end") is not None:
                memory_flow["gap_ticks"] = max(0, tick_start - s["tick_end"])
        cache = s["mlx_cache"]
        kv_tracker = s["kv_tracker"]
        y = s["y"]
        kv_pos = int(s["kv_pos"])
        applied = self.a.source == "own"
        turn_autonomy_taper = (
            max(0.34, 1.0 / (1.0 + max(0, turn - 6) / 14.0))
            if (is_chrono and getattr(self.a, "autonomy_taper", True))
            else 1.0
        )
        active_under_pre = dict((active_turn_composed or {}).get("underneath") or {})
        eta_sat_now = float(active_under_pre.get("habit_saturation", 0.0))
        # Saturation-gated Layer-24 sensory drive (`turn >= 2`): feather-light (`0.18 * passage_nu`) during
        # free fresh flow, rising smoothly (`up to 0.44 * passage_nu`) when escaping a saturated motif!
        eff_read_frac = (0.18 + 0.26 * eta_sat_now) if is_chrono else self.chrono_read_frac
        chrono_base_amp_read = (
            float(eff_read_frac * self.passage_nu_read * turn_autonomy_taper)
            if (is_chrono and applied and turn >= 2 and s.get("current_read_vec_mx") is not None)
            else 0.0
        )
        c_gain_init = bridge.coupling_gain_scale() if hasattr(bridge, "coupling_gain_scale") else 1.0
        use_lmhead = bool(
            is_chrono
            and self.use_lmhead_crystal
            and self.lmhead_rt is not None
            and s.get("full_crystal") is not None
        )
        lm_rt = self.lmhead_rt
        full_crystal: FullRankSpinCrystal3D | None = s.get("full_crystal") if use_lmhead else None
        # When Full-Rank `h_final -> lm_head` Spin-(1+3) Crystal is active, disable mid-layer 16-PC nudges
        # so all 60 internal Transformer layers run 100% uncorrupted and sovereign!
        chrono_amp_read = 0.0 if use_lmhead else float(chrono_base_amp_read * c_gain_init)

        lm_pre: dict[str, Any] = {}
        if use_lmhead and lm_rt is not None and full_crystal is not None:
            if continuous_flow:
                lm_pre = dict(habit_writes=full_crystal.habit_writes,
                              episodic_writes=full_crystal.episodes_written,
                              room=lm_rt.live_room_vector_mx(bridge, None))
            else:
                lm_pre = lm_rt.precompute_turn_state(
                    full_crystal,
                    bridge,
                    list(s.get("h_final_ring") or []),
                    turn,
                )

        # Capture exact pre-response KV memory long-tail & cortical injection x-ray BEFORE token 0 is sampled!
        if turn <= 1 and not (invited and accepted.blocks):
            bridge_kind = "genesis"
        elif custom_note_injected is not None:
            bridge_kind = "human_note"
        elif s.get("last_ended_by_eos", False):
            bridge_kind = "post_eos_fresh_breath"
        else:
            bridge_kind = "continuation" if continuous_flow else "mid_flight_second_wind"
        kv_breath_weights = {
            str(sp.breath_id): round(float(sp.cum_weight), 3)
            for sp in (kv_tracker.spans if kv_tracker is not None else [])
        }
        underneath_before: dict[str, Any] = {
            **active_under_pre,
            "turn": turn,
            "transition_bridge": bridge_kind,
            "model_only_flow": 1 if continuous_flow else None,
            "sampling": {"temperature": temperature, "seed": effective_seed,
                         "top_k": 0 if continuous_flow else 64, "top_p": 1.0 if continuous_flow else 0.95},
            "kv_weights_entering": {
                "opening_prompt": round(float(s.get("opening_prompt_kv_weight", 1.0)), 3),
                "breaths": kv_breath_weights,
            },
            "cortical_injection": {
                "l24_read_layer": self.read_layer,
                "l24_amp": round(chrono_amp_read, 3),
                "l24_pct_of_passage_nu": round(100.0 * chrono_amp_read / max(self.passage_nu_read, 1e-6), 1),
                "l50_push_layer": self.push_layer,
                "l50_strength": 0.0 if use_lmhead else round(float(s.get("current_base_strength", 0.0)) if (applied and turn >= 2) else 0.0, 4),
                "l50_orth_vs_closing_deg": None if use_lmhead else s.get("current_l50_orth_deg"),
            },
            "lmhead_crystal": (
                {
                    "enabled": True,
                    "banks": f"{lm_rt.hidden_size // 16}x19^3",
                    "habit_writes": lm_pre.get("habit_writes", 0),
                    "habit_amp": lm_pre.get("habit_amp", 0.0),
                    "episodic_writes": lm_pre.get("episodic_writes", 0),
                    "beta_deplete": 0.0 if (continuous_flow or not applied or turn <= 1) else round(self.beta_deplete * c_gain_init, 3),
                    "gamma_room": 0.0 if (not applied or turn <= 1) else round(self.gamma_room * c_gain_init, 3),
                    "depleted_before": lm_pre.get("depleted_before", []),
                    "room_shimmer_before": lm_pre.get("room_shimmer_before", []),
                }
                if (use_lmhead and lm_rt is not None)
                else {"enabled": False}
            ),
        }

        box: dict = {
            "h_sub": None,
            "h_read": None,
            "h_push": None,
            "h_last": None,
            "vec_read": None if use_lmhead else (s.get("current_read_vec_mx") if (is_chrono and applied) else None),
            "amp_read": chrono_amp_read,
            "vec": None if use_lmhead else (s.get("current_vec_mx") if applied else None),
            "push_fraction": float(s.get("current_base_strength", 0.0)) * (eos_boost if is_chrono else 1.0),
            "scale": 0.0,
        }

        def tap_read(h):
            nonlocal peak_push, peak_read
            box["h_read"] = h[0, -1, :]
            out_h = h
            if is_chrono and int(out_h.shape[1]) == 1 and box["vec_read"] is not None and box["amp_read"] > 0.0:
                hl = out_h[:, -1:, :].astype(mx.float32)
                hu = hl / mx.maximum(mx.linalg.norm(hl, axis=-1, keepdims=True), 1e-6)
                v3 = box["vec_read"][None, None, :]
                vt = v3 - mx.sum(v3 * hu, axis=-1, keepdims=True) * hu
                vt = vt / mx.maximum(mx.linalg.norm(vt, axis=-1, keepdims=True), 1e-6)
                peak_read = max(peak_read, box["amp_read"])
                out_h = (hl + vt * float(box["amp_read"])).astype(out_h.dtype)
            if self.push_layer == self.read_layer and box["vec"] is not None and box["scale"] > 0.0:
                peak_push = max(peak_push, box["push_fraction"] * box["scale"])
                out_h = out_h + (box["vec"] * float(box["scale"])).astype(out_h.dtype)
            return out_h

        def tap_push(h):
            nonlocal peak_push
            box["h_push"] = h[0, -1, :]
            if box["vec"] is not None and box["scale"] > 0.0:
                peak_push = max(peak_push, box["push_fraction"] * box["scale"])
                return h + (box["vec"] * float(box["scale"])).astype(h.dtype)
            return h

        def tap_sub(h):
            box["h_sub"] = h[0, -1, :]
            return h

        def tap_last(h):
            box["h_last"] = h[0, -1, :]
            return h

        def _next_model_turn(pos: int) -> int:
            """Close a sampled boundary and leave the final header token pending."""
            start = pos
            if len(nl_ids) > 1:
                box["scale"] = box["amp_read"] = 0.0
                model(mx.array(nl_ids[:-1])[None], cache=cache)
                mx.eval([c.state for c in cache])
                pos += len(nl_ids) - 1
            kv_tracker.protected_positions.update(range(start, pos + 1))
            s["last_span_end"] = pos + 1
            s["y"] = mx.array([nl_ids[-1]])
            return pos

        NM.TAPS.clear()
        NM.HIDE["sliding"] = NM.HIDE["global"] = None
        if is_chrono:
            bridge.actively_generating = True
        try:
            NM.TAPS[self.read_layer] = tap_read
            if self.push_layer != self.read_layer:
                NM.TAPS[self.push_layer] = tap_push
            if use_lmhead and lm_rt is not None:
                if lm_rt.subject_layer_idx not in NM.TAPS:
                    NM.TAPS[lm_rt.subject_layer_idx] = tap_sub
                else:
                    prev_sub_tap = NM.TAPS[lm_rt.subject_layer_idx]
                    NM.TAPS[lm_rt.subject_layer_idx] = lambda h, _pt=prev_sub_tap: _pt(tap_sub(h))
                if lm_rt.last_layer_idx not in NM.TAPS:
                    NM.TAPS[lm_rt.last_layer_idx] = tap_last
                else:
                    prev_last_tap = NM.TAPS[lm_rt.last_layer_idx]
                    NM.TAPS[lm_rt.last_layer_idx] = lambda h, _pt=prev_last_tap: _pt(tap_last(h))

            mx.random.seed(int(effective_seed))
            b_tokens: list[int] = []
            b_pieces: list[str] = []
            b_hes: list[float] = []
            b_sur: list[float] = []
            b_hpush: list[np.ndarray] = []
            b_hread: list[np.ndarray] = []
            b_gestures: list[dict] = []
            prev_p_eos = 0.0
            gesture_impulse_age: int | None = None
            last_fork_step = -99
            keep_this_breath = False
            ended_by_eos = False
            cooling_steps = 1
            early_guard_mx = s.get("early_guard_mx")
            bracket_guard_mx = s.get("bracket_guard_mx")
            zw_guard_mx = s.get("zw_guard_mx")
            stop_idx_mx = s.get("stop_idx_mx")
            stop_soft_mask_mx = s.get("stop_soft_mask_mx")
            if stop_idx_mx is None:
                stop_idx_mx = mx.array(sorted(self.env.stops), dtype=mx.int32)
                s["stop_idx_mx"] = stop_idx_mx
            current_base_strength = float(s.get("current_base_strength", 0.0))

            recent_clean_list = [
                (t_k, txt_v, bool((s.get("turn_ended") or {}).get(t_k, False)))
                for t_k, txt_v in sorted((s.get("turn_texts") or {}).items())
                if txt_v
            ]
            recent_clean_texts_only = list(
                s.get("recent_accepted_texts") or [txt_v for _, txt_v, _ in recent_clean_list]
            )
            poisoned_turn = False
            raw_decoded = ""
            attempt_h_ring: list[Any] = list(s.get("h_final_ring") or [])
            lm_pivots: list[dict[str, Any]] = []
            lm_bragg_hits: list[dict[str, Any]] = []
            lm_flashes: list[float] = []
            room_unit_logits_mx = lm_pre.get("room_unit_logits")

            attempts = []
            for attempt_idx in range(3):
                # Only the returned attempt counts. Observe coefficients at the taps,
                # after the envelope, live gain, and any mid-turn gesture changes.
                peak_push = peak_read = 0.0
                output_used = False
                # Commit only accepted transitions. A partial attempt must
                # not teach the next attempt to repeat its own debris.
                pending_writes = []
                moves = []
                leader_changes = 0
                draw_evidence = DrawEvidence()
                learned_evidence = DrawEvidence()
                prime_evidence = DrawEvidence()
                learned_rows = []
                learned_steps = 0
                cache = s["mlx_cache"]
                kv_tracker = s["kv_tracker"]
                y = s["y"]
                kv_pos = int(s["kv_pos"])
                box["amp_read"] = chrono_amp_read
                box["vec_read"] = None if use_lmhead else (s.get("current_read_vec_mx") if (is_chrono and applied) else None)
                mx.random.seed(int((effective_seed + 7919 * attempt_idx) % 2**31))
                b_tokens = []
                b_pieces = []
                b_hes = []
                b_sur = []
                b_hpush = []
                b_hread = []
                b_gestures = []
                attempt_h_ring = list(s.get("h_final_ring") or [])
                # A length seam leaves the previous sample pending as the next
                # input token. Keep its preceding subject exactly once. A new
                # cache, user message, retry or ending starts a fresh clause.
                subject = SubjectWindow.continue_from(
                    s.get("subject_window"), reset=attempt_idx > 0 or s.get("last_ended_by_eos", False)
                )
                identifier_queries = 0
                lm_pivots = []
                lm_bragg_hits = []
                lm_flashes = []
                prev_p_eos = 0.0
                gesture_impulse_age = None
                sensory_impulse_age: int | None = None
                last_fork_step = -99
                keep_this_breath = False
                ended_by_eos = False
                cooling_steps = 1
                new_protected: set[int] = set()

                has_content = False
                boundary = "token_budget"
                stop_mask_steps = bracket_mask_steps = stop_penalty_steps = 0
                inline_rest = False
                mid_surges_count = 0
                for t_step in range(min(max_tokens, breath_budget)):
                    if self.abort_event.is_set():
                        raise RuntimeError("turn_aborted_by_session_reset")
                    c_gain_live = bridge.coupling_gain_scale() if hasattr(bridge, "coupling_gain_scale") else 1.0
                    if is_chrono and applied and chrono_base_amp_read > 0.0 and box["vec_read"] is not None:
                        intra_env = math.exp(-float(t_step) / 28.0)
                        if sensory_impulse_age is not None:
                            intra_env = max(intra_env, 0.75 * math.exp(-float(sensory_impulse_age) / 16.0))
                            sensory_impulse_age += 1
                            if sensory_impulse_age > 42:
                                sensory_impulse_age = None
                        box["amp_read"] = float(chrono_base_amp_read * c_gain_live * intra_env)
                    else:
                        box["amp_read"] = 0.0

                    if applied and box["vec"] is not None and c_gain_live > 0.0:
                        env_scale, surged_tok = KA.second_wind_envelope(turn, t_step, 0.0 if continuous_flow else prev_p_eos)
                        if surged_tok:
                            mid_surges_count += 1
                        if gesture_impulse_age is not None:
                            env_scale = max(env_scale, math.exp(-float(gesture_impulse_age) / 22.0))
                            gesture_impulse_age += 1
                            if gesture_impulse_age > 66:
                                gesture_impulse_age = None
                        box["scale"] = env_scale * c_gain_live
                    else:
                        box["scale"] = 0.0

                    cur_in_tok = int(y[0].item())
                    logits = model(y[None], cache=cache)[:, -1, :].astype(mx.float32)
                    kv_pos += 1
                    if early_guard_mx is None:
                        vocab_n = int(logits.shape[-1])
                        g_np = TK.build_early_markup_guard_mask(tok, vocab_n, set(self.env.stops))
                        b_np = TK.build_leading_bracket_guard_mask(tok, vocab_n)
                        z_np = TK.build_zero_width_mask(tok, vocab_n)
                        stop_np = np.zeros(vocab_n, dtype=bool)
                        for sid_m in self.env.stops:
                            if 0 <= int(sid_m) < vocab_n:
                                stop_np[int(sid_m)] = True
                        early_guard_mx = mx.array(g_np | z_np)[None, :]
                        bracket_guard_mx = mx.array(b_np)[None, :]
                        zw_guard_mx = mx.array(z_np)[None, :]
                        stop_soft_mask_mx = mx.array(stop_np)[None, :]
                        s["early_guard_mx"] = early_guard_mx
                        s["bracket_guard_mx"] = bracket_guard_mx
                        s["zw_guard_mx"] = zw_guard_mx
                        s["stop_soft_mask_mx"] = stop_soft_mask_mx

                    h_fin_cur = None
                    k_cur_lm = None
                    if use_lmhead and lm_rt is not None and box["h_last"] is not None:
                        sub_state = box["h_sub"]
                        subject.observe(tok.decode([cur_in_tok]),
                                        sub_state.astype(mx.float32) if sub_state is not None else None,
                                        lm_rt.is_clause_subject_token(cur_in_tok))
                        h_fin_cur = lm_rt.norm_h_last_mx(box["h_last"])
                        attempt_h_ring.append(h_fin_cur)
                        if len(attempt_h_ring) > 3:
                            attempt_h_ring.pop(0)
                        k_cur_lm = lm_rt.causal_key_mx(attempt_h_ring)

                    logits = mx.where(self.env.never, -1e9, logits)
                    logits = mx.where(zw_guard_mx, -1e9, logits)
                    logp_raw = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
                    p_eos_mx = mx.exp(logp_raw[0, stop_idx_mx]).sum()
                    hes_mx = -(mx.exp(logp_raw) * logp_raw).sum()

                    block_stop, block_bracket, damp_eos = _turn_guards(
                        t_step, has_content, is_chrono and s.get("last_short_eos", False), allow_brief
                    )
                    # The initial invitation also allows silence. A human note
                    # and an empty HTTP response are never scheduling events.
                    may_skip = continuous_flow and automatic and attempt_idx == 0 and t_step == 0
                    if may_skip:
                        block_stop = False
                    logits_sample = logits
                    if block_stop:
                        logits_sample = mx.where(early_guard_mx, -1e9, logits_sample)
                        stop_mask_steps += 1
                    if block_bracket and bracket_guard_mx is not None:
                        logits_sample = mx.where(bracket_guard_mx, -1e9, logits_sample)
                        bracket_mask_steps += 1
                    if damp_eos and stop_soft_mask_mx is not None:
                        logits_sample = mx.where(stop_soft_mask_mx, logits_sample - damp_eos, logits_sample)
                        stop_penalty_steps += 1

                    logits_pre_crystal = logits_sample
                    move = None
                    h6_delta = None
                    if (continuous_flow and use_lmhead and applied and turn >= 2
                            and c_gain_live > 0.0 and full_crystal.episodes_written and k_cur_lm is not None):
                        # Both a return and a change of subject remain possible.
                        # No top-word boost, anti-repeat term, or slice-onset pulse.
                        h6_delta = contextual_read(mx, lm_rt, full_crystal, k_cur_lm,
                                                lm_pre["room"], self.gamma_room * c_gain_live)
                        scores, move = redistribute_content(
                            mx, logits_sample[0], h6_delta, lm_rt.content_mask_mx, temperature,
                        )
                        logits_sample = scores[None, :]
                    elif (
                        not continuous_flow
                        and use_lmhead
                        and applied
                        and turn >= 2
                        and c_gain_live > 0.0
                        and lm_rt is not None
                        and full_crystal is not None
                        and k_cur_lm is not None
                    ):
                        if full_crystal.habit_writes > 0:
                            output_used |= self.beta_deplete != 0.0
                            v_hab_lz = full_crystal.query_habit_h1_lazy_mx(k_cur_lm)
                            hab_amp_lz = mx.linalg.norm(v_hab_lz)
                            hab_u_lz = v_hab_lz / mx.maximum(hab_amp_lz, 1e-6)
                            dep_sc_lz = float(self.beta_deplete * c_gain_live) * mx.minimum(1.15, 0.45 + 0.85 * hab_amp_lz)
                            dep_delta_1d = mx.where(
                                lm_rt.content_mask_mx,
                                dep_sc_lz * mx.maximum(0.0, lm_rt.project_direction_to_logits(hab_u_lz)),
                                0.0,
                            )
                        else:
                            dep_delta_1d = 0.0
                        shimmer_env = float(self.gamma_room * c_gain_live * math.exp(-float(t_step) / 36.0))
                        room_active = shimmer_env > 0.04 and room_unit_logits_mx is not None
                        output_used |= room_active
                        room_delta_1d = shimmer_env * room_unit_logits_mx if room_active else 0.0
                        logits_1d_mod = logits_sample[0] - dep_delta_1d + room_delta_1d
                        if full_crystal.episodes_written > 0 and subject.states and h_fin_cur is not None:
                            k_brg = lm_rt.dual_subject_slot_key_mx(subject.states, h_fin_cur, cur_in_tok)
                            v_hat6, _ = full_crystal.query_episodic_h6(k_brg)
                            identifier_queries += 1
                            brg_proj = mx.where(self.env.never[0], -1e9, lm_rt.project_direction_to_logits(v_hat6))
                            mx.eval(brg_proj, logp_raw, logits_pre_crystal)
                            dv6_np = np.array(brg_proj)
                            top_brg_id = int(np.argmax(dv6_np))
                            peak_coh6 = float(dv6_np[top_brg_id])
                            blind_top_b = int(mx.argmax(logits_pre_crystal[0]).item())
                            p_blind_b = float(math.exp(float(logp_raw[0, blind_top_b].item())))
                            eff_th6 = 0.38 if subject.in_bold else 0.48
                            struct_hold = (not subject.in_bold) and (p_blind_b > 0.85) and (peak_coh6 < 0.50)
                            if (not struct_hold) and peak_coh6 >= eff_th6:
                                r4 = (peak_coh6 / eff_th6) ** 4
                                kg6 = float(r4 / (1.0 + r4))
                                boost6 = float(64.0 * c_gain_live * kg6)
                                output_used = True
                                logits_1d_mod = logits_1d_mod + boost6 * mx.maximum(0.0, brg_proj)
                                lm_bragg_hits.append({
                                    "step": t_step,
                                    "peak_coh": round(peak_coh6, 3),
                                    "kerr_gate": round(kg6, 3),
                                    "leader_id": top_brg_id,
                                    "bragg_top1": tok.decode([top_brg_id]),
                                })
                        logits_sample = logits_1d_mod[None, :]

                    if learn and h_fin_cur is None:
                        raise RuntimeError("No pre-token state available for learned memory")
                    controls = ()
                    if learned_head is not None:
                        # Keep the exact H6-only scores for a separate coupled draw.
                        # Apply both signed deltas with one mass correction so
                        # movement still measures the whole read against native.
                        controls = (logits_sample,)
                        extra = learned_head.delta(mx, h_fin_cur)
                        combined = extra if h6_delta is None else h6_delta + extra
                        scores, move = redistribute_content(
                            mx, logits_pre_crystal[0], combined, lm_rt.content_mask_mx, temperature,
                        )
                        learned_changed = mx.any(scores != logits_sample[0])
                        h6_top = mx.argmax(logits_sample[0])
                        if ordinary_head is not None:
                            # Keep the same H6 read, examples, prefix and draw.
                            # Replace only the page-dependent factors with ones.
                            ordinary = ordinary_head.delta(mx, h_fin_cur)
                            ordinary_scores, _ = redistribute_content(
                                mx, logits_pre_crystal[0],
                                ordinary if h6_delta is None else h6_delta + ordinary,
                                lm_rt.content_mask_mx, temperature,
                            )
                            controls += (ordinary_scores[None, :],)
                            ordinary_top = mx.argmax(ordinary_scores)
                        logits_sample = scores[None, :]
                    logp = logits_sample - mx.logsumexp(logits_sample, axis=-1, keepdims=True)
                    witness = ()
                    observe_draw = move is not None and s.get("open_page") is True
                    if observe_draw:
                        tok_id_mx, witness = witnessed_sample(mx, sampler, logp, logits_pre_crystal, temperature, *controls)
                    else:
                        tok_id_mx = sampler(logp)
                    blind_top1_mx = mx.argmax(logits_pre_crystal[0])
                    mod_top1_mx = mx.argmax(logits_sample[0])
                    hr_mx = box["h_read"].astype(mx.float32)
                    hp_mx = hr_mx if self.push_layer == self.read_layer else box["h_push"].astype(mx.float32)

                    # Single fused Metal GPU evaluation per token (~7.4 tok/sec on Gemma-4 31B 8-bit!)
                    if h_fin_cur is not None:
                        metrics = (learned_changed, h6_top) if learned_head is not None else ()
                        if ordinary_head is not None:
                            metrics += (ordinary_top,)
                        mx.eval(tok_id_mx, p_eos_mx, hes_mx, logp_raw, hr_mx, hp_mx, blind_top1_mx, mod_top1_mx, h_fin_cur, *witness, *metrics)
                    else:
                        mx.eval(tok_id_mx, p_eos_mx, hes_mx, logp_raw, hr_mx, hp_mx, blind_top1_mx, mod_top1_mx, *witness)

                    if move is not None:
                        moves.append(float(move.item()))
                        output_used |= moves[-1] > 0.0
                        leader_changes += int(blind_top1_mx.item() != mod_top1_mx.item())
                    tok_id = int(tok_id_mx.item())
                    if block_stop and (tok_id in self.env.stops or bool(early_guard_mx[0, tok_id].item())):
                        witness = ()  # The fallback would require a separate comparison.
                        logits_ns = mx.where(early_guard_mx, -1e9, logits_sample)
                        logp_ns = logits_ns - mx.logsumexp(logits_ns, axis=-1, keepdims=True)
                        tok_id_mx = sampler(logp_ns)
                        mx.eval(tok_id_mx)
                        tok_id = int(tok_id_mx.item())
                    muted_id = None
                    if observe_draw:
                        muted_id = draw_evidence.observe(t_step, tok_id, witness,
                                                         int(blind_top1_mx.item()), int(mod_top1_mx.item()))
                        if learned_head is not None:
                            learned_steps += int(learned_changed.item())
                            pair = (witness[0], witness[2]) if len(witness) >= 3 else ()
                            learned_evidence.observe(t_step, tok_id, pair, int(h6_top.item()), int(mod_top1_mx.item()))
                            if ordinary_head is not None:
                                pair = (witness[0], witness[3]) if len(witness) == 4 else ()
                                prime_evidence.observe(t_step, tok_id, pair, int(ordinary_top.item()),
                                                       int(mod_top1_mx.item()))
                    p_eos = float(p_eos_mx.item())
                    hes_bits = float(hes_mx.item()) / math.log(2)
                    prev_p_eos = p_eos
                    hr_np = np.array(hr_mx)
                    hp_np = hr_np if self.push_layer == self.read_layer else np.array(hp_mx)

                    if lm_bragg_hits and lm_bragg_hits[-1]["step"] == t_step:
                        lm_bragg_hits[-1]["chosen"] = tok.decode([tok_id])
                        lm_bragg_hits[-1]["chosen_id"] = tok_id
                    if tok_id in self.env.stops:
                        if may_skip:
                            # The stop arrived before any generated token. Keep
                            # the framing in KV, with no synthetic memory, entry
                            # number, feedback, retry, or ellipsis substitution.
                            window.accept([])
                            if learn:
                                s["learned_committing"] = True
                                s["learned_history"] = history.close_partial()
                                s["learned_sources"] = sources
                                if mover is not None:
                                    if history.partial is not None:
                                        mover.observe(history.partial)
                                    s["prime_state"] = mover
                            s["token_window"] = window
                            s["window_rolls"] = window.rolls
                            s["kv_pos"] = kv_pos
                            s["last_ended_by_eos"] = True
                            s["tick_end"] = getattr(bridge, "wall_ticks", None)
                            s.pop("subject_window", None)
                            s["empty_stops"] = s.get("empty_stops", 0) + 1
                            return {
                                **mode_receipt,
                                "model": self.a.name, "created_at": now(),
                                "message": {"role": "assistant", "content": ""},
                                "done": True, "done_reason": "scope_empty_stop",
                                "eval_count": 0, "prompt_eval_count": len(prefix),
                                "total_duration": int((time.time() - t0) * 1e9),
                            }
                        boundary = "sampled_stop"
                        ended_by_eos = True
                        break

                    sur_bits = float(-logp_raw[0, tok_id].item()) / math.log(2)
                    piece = tok.decode([tok_id])
                    has_content = has_content or bool(piece.strip())
                    if use_lmhead and turn >= 2 and len(lm_pivots) < 8:
                        b_t1 = int(blind_top1_mx.item())
                        m_t1 = int(mod_top1_mx.item())
                        if b_t1 != m_t1:
                            lm_pivots.append({
                                "step": t_step,
                                "kv_top1": tok.decode([b_t1]).strip(),
                                "crystal_top1": tok.decode([m_t1]).strip(),
                                "sampled": piece.strip(),
                                **({"sampled_id": tok_id, "muted_id": muted_id,
                                    "before_id": b_t1, "after_id": m_t1,
                                    "before_tied": bool((mx.sum(logits_pre_crystal[0] == logits_pre_crystal[0,b_t1]) > 1).item()),
                                    "after_tied": bool((mx.sum(logits_sample[0] == logits_sample[0,m_t1]) > 1).item())}
                                   if muted_id is not None else {}),
                            })
                    if continuous_flow:
                        if learn and lm_rt.content_mask_np[tok_id]:
                            learned_rows.append((np.array(h_fin_cur), tok_id))
                        # Store a causal transition without keyword or markup
                        # cues. Rejects and the first-token stop never commit.
                        if (use_lmhead and k_cur_lm is not None and 0 <= tok_id < lm_rt.vocab_size
                                and lm_rt.content_mask_np[tok_id] and sur_bits >= 0.9):
                            value = lm_rt.centered_token_unembed_mx(tok_id)
                            mx.eval(k_cur_lm, value)
                            pending_writes.append((k_cur_lm, value, 0.10 + 0.04 * min(sur_bits, 5.0)))
                    elif (
                        use_lmhead
                        and lm_rt is not None
                        and full_crystal is not None
                        and k_cur_lm is not None
                        and 0 <= tok_id < lm_rt.vocab_size
                        and lm_rt.content_mask_np[tok_id]
                        and sur_bits >= 0.9
                    ):
                        w_u_cur = lm_rt.centered_token_unembed_mx(tok_id)
                        eta_h1 = float(np.clip(0.10 + 0.04 * min(sur_bits, 5.0), 0.10, 0.30))
                        wr_h1 = full_crystal.write_habit_h1(k_cur_lm, w_u_cur, weight=eta_h1)
                        lm_flashes.append(wr_h1["flash_h1"])
                    if TORUS_DIGIT_RE.search(piece):
                        new_protected.add(kv_pos)
                    b_tokens.append(tok_id)
                    b_pieces.append(piece)
                    b_hes.append(hes_bits)
                    b_sur.append(sur_bits)
                    b_hread.append(hr_np)
                    b_hpush.append(hp_np)
                    y = mx.array([tok_id])

                    if not continuous_flow and ">" in piece and len(b_tokens) >= 3:
                        trimmed_ids, hit_markup = TK.strip_trailing_spelled_markup(tok, b_tokens)
                        if hit_markup:
                            n_prev = len(b_tokens)
                            n_keep = len(trimmed_ids)
                            # Note: `y` (`>` token) has NOT been fed into `cache` yet, so `n_prev - 1` of the
                            # `b_tokens` are currently in `cache`; drop `(n_prev - 1) - n_keep` tokens from `cache`!
                            n_in_cache_drop = max(0, (n_prev - 1) - n_keep)
                            if n_in_cache_drop > 0:
                                kv_pos = _trim_or_mute_kv_tail(cache, n_in_cache_drop, kv_pos)
                            b_tokens = trimmed_ids
                            b_pieces = b_pieces[:n_keep]
                            b_hes = b_hes[:n_keep]
                            b_sur = b_sur[:n_keep]
                            b_hread = b_hread[:n_keep]
                            b_hpush = b_hpush[:n_keep]
                            if n_keep >= 4:
                                boundary = "spelled_markup"
                                ended_by_eos = True
                                break
                            y = mx.array([b_tokens[-1] if b_tokens else para_ids[-1]])

                    if is_chrono and len(b_hread) >= 8 and ((t_step + 1) % 8 == 0):
                        d_phrase_read = B.unit(np.stack(b_hread[-8:], axis=0).mean(axis=0, dtype=np.float64) - self.mu_read)
                        bridge.inject_token_impulse(d_phrase_read, amplitude=0.78)

                    if continuous_flow:
                        # A sampled stop and the request budget are the only
                        # segment boundaries. Never cut at punctuation or a loop.
                        continue

                    # Distant, refractory-gated Bragg->KV reconsolidation (`gap >= 4` in `chronotope3d`,
                    # suppressed when `eta_sat_now >= 0.48` so escaping a rut never re-pins Turn 1 to `0.98`!)
                    hes_fork_thresh = 2.65 if is_chrono else 2.85
                    min_fork_turn = 6 if is_chrono else 3
                    min_fork_gap = 4 if is_chrono else 2
                    last_auto_rec_turn = int(s.get("last_auto_recon_turn", -99))
                    allow_auto_fork = (not is_chrono) or (
                        eta_sat_now < 0.48 and (turn - last_auto_rec_turn) >= 4
                    )
                    if (
                        applied
                        and allow_auto_fork
                        and turn >= min_fork_turn
                        and len(b_hpush) >= 12
                        and hes_bits >= hes_fork_thresh
                        and (t_step - last_fork_step) >= 36
                    ):
                        d_fork_l50 = B.unit(np.stack(b_hpush[-12:], axis=0).mean(axis=0, dtype=np.float64) - self.mu_push)
                        d_fork = (
                            B.unit(np.stack(b_hread[-12:], axis=0).mean(axis=0, dtype=np.float64) - self.mu_read)
                            if is_chrono
                            else d_fork_l50
                        )
                        q_hit = bridge.query_bragg_resonance(
                            d_fork, current_breath=turn, min_gap=min_fork_gap, **({"prefer_landmarks": False} if is_chrono else {})
                        )
                        matched_b = int(q_hit["matched_breath"]) if (q_hit["active"] and q_hit["matched_breath"] is not None) else None
                        already_rec_n = _rec_counts_by_breath(kv_tracker).get(matched_b, 0) if matched_b is not None else 99
                        explicit_keep_b1 = any(
                            int(lm.turn) == 1 and bool(lm.explicit_keep) for lm in getattr(bridge, "landmarks", [])
                        )
                        eligible_target = (
                            matched_b is not None and turn - matched_b >= min_fork_gap
                            and (not is_chrono or (already_rec_n == 0 and (matched_b >= 2 or explicit_keep_b1)))
                        )
                        min_res_req = 0.085 if is_chrono else 0.045
                        if eligible_target and float(q_hit["resonance"]) >= min_res_req:
                            assert matched_b is not None
                            rec_ev = _rebrighten_exact(
                                kv_tracker, cache, matched_b, 0.92 if is_chrono else 0.98
                            )
                            if rec_ev.get("reconsolidated"):
                                last_fork_step = t_step
                                s["last_auto_recon_turn"] = turn
                                ev_full = {
                                    **rec_ev,
                                    "token_step": t_step + 1,
                                    "trigger": "hesitation_bragg_fork",
                                    "resonance": q_hit["resonance"],
                                    "crystal_fidelity": q_hit["crystal_fidelity"],
                                    "matched_snippet": q_hit.get("matched_snippet"),
                                }
                                reconsolidations.append(ev_full)
                                q_dir = np.asarray(q_hit.get("direction") or [], dtype=np.float64)
                                if not use_lmhead:
                                    if is_chrono and q_dir.size == len(self.mu_read) and np.any(q_dir):
                                        box["vec_read"] = mx.array(B.unit(q_dir).astype(np.float32))
                                        sensory_impulse_age = 0
                                    current_base_strength = float(np.clip(0.80 * self.a.cap * c_gain_live, 0.0, self.a.cap * c_gain_live))
                                    v_fk_mx, _ = _chrono_l50_secondwind_mx(q_dir, d_fork_l50, current_base_strength)
                                    if v_fk_mx is not None and current_base_strength > 0.0:
                                        box["vec"] = v_fk_mx
                                        box["push_fraction"] = current_base_strength
                                        gesture_impulse_age = 0

                    # Brackets are ordinary prose unless the command experiment is enabled.
                    if gestures_enabled and "]" in piece:
                        recent_str = "".join(b_pieces[-8:])
                        m_g = TORUS_INLINE_GESTURE_RE.search(recent_str)
                        if m_g:
                            g_name = m_g.group(1).lower()
                            if g_name == "keep":
                                keep_this_breath = True
                            d_live_l50 = B.unit(np.stack(b_hpush[-16:], axis=0).mean(axis=0, dtype=np.float64) - self.mu_push)
                            d_live = (
                                B.unit(np.stack(b_hread[-16:], axis=0).mean(axis=0, dtype=np.float64) - self.mu_read)
                                if is_chrono
                                else d_live_l50
                            )
                            g_out = bridge.execute_inline_gesture(g_name, live_direction=d_live, current_breath=turn)
                            c_gain_after = bridge.coupling_gain_scale() if hasattr(bridge, "coupling_gain_scale") else 1.0
                            if is_chrono and applied and not use_lmhead:
                                if c_gain_after <= 0.0:
                                    box["vec_read"] = None
                                    s["current_read_vec_mx"] = None
                                elif g_out.get("direction"):
                                    d_g_l24 = B.unit(np.asarray(g_out["direction"], dtype=np.float64))
                                    if np.any(d_g_l24):
                                        box["vec_read"] = mx.array(d_g_l24.astype(np.float32))
                                        s["current_read_vec_mx"] = box["vec_read"]
                                        if g_name in ("recall", "shift", "listen"):
                                            sensory_impulse_age = 0
                            if g_name == "recall" and applied and g_out.get("matched_breath") is not None:
                                rec_ev = _rebrighten_exact(
                                    kv_tracker, cache, int(g_out["matched_breath"]), 1.0
                                )
                                if rec_ev.get("reconsolidated"):
                                    ev_full = {
                                        **rec_ev,
                                        "token_step": t_step + 1,
                                        "trigger": "inline_recall_gesture",
                                        "resonance": g_out.get("resonance", 0.0),
                                        "crystal_fidelity": g_out.get("crystal_fidelity"),
                                        "matched_snippet": g_out.get("matched_snippet"),
                                    }
                                    reconsolidations.append(ev_full)
                            g_dir = np.asarray(g_out.get("direction") or [], dtype=np.float64)
                            g_orth = 90.0
                            if applied and c_gain_after <= 0.0:
                                current_base_strength = 0.0
                                box["vec"] = None
                            elif applied and (not use_lmhead) and np.any(g_dir):
                                current_base_strength = float(
                                    np.clip(g_out.get("strength", 0.85 * self.a.cap * c_gain_after), 0.0, self.a.cap * c_gain_after)
                                )
                                v_g_mx, g_orth = _chrono_l50_secondwind_mx(g_dir, d_live_l50, current_base_strength)
                                if v_g_mx is not None and current_base_strength > 0.0:
                                    box["vec"] = v_g_mx
                                    box["push_fraction"] = current_base_strength
                                    gesture_impulse_age = 0
                            b_gestures.append({
                                "token_step": t_step + 1,
                                "gesture": g_name,
                                "orth_deg": g_orth,
                                "matched_breath": g_out.get("matched_breath"),
                            })
                            if g_name == "rest" and (allow_brief or t_step >= 16):
                                boundary = "rest_gesture"
                                inline_rest = True
                                ended_by_eos = True
                                cooling_steps = 2
                                rest_receipt = g_out.get("rest")
                                if (
                                    rest_receipt
                                    and rest_receipt.get("woke_memory_turn") is not None
                                    and applied
                                ):
                                    w_turn = int(rest_receipt["woke_memory_turn"])
                                    rec_ev = _rebrighten_exact(kv_tracker, cache, w_turn, 0.95)
                                    if rec_ev.get("reconsolidated"):
                                        ev_full = {
                                            **rec_ev,
                                            "token_step": t_step + 1,
                                            "trigger": f"rest_{rest_receipt['wake_reason']}",
                                            "resonance": rest_receipt.get("wake_resonance", 0.0),
                                        }
                                        reconsolidations.append(ev_full)
                                box["scale"] = 0.0
                                box["amp_read"] = 0.0
                                model(y[None], cache=cache)
                                kv_pos += 1
                                break

                    if len(b_tokens) >= 18:
                        repeated_p = 0
                        for cyc_p in (2, 3, 4, 5, 6, 7, 8):
                            if (
                                len(b_tokens) >= 3 * cyc_p
                                and b_tokens[-cyc_p:] == b_tokens[-2 * cyc_p : -cyc_p] == b_tokens[-3 * cyc_p : -2 * cyc_p]
                            ):
                                repeated_p = cyc_p
                                break
                        if repeated_p > 0:
                            boundary = "repeat_trim"
                            n_prev = len(b_tokens)
                            n_keep = max(4, n_prev - 2 * repeated_p)
                            # Feed `y` isn't needed; trim `(n_prev - 1) - n_keep` already-cached stutter tokens,
                            # then feed `b_tokens[n_keep - 1]` if `n_keep == n_prev` else `b_tokens[:n_keep]` is already in cache!
                            n_in_cache_drop = max(0, (n_prev - 1) - n_keep)
                            if n_in_cache_drop > 0:
                                kv_pos = _trim_or_mute_kv_tail(cache, n_in_cache_drop, kv_pos)
                            b_tokens = b_tokens[:n_keep]
                            b_pieces = b_pieces[:n_keep]
                            b_hes = b_hes[:n_keep]
                            b_sur = b_sur[:n_keep]
                            b_hread = b_hread[:n_keep]
                            b_hpush = b_hpush[:n_keep]
                            ended_by_eos = True
                            cooling_steps = 3
                            break

                    # Faithful `torus_keepalive_31b.py` Pre-Closure Mid-Flight Second-Wind:
                    # zero injected `\n\n` tokens — `y` remains unfed until the next breath's t_step=0
                    # runs its forward pass WITH the fresh 90-deg orthogonal Layer-50 Second-Wind vector!
                    at_pause = bool(KA.SENTENCE_PAUSE_RE.search(piece))
                    if (t_step + 1) >= TORUS_MIN_SECONDWIND_TOKENS and (
                        p_eos >= TORUS_EOS_CLIFF or (at_pause and p_eos >= TORUS_EOS_CLIFF * 0.65)
                    ):
                        boundary = "stop_probability"
                        ended_by_eos = False
                        break
                    if (t_step + 1) >= max(90, breath_budget - 20) and at_pause:
                        ended_by_eos = False
                        boundary = "sentence_pause"
                        break

                raw_decoded = tok.decode(b_tokens).strip()
                hes_chk = float(np.mean(b_hes)) if b_hes else None
                poisoned_turn, reason = is_torus_breath_poisoned(
                    raw_decoded, recent_clean_texts_only, hes_chk, allow_brief=allow_brief, model_only=continuous_flow
                )
                attempts.append({
                    "boundary": boundary, "tokens": len(b_tokens), "screen": reason,
                    **(output_counts(identifier_queries, lm_bragg_hits) if use_lmhead else {}),
                    "stop_mask_steps": stop_mask_steps, "bracket_mask_steps": bracket_mask_steps,
                    "stop_penalty_steps": stop_penalty_steps,
                })
                if not poisoned_turn:
                    kv_tracker.protected_positions.update(new_protected)
                    break

                if continuous_flow:
                    _prefill_window(prefix, True)
                    if attempt_idx == 2:
                        raise RuntimeError("No usable model output after protocol retries")
                    continue

                # 3-Tier Self-Healing Quarantine: physically reverse ring supercurrent winding (`execute_inline_gesture("reverse")`)
                ref_q_dir = s["dirs"][-1] if s["dirs"] else None
                bridge.execute_inline_gesture("reverse", live_direction=ref_q_dir, current_breath=max(1, turn - 1))
                rest_q = bridge.sovereign_rest_until_crest(
                    current_breath=max(1, turn - 1),
                    min_ticks=200,
                    max_ticks=440,
                )
                rest_receipt = rest_q
                if s.get("init_prompt_ids"):
                    box["scale"] = 0.0
                    box["amp_read"] = 0.0
                    seed_slice = recent_clean_list[-1:] if attempt_idx == 0 else []
                    ref_lm_q = s["dirs"][-1] if s["dirs"] else None
                    lm_q = bridge.active_landmark_entries(query_direction=ref_lm_q) if is_chrono else None
                    _seed_fresh_torus_kv(
                        list(s["init_prompt_ids"]),
                        seed_slice,
                        landmark_entries=lm_q,
                        attenuate_opening_prompt=(is_chrono and turn >= 2),
                    )
                if applied and not use_lmhead:
                    c_gain_q = bridge.coupling_gain_scale() if hasattr(bridge, "coupling_gain_scale") else 1.0
                    ref_d = s["dirs"][-1] if s["dirs"] else bridge._ambient_shimmer_direction()
                    pq_d = s["dirs"][-2] if len(s["dirs"]) >= 2 else None
                    comp_q = bridge.compose(query_direction=ref_d, prev_query_direction=pq_d, current_breath=turn, min_gap=2)
                    active_turn_composed = comp_q
                    rq = np.asarray(comp_q.get("direction") or [], dtype=np.float64)
                    current_base_strength = float(np.clip(0.92 * self.a.cap * c_gain_q, 0.0, self.a.cap * c_gain_q)) if np.any(rq) else 0.0
                    ref_l50_q = s.get("last_closing_l50") if is_chrono else ref_d
                    v_q_mx, _ = _chrono_l50_secondwind_mx(rq, ref_l50_q, current_base_strength)
                    if v_q_mx is not None and current_base_strength > 0.0:
                        box["vec"] = v_q_mx
                        box["push_fraction"] = current_base_strength
                if attempt_idx == 2:
                    cleaned_fallback = raw_decoded if allow_brief else TORUS_SIGNOFF_RE.sub("", raw_decoded).strip()
                    if cleaned_fallback:
                        raw_decoded = cleaned_fallback
                    # Note: `_seed_fresh_torus_kv` above already reset `s["mlx_cache"]` and `s["kv_pos"]`
                    # cleanly (`attempt_idx == 2` re-seeded `seed_slice = []`), so `cache.offset == s["kv_pos"]`!

            cache = s["mlx_cache"]
            kv_tracker = s["kv_tracker"]
            if continuous_flow:
                if kv_pos != len(prefix) + len(b_tokens) - int(not ended_by_eos):
                    raise RuntimeError("Continuous token window drifted from attention cache")
                window.accept(b_tokens)
                if learn:
                    # From here on an exception can leave H6 or the journal
                    # partly advanced. Require a fresh reset if that happens.
                    s["learned_committing"] = True
                    s["learned_history"] = history.accept(
                        learned_rows, ended=ended_by_eos, token_count=len(b_tokens))
                    if mover is not None:
                        if ended_by_eos:
                            mover.observe(s["learned_history"].completed[-1])
                        s["prime_state"] = mover
                    source_receipt = sources.written(body["learned_attempt"], b_tokens,
                                                     self.lmhead_rt.content_mask_np)
                    s["learned_sources"] = sources
                s["token_window"] = window
                s["window_rolls"] = window.rolls
                s["kv_pos"] = kv_pos
                s["last_ended_by_eos"] = ended_by_eos
                s["y"] = y
            elif not poisoned_turn:
                # Decay OLDER spans first so the brand-new breath starts Turn `t + 1` at crisp `1.00` weight!
                if kv_tracker.spans:
                    kv_tracker.step_decay(mx, cache, self.env.kinds, kv_pos=kv_pos, cooling_steps=cooling_steps)
                kv_tracker.register_span(
                    breath_id=turn,
                    s_lo=int(s["last_span_end"]),
                    s_hi=kv_pos,
                    keep_intact=keep_this_breath,
                )
                s["last_span_end"] = kv_pos
                if is_chrono and s.get("init_prompt_ids") and len(s["init_prompt_ids"]) > 10:
                    c_lo_p, c_hi_p = s.get("init_content_span", (4, len(s["init_prompt_ids"]) - 5))
                    lo_p = max(0, int(c_lo_p))
                    hi_p = max(lo_p, min(int(c_hi_p), len(s["init_prompt_ids"])))
                    if hi_p > lo_p:
                        prev_pw = float(s.get("opening_prompt_kv_weight", 1.0))
                        jost_pw = float(np.clip((1.0 + float(turn) / 1.8) ** (-0.62), 0.22, 1.0))
                        if ended_by_eos:
                            # Before opening a fresh `<start_of_turn>model` turn after EOS, soften Turn 1's
                            # opening prompt prose to `<= 0.36` so the new turn continues its OWN thoughts
                            # rather than re-answering the initial invitation!
                            jost_pw = min(jost_pw, 0.36)
                        target_pw = min(prev_pw, jost_pw)
                        if abs(target_pw - prev_pw) > 1e-3 and prev_pw > 1e-4:
                            _attenuate_kv_range(cache, lo_p, hi_p, target_pw / prev_pw)
                            s["opening_prompt_kv_weight"] = target_pw
                if ended_by_eos:
                    # Soften the concluding wrap-up cadence tail (`last ~24` tokens before `<end_of_turn>`) to `0.58`
                    # so opening a fresh `<start_of_turn>model` breath doesn't inherit an immediate "essay finished!" cliff!
                    span_lo_now = int(kv_tracker.spans[-1].s_lo) if kv_tracker.spans else kv_pos
                    span_len_now = max(0, kv_pos - span_lo_now)
                    if not continuous_flow and is_chrono and span_len_now >= 10:
                        tail_n = min(28, max(8, span_len_now // 2))
                        _attenuate_kv_range(cache, max(span_lo_now, kv_pos - tail_n), kv_pos, 0.58)
                    kv_pos = _next_model_turn(kv_pos)
                else:
                    s["y"] = y
                s["kv_pos"] = kv_pos
                s["last_ended_by_eos"] = ended_by_eos
                s["last_already_rested"] = inline_rest if allow_brief else rest_receipt is not None
                mx.eval([c.state for c in cache])
            else:
                kv_pos = int(s["kv_pos"])

            reply_text = sanitize_swift_codec_text(raw_decoded)
            hes_final = float(np.mean(b_hes)) if b_hes else None
            if not continuous_flow and not poisoned_turn and is_clean_seed_candidate(reply_text, ended_by_eos, hes_final):
                s.setdefault("turn_texts", {})[turn] = reply_text
                s.setdefault("turn_ended", {})[turn] = ended_by_eos
            if not continuous_flow:
                s.setdefault("recent_accepted_texts", []).append(reply_text)
                if len(s["recent_accepted_texts"]) > 6:
                    s["recent_accepted_texts"] = s["recent_accepted_texts"][-6:]

            arr_hp = np.stack(b_hpush, axis=0) if b_hpush else np.zeros((1, len(self.mu_push)), dtype=np.float32)
            arr_hr = np.stack(b_hread, axis=0) if b_hread else np.zeros((1, len(self.mu_read)), dtype=np.float32)
            d_push_l50 = B.unit(arr_hp.mean(axis=0, dtype=np.float64) - self.mu_push)
            d_closing = B.unit(arr_hp[-20:].mean(axis=0, dtype=np.float64) - self.mu_push)
            s["last_closing_l50"] = d_closing
            d_push = B.unit(arr_hr.mean(axis=0, dtype=np.float64) - self.mu_read) if is_chrono else d_push_l50

            closeness = None
            closest_older_turn = None
            if len(s["dirs"]) >= 2:
                sims = [(idx + 1, float(d_push @ prev_d)) for idx, prev_d in enumerate(s["dirs"][:-1])]
                closest_older_turn, closeness = max(sims, key=lambda pair: pair[1])

            prev_abs = s["dirs"][-1] if len(s["dirs"]) >= 1 else None
            absorb_receipt: dict | None = None
            if not poisoned_turn:
                if use_lmhead:
                    if continuous_flow:
                        for key_state, value, weight in pending_writes:
                            write = full_crystal.write_episodic_h6(key_state, value, gain=weight)
                            lm_flashes.append(write["flash"])
                        memory_flow["transition_writes"] = len(pending_writes)
                    s["h_final_ring"] = list(attempt_h_ring[-3:])
                    s["subject_window"] = None if ended_by_eos else subject
                    if keep_this_breath and lm_rt is not None and full_crystal is not None:
                        writes = lm_rt.etch_bold_identifiers_h6(full_crystal, reply_text, max_spans=4)
                        memory_flow.update(reply_candidates=len(eligible_bold_spans(reply_text)),
                                           reply_writes=writes)
                if is_chrono:
                    absorb_receipt = bridge.absorb(
                        turn,
                        d_push,
                        prev_direction=prev_abs,
                        etch_multiplier=1.45 if keep_this_breath else 1.0,
                        prose_text=reply_text,
                        explicit_keep=keep_this_breath,
                    )
                else:
                    bridge.absorb(turn, d_push, prev_direction=prev_abs, etch_multiplier=1.6 if keep_this_breath else 1.0)
            if is_chrono:
                trace_18 = KA.build_sensory_trace(arr_hr, b_hes, b_sur, self.mu_read, self.read_pcs, self.read_pc_sd)
            else:
                trace_18 = KA.build_sensory_trace(arr_hp, b_hes, b_sur, self.mu_push, self.push_pcs, self.push_pc_sd)
            ticks_now = max(97, len(b_tokens))
            if ticks_now % 20 == 0:
                ticks_now += 7
            if continuous_flow and is_chrono and getattr(bridge, "daemon_running", False):
                bridge.observe_sensory(trace_18)
            else:
                bridge.advance(trace_18, ticks=ticks_now)
            s["tick_end"] = getattr(bridge, "wall_ticks", None)

            short_eos_now = bool(not poisoned_turn and ended_by_eos and len(b_tokens) < 60)
            s["last_short_eos"] = short_eos_now
            s["consecutive_short_eos"] = (int(s.get("consecutive_short_eos", 0)) + 1) if short_eos_now else 0

            # Proactive rolling multi-hour KV horizon (`1,650` tokens, comfortably below Gemma-4's
            # empirical `2,106..2,123`-token single-response RLHF essay-completion cliff!) OR automatic
            # recovery from `>= 2` consecutive `< 60`-token post-EOS epilogues so stacked `<end_of_turn>`
            # boundaries never lock an overnight session into 30-token postscripts while `H_1`/`H_6` persist!
            repeated_short = not allow_brief and int(s["consecutive_short_eos"]) >= 2
            if not continuous_flow and (int(s["kv_pos"]) >= MAX_CONTINUOUS_KV_TOKENS or repeated_short) and s.get("init_prompt_ids"):
                s["consecutive_short_eos"] = 0
                recent_clean_roll = [
                    (t_k, txt_v, s.get("turn_ended", {}).get(t_k, False))
                    for t_k, txt_v in sorted((s.get("turn_texts") or {}).items())
                    if txt_v
                ][-1:]
                lm_roll = bridge.active_landmark_entries(query_direction=d_push) if is_chrono else None
                s["window_rolls"] = int(s.get("window_rolls", 0)) + 1
                box["scale"] = 0.0
                box["amp_read"] = 0.0
                _seed_fresh_torus_kv(
                    list(s["init_prompt_ids"]),
                    recent_clean_roll,
                    landmark_entries=lm_roll,
                    attenuate_opening_prompt=is_chrono,
                )
                kv_pos = int(s["kv_pos"])

            # Record the physical composition (`active_turn_composed`) that was ACTUALLY active on Turn `turn`
            # BEFORE composing next turn's (`turn + 1`) vectors, and clear per-turn `last_reconsolidation` / `last_rest`
            # so a recall on Turn 3 never repeats as phantom telemetry on Turns 4..180!
            turn_sensory_meta = dict(s.get("last_chrono_sensory_meta") or {}) if is_chrono else None
            eos_boost_next = 1.28 if not continuous_flow and ended_by_eos else 1.0
            composed_next, v_next_mx, v_next_r, next_strength, orth_next = _compose_active_turn(
                d_push, prev_abs, turn + 1, d_closing, kv_tracker, post_eos_boost=eos_boost_next
            )
            s["current_l50_orth_deg"] = orth_next
            if v_next_mx is not None and next_strength > 0.0:
                s["current_base_strength"] = next_strength
                s["current_vec_mx"] = v_next_mx
            else:
                s["current_base_strength"] = 0.0
                s["current_vec_mx"] = None
            if is_chrono and applied:
                s["current_read_vec_mx"] = v_next_r
                s["last_chrono_sensory_meta"] = (composed_next.get("underneath") or {})

            b_lock = getattr(bridge, "lock", None)
            if b_lock is not None:
                with b_lock:
                    bridge.last_reconsolidation = reconsolidations[-1] if reconsolidations else None
                    bridge.last_rest_receipt = rest_receipt
                    bridge.last_telemetry["last_reconsolidation"] = bridge.last_reconsolidation
                    bridge.last_telemetry["last_rest"] = rest_receipt
                    fills = np.asarray(bridge.last_fills_6).copy()
                    tel_snap = dict(bridge.last_telemetry)
            else:
                bridge.last_reconsolidation = reconsolidations[-1] if reconsolidations else None
                bridge.last_rest_receipt = rest_receipt
                fills = bridge.last_fills_6
                tel_snap = dict(bridge.last_telemetry)

            mean_lm_flash = round(float(np.mean(lm_flashes)), 4) if lm_flashes else None
            applied_now = bool(applied and turn >= 2 and (use_lmhead or current_base_strength > 0.0))
            eff_lm_strength = float(min(self.a.cap, max(0.04, float(lm_pre.get("habit_amp", 0.0)) * 0.32))) if use_lmhead else current_base_strength
            strength_now = float(eff_lm_strength if applied_now else 0.0)
            if continuous_flow:
                applied_now = output_used
                strength_now = 0.0  # Legacy strength is a layer coefficient, not a probability.
                if use_lmhead:
                    memory_flow.update(read_steps=len(moves), leader_changes=leader_changes)
                    memory_flow.update(draw_evidence.summary(len(moves)))
                    if learn:
                        memory_flow["learned_steps"] = learned_steps
                        memory_flow.update({"learned_" + k: v for k, v in learned_evidence.summary(len(moves)).items()})
                        if ordinary_head is not None:
                            memory_flow.update({"prime_" + k: v for k, v in prime_evidence.summary(len(moves)).items()})
                    if moves:
                        memory_flow["peak_shift_ppm"] = min(1_000_000, round(max(moves) * 1_000_000))
            rep_comp = active_turn_composed if (applied_now and active_turn_composed is not None) else {
                "sources": {},
                "fillsPct": np.round(fills[:, -1], 2).tolist() if fills is not None and fills.size else [],
                "bragg": {
                    "active": False,
                    "top_turn": None,
                    "gap_turns": None,
                    "resonance": 0.0,
                    "share": 0.0,
                    "crystal_fidelity": None,
                },
            }
            sources_rounded = {str(k): round(v, 4) for k, v in (rep_comp.get("sources") or {}).items()}
            bragg_info = rep_comp.get("bragg")
            geom_info = {
                **tel_snap,
                "continuous_kv_tokens": kv_pos,
                "window_rolls": int(s.get("window_rolls", 0)),
                "custom_note_injected": custom_note_injected,
                "inline_gestures": [g["gesture"] for g in b_gestures],
                "last_rest": rest_receipt,
                "last_reconsolidation": reconsolidations[-1] if reconsolidations else None,
                "total_reconsolidations": len(kv_tracker.reconsolidation_ledger),
                "crystallized_landmark": (absorb_receipt or {}).get("landmark_snippet") if absorb_receipt else None,
                "sensory_cortex_meta": turn_sensory_meta,
            }

            if mean_lm_flash is not None:
                geom_info["last_novelty_flash"] = mean_lm_flash

            hes_mean = round(float(np.mean(b_hes)), 4) if b_hes else None
            sur_mean = round(float(np.mean(b_sur)), 4) if b_sur else None

            if use_lmhead and full_crystal is not None:
                # Counts for the returned attempt. Writes are cumulative and
                # can include activity from attempts rejected before this one.
                memory_flow.update(output_counts(identifier_queries, lm_bragg_hits))
                memory_flow.update(after=int(full_crystal.episodes_written),
                                   habit_after=int(full_crystal.habit_writes),
                                   habit_restored=int(s.get("habit_restored", 0)))
            if memory_flow.get("learned_draw_checks"):
                # Only in the private trace. Decode an actual short lead-in
                # when reading a changed draw, without re-tokenizing prose,
                # exposing a human note, or implying a counterfactual ending.
                for item in learned_evidence.examples:
                    at = item["step"]
                    item["lead_ids"] = b_tokens[max(0, at - 14):at]
            underneath_full = {
                **underneath_before,
                "after_response": {
                    "tokens": len(b_tokens),
                    "reply_accepted": not poisoned_turn,
                    "allow_brief_turns": allow_brief,
                    "model_only_start": continuous_flow and not invited,
                    **({"one_invitation": 1} if invited else {}),
                    **({"open_page": 1} if invited and s["open_page"] else {}),
                    **mode_receipt,
                    "gestures_enabled": gestures_enabled,
                    "memory": memory_flow,
                    "attempts": attempts,
                    "ended_by_eos": bool(ended_by_eos),
                    "second_wind_surges": int(mid_surges_count),
                    "hesitation_bits": hes_mean,
                    "surprise_bits": sur_mean,
                    "novelty_flash_produced": (
                        mean_lm_flash
                        if mean_lm_flash is not None
                        else ((absorb_receipt or {}).get("flash_energy") if absorb_receipt else None)
                    ),
                    "kerr_gate_produced": (absorb_receipt or {}).get("w_kerr") if absorb_receipt else None,
                    "crystallized_landmark": (absorb_receipt or {}).get("landmark_snippet") if absorb_receipt else None,
                    "closeness_to_older": None if closeness is None else round(closeness, 4),
                    "closest_older_turn": closest_older_turn,
                    "lmhead_pivots": lm_pivots if use_lmhead else [],
                    **({"changed_draws": draw_evidence.examples} if memory_flow.get("draw_checks") else {}),
                    **({"learned_changed_draws": learned_evidence.examples} if memory_flow.get("learned_draw_checks") else {}),
                    **({"learned_sources": source_receipt} if learn else {}),
                    **({"prime_page_gains": mover.gains} if mover is not None else {}),
                    **({"prime_changed_draws": prime_evidence.examples} if memory_flow.get("prime_draw_checks") else {}),
                    "lmhead_bragg_hits": lm_bragg_hits if use_lmhead else [],
                },
            }

            s["dirs"].append(d_push)
            s["etch_mults"].append(1.6 if keep_this_breath else 1.0)
            s["strengths"].append(strength_now)
            s["fills"] = fills
            s["latest_sources"] = sources_rounded
            s["latest_bragg"] = bragg_info
            s["latest_geometry"] = geom_info
            s["latest_action"] = None

            turn_summary = {
                **_reply_receipt(reply_text, self.a.name, seed),
                **_intervention(output_used, peak_push, peak_read),
                "turn": turn,
                "applied": applied_now,
                "tokens": len(b_tokens),
                "ended": ended_by_eos,
                "engine": self.a.engine,
                "world_mode": "off",
                "world_actions": False,
                "strength": round(strength_now, 5),
                "amplitude": round(strength_now / max(self.a.cap, 1e-9), 5),
                "sources": sources_rounded,
                "fills_at_compose": [round(v, 2) for v in (rep_comp.get("fillsPct") or [])],
                "closeness_to_older": None if closeness is None else round(closeness, 4),
                "closest_older_turn": closest_older_turn,
                "hesitation_mean": hes_mean,
                "surprise_mean": sur_mean,
                "bragg": bragg_info,
                "underneath": underneath_full,
                "geometry": geom_info,
                "action": None,
            }
            s["per_turn"].append(_status_turn(turn_summary))

            elapsed = round(time.time() - t0, 1)
            with s["file"].open("a", encoding="utf-8") as f:
                f.write(json.dumps({
                    **turn_summary,
                    "model": self.a.model,
                    "push_layer": self.push_layer,
                    "read_layer": self.read_layer,
                    "kv_pos_end": kv_pos,
                    "reconsolidations": reconsolidations,
                    "sovereign_rest": rest_receipt,
                    "fills_every_fifth": np.round(fills[:, ::max(1, fills.shape[1] // 31)], 2).tolist(),
                    "text": reply_text,
                    "kept_text": reply_text,
                    "seconds": elapsed,
                }, ensure_ascii=False) + "\n")

            reply = {
                **mode_receipt,
                "model": body.get("model"),
                "created_at": now(),
                "message": {"role": "assistant", "content": reply_text},
                "done": True,
                "done_reason": ("scope_turn_limit" if invited and not ended_by_eos
                                else "length" if len(b_tokens) >= max_tokens else "stop"),
                "eval_count": len(b_tokens),
                "prompt_eval_count": len(prefix) if continuous_flow else kv_pos,
                "total_duration": int((time.time() - t0) * 1e9),
            }
            if not continuous_flow:
                s["cache"][key] = reply
                s.setdefault("cache_time", {})[key] = time.time()

            recon_tag = f" | recon->#{reconsolidations[-1]['breath']}" if reconsolidations else ""
            rest_tag = f" | rest={rest_receipt['rest_ticks']}t" if rest_receipt else ""
            chrono_tag = (
                f" | tau={geom_info.get('proper_time_sec', 0):.0f}s flash={geom_info.get('last_novelty_flash', 0):.2f} "
                f"lm={geom_info.get('kerr_landmarks_count', 0)} slp={geom_info.get('sleep_consolidations', 0)} "
                f"par={geom_info.get('last_parallax_rad', 0):.2f}r"
                if is_chrono
                else ""
            )
            note_tag = " | HUMAN_NOTE" if custom_note_injected else ""
            print(
                f"{time.strftime('%H:%M:%S')} {s['name']} [{self.a.engine}] turn {turn:3d} | "
                f"W={geom_info['winding_w']:+d} R={geom_info['kuramoto_r']:.2f} J={geom_info['j_theta']:+.4f} "
                f"kv={kv_pos}{chrono_tag}{rest_tag}{recon_tag}{note_tag} | {len(b_tokens)} tok {elapsed:.0f}s",
                flush=True,
            )
            return reply
        finally:
            if is_chrono:
                bridge.actively_generating = False
            NM.TAPS.clear()
            NM.HIDE["sliding"] = NM.HIDE["global"] = None
            self.writing_turn = None
            self._snapshot = self._build_status(self.session)

    def _chat_locked(self, body: dict) -> dict:
        NM, msgs = self.NM, body.get("messages") or []
        user = next((m.get("content", "") for m in reversed(msgs) if m.get("role") == "user"), "")
        system_msg = next((m.get("content", "") for m in msgs if m.get("role") == "system"), None)
        opts = body.get("options") or {}
        max_tokens = int(opts.get("num_predict", 1024))
        temperature = float(opts.get("temperature", 0.7))
        seed = int(opts.get("seed", 0)) % 2**31
        key = hashlib.sha256(
            json.dumps([msgs, max_tokens, temperature, seed, self.world_mode], sort_keys=True).encode()
        ).hexdigest()

        has_earlier = "Earlier you wrote:" in user
        if self.session is None or (not has_earlier and self.session.get("saw_earlier_heading", False)):
            if self.session is None or key not in self.session["cache"]:
                self.new_session()
        s = self.session
        assert s is not None
        if has_earlier:
            s["saw_earlier_heading"] = True
        if key in s["cache"] and (time.time() - s.get("cache_time", {}).get(key, 0.0)) < 0.6:
            return s["cache"][key]

        bridge, turn = s["bridge"], len(s["dirs"]) + 1
        effective_seed = (seed + 104_729 * (turn - 1)) % 2**31 if (turn >= 2 and not has_earlier) else seed
        self.writing_turn = turn
        self._snapshot = self._build_status(s)

        try:
            if turn >= 3:
                if self.a.engine == "cube3d":
                    prev_abs = s["dirs"][turn - 4] if turn >= 4 else None
                    em = s["etch_mults"][turn - 3] if len(s["etch_mults"]) >= (turn - 2) else 1.0
                    bridge.absorb(turn - 2, s["dirs"][turn - 3], prev_direction=prev_abs, etch_multiplier=em)
                else:
                    bridge.absorb(turn - 2, s["dirs"][turn - 3])

            if self.a.engine == "cube3d":
                q_dir = s["dirs"][-1] if len(s["dirs"]) >= 1 else None
                pq_dir = s["dirs"][-2] if len(s["dirs"]) >= 2 else None
                composed = bridge.compose(query_direction=q_dir, prev_query_direction=pq_dir)
            else:
                composed = bridge.compose()

            push = B.vector(composed, self.nu)
            applied = push is not None and self.a.source == "own"
            t0 = time.time()

            # Append 3-D wave-room card ("on" or "qualitative"), unmarked -3..+3 dial ("blind"), or nothing ("off")
            render_msgs = [{"role": m["role"], "content": m["content"]} for m in msgs]
            world_block = None
            if self.world_mode in ("on", "qualitative", "blind") and self.a.engine == "cube3d":
                if self.world_mode == "blind":
                    world_block = WP.format_blind_dial_block(bridge)
                elif self.world_mode == "qualitative":
                    world_block = WP.format_qualitative_world_block(bridge, bridge.last_action_receipt)
                else:
                    world_block = WP.format_world_block(bridge, bridge.last_action_receipt)
                for m_idx in range(len(render_msgs) - 1, -1, -1):
                    if render_msgs[m_idx]["role"] == "user":
                        render_msgs[m_idx]["content"] = f"{render_msgs[m_idx]['content'].rstrip()}\n\n{world_block}"
                        break

            ids = NM.render(self.env, render_msgs)
            result = NM.write(
                self.env,
                ids,
                max_tokens,
                effective_seed,
                lean=push.astype(np.float32) if applied else None,
                temperature=temperature,
                lean_layer=self.push_layer,
            )
            kept = NM.kept_text(result)
            clean_body = kept
            action_spec = {"kind": "disabled", "raw": None, "valid": True}
            if self.world_mode in ("on", "qualitative", "blind") and self.a.engine == "cube3d":
                is_blind = self.world_mode == "blind"
                # Parse from full text first in case trim() clipped an unpunctuated trailing ACT: line
                full_stripped = result["text"].strip()
                _, cand_spec = WP.parse_world_action(full_stripped, blind_only=is_blind)
                if cand_spec.get("raw") is not None:
                    clean_body_raw, action_spec = WP.parse_world_action(full_stripped, blind_only=is_blind)
                    clean_body = NM.trim(clean_body_raw) if not result["ended"] else clean_body_raw.strip()
                    kept = f"{clean_body}\n\nACT: {action_spec['raw']}".strip()
                else:
                    clean_body, action_spec = WP.parse_world_action(kept, blind_only=is_blind)

            read_target = clean_body if clean_body.strip() else kept
            body_ids = list(self.env.tokenizer.encode(read_target, add_special_tokens=False)) or list(result["ids"])
            layers_to_read = sorted({self.push_layer, self.read_layer})
            got = NM.read_ids(self.env, body_ids, layers_to_read)
            d_push = B.unit(got[self.push_layer].mean(axis=0) - self.mu_push)

            closeness = None
            closest_older_turn = None
            if len(s["dirs"]) >= 2:
                sims = [(idx + 1, float(d_push @ prev_d)) for idx, prev_d in enumerate(s["dirs"][:-1])]
                closest_older_turn, closeness = max(sims, key=lambda pair: pair[1])

            action_receipt = None
            etch_mult = 1.0
            if self.world_actions and self.a.engine == "cube3d":
                if action_spec.get("kind") == "etch":
                    etch_mult = 3.0
                elif action_spec.get("kind") == "quiet":
                    etch_mult = 0.0
                bridge.apply_world_action(action_spec, turn)

            trace = (
                NM.inputs(self.ground, result["states"], result["hesitation"], result["surprise"])
                if len(result["states"])
                else np.zeros((1, B.SENSORY_DIM))
            )
            fills = bridge.advance(trace)
            if self.world_actions and self.a.engine == "cube3d":
                action_receipt = bridge.last_action_receipt
            sources_rounded = {str(k): round(v, 4) for k, v in composed["sources"].items()}
            bragg_info = composed.get("bragg")
            geom_info = getattr(bridge, "last_telemetry", composed.get("geometry"))

            hes_list = result.get("hesitation") or []
            sur_list = result.get("surprise") or []
            hes_mean = round(float(np.mean(hes_list)), 4) if hes_list else None
            hes_max = round(float(np.max(hes_list)), 4) if hes_list else None
            sur_mean = round(float(np.mean(sur_list)), 4) if sur_list else None
            sur_max = round(float(np.max(sur_list)), 4) if sur_list else None

            s["dirs"].append(d_push)
            s["etch_mults"].append(etch_mult)
            s["strengths"].append(float(composed["strength"]) if applied else 0.0)
            s["fills"] = fills
            s["latest_sources"] = sources_rounded
            s["latest_bragg"] = bragg_info
            s["latest_geometry"] = geom_info
            s["latest_action"] = action_receipt

            raw_reply_text = result["text"].strip() if result["ended"] else (kept or result["text"].strip())
            reply_text = sanitize_swift_codec_text(raw_reply_text)
            turn_summary = {
                **_reply_receipt(reply_text, self.a.name, seed),
                **_intervention(False, float(composed["strength"]) if applied else 0.0, 0.0),
                "turn": turn,
                "applied": applied,
                "tokens": result["tokens"],
                "ended": result["ended"],
                "engine": self.a.engine,
                "world_mode": self.world_mode,
                "world_actions": self.world_actions,
                "strength": round(float(composed["strength"]), 5),
                "amplitude": round(float(composed["amplitude"]), 5),
                "sources": sources_rounded,
                "fills_at_compose": [round(v, 2) for v in composed["fillsPct"]],
                "closeness_to_older": None if closeness is None else round(closeness, 4),
                "closest_older_turn": closest_older_turn,
                "hesitation_mean": hes_mean,
                "surprise_mean": sur_mean,
                "bragg": bragg_info,
                "geometry": geom_info,
                "action": action_receipt,
            }
            s["per_turn"].append(_status_turn(turn_summary))

            elapsed = round(time.time() - t0, 1)
            with s["file"].open("a", encoding="utf-8") as f:
                f.write(json.dumps({
                    **turn_summary,
                    "model": self.a.model,
                    "push_layer": self.push_layer,
                    "read_layer": self.read_layer,
                    "prompt_sha256": key,
                    "has_system_prompt": bool(system_msg),
                    "prompt_tokens": len(ids),
                    "source": self.a.source,
                    "coupling": self.a.coupling,
                    "fills_every_fifth": np.round(fills[:, ::5], 2).tolist(),
                    "hesitation_max": hes_max,
                    "surprise_max": sur_max,
                    "world_prompt_block": world_block,
                    "text": result["text"].strip(),
                    "kept_text": kept,
                    "seconds": elapsed,
                }, ensure_ascii=False) + "\n")

            reply = {
                "model": body.get("model"),
                "created_at": now(),
                "message": {"role": "assistant", "content": reply_text},
                "done": True,
                "done_reason": "stop" if result["ended"] else "length",
                "eval_count": int(result["tokens"]),
                "prompt_eval_count": len(ids),
                "total_duration": int((time.time() - t0) * 1e9),
            }
            s["cache"][key] = reply
            s.setdefault("cache_time", {})[key] = time.time()

            bragg_tag = ""
            if bragg_info and bragg_info.get("active") and bragg_info.get("top_turn") is not None:
                bragg_tag = (
                    f" | bragg->#{bragg_info['top_turn']} (res {bragg_info['resonance']:.2f}, "
                    f"gap {bragg_info['gap_turns']})"
                )
            geom_tag = ""
            if geom_info:
                kr_val = geom_info.get("kuramoto_r")
                kr_str = f" R={kr_val:.2f}" if isinstance(kr_val, (int, float)) else ""
                geom_tag = f" | d3d={geom_info.get('planet_drift_step', 0.0):.2f}vx{kr_str}"
            act_tag = ""
            if action_receipt and action_receipt.get("kind") not in (None, "disabled", "implicit_none"):
                act_tag = f" | ACT:{action_receipt.get('kind')}"
            print(
                f"{time.strftime('%H:%M:%S')} {s['name']} [{self.a.engine}] turn {turn:3d} | "
                f"push {'on ' if applied else 'off'} {composed['strength']:.3f}{bragg_tag}{geom_tag}{act_tag} | "
                f"{result['tokens']} tok {elapsed:.0f}s",
                flush=True,
            )
            return reply
        finally:
            self.writing_turn = None
            with self.status_lock:
                self._snapshot = self._build_status(self.session)

    def status(self) -> dict:
        with self.status_lock:
            s_cur = self.session
            if s_cur is not None and self.a.engine == "chronotope3d":
                return self._build_status(s_cur)
            return dict(self._snapshot)


class WriterWork:
    """Admit a checked reset only when no request is queued or executing."""

    def __init__(self):
        self.queue = queue.Queue()
        self.lock = threading.Lock()
        self.pending = 0

    def submit(self, item, *, only_if_idle=False):
        with self.lock:
            if only_if_idle and self.pending:
                return False
            self.pending += 1
            self.queue.put(item)
            return True

    def complete(self, event):
        with self.lock:
            self.pending -= 1
            self.queue.task_done()
            event.set()


def serve(a: argparse.Namespace) -> None:
    writer = Writer(a)
    details = _infer_model_details(a.model)
    work = WriterWork()

    class Handler(BaseHTTPRequestHandler):
        def send(self, code: int, payload) -> None:
            data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json" if not isinstance(payload, bytes) else "text/plain")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/api/tags":
                self.send(200, {
                    "models": [{
                        "name": a.name,
                        "model": a.name,
                        "modified_at": now(),
                        "size": 0,
                        "digest": "",
                        "details": details,
                    }],
                })
            elif self.path == "/api/version":
                self.send(200, {"version": f"beneath-{a.engine}-0.2"})
            elif self.path == "/beneath/status":
                self.send(200, writer.status())
            elif self.path == "/":
                self.send(200, b"Ollama is running")
            else:
                self.send(404, {"error": "not found"})

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if self.path == "/beneath/config" and 0 < n <= 65536:
                cfg_body = json.loads(self.rfile.read(n))
                checked = cfg_body.get("only_if_idle") is True
                if (checked or cfg_body.get("model_only_start") or "one_invitation" in cfg_body
                        or "open_page" in cfg_body or "learned_memory" in cfg_body
                        or "prime_mover" in cfg_body):
                    if not _valid_opening_versions(cfg_body):
                        return self.send(409, {"error": "unsupported opening"})
                    if not (checked and cfg_body.get("reset_session") is True
                            and cfg_body.get("model_only_start") is True
                            and cfg_body.get("model_only_flow") == 1
                            and ("learned_memory" not in cfg_body or writer.supports_learned_memory())
                            and a.engine in CONTINUOUS_STREAM_ENGINES
                            and cfg_body.get("served_name") == a.name):
                        return self.send(409, {"error": "writer configuration changed"})
                    cfg_body = {"reset_session": True, "only_if_idle": True,
                                "one_invitation": cfg_body.get("one_invitation"),
                                "open_page": cfg_body.get("open_page"),
                                "learned_memory": cfg_body.get("learned_memory"),
                                "prime_mover": cfg_body.get("prime_mover")}
                elif cfg_body.get("reset_session"):
                    writer.abort_event.set()
                cfg_done = threading.Event()
                cfg_holder: dict = {}
                if not work.submit(({"__config__": cfg_body}, cfg_done, cfg_holder), only_if_idle=checked):
                    return self.send(409, {"error": "writer busy"})
                if not cfg_done.wait(timeout=3.0):
                    return self.send(504, {"error": "writer did not confirm configuration"})
                if "error" in cfg_holder:
                    return self.send(500, {"error": "writer configuration failed"})
                return self.send(200, cfg_holder["reply"])
            if self.path != "/api/chat" or n <= 0 or n > MAX_BODY:
                return self.send(404 if self.path != "/api/chat" else 400, {"error": "unsupported request"})
            body = json.loads(self.rfile.read(n))
            if "__config__" in body or body.get("model") != a.name or body.get("stream", True):
                return self.send(400, {"error": f"this writer serves model {a.name}, without streaming"})
            done_evt = threading.Event()
            holder: dict = {}
            work.submit((body, done_evt, holder))
            done_evt.wait()
            if "error" in holder:
                self.send(500, {"error": str(holder["error"])})
            else:
                self.send(200, holder["reply"])

        def log_message(self, *args):
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    http_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    http_thread.start()
    print(
        f"serving {a.name} ({a.model}, engine={a.engine}, world={writer.world_actions}, push_L{writer.push_layer}/read_L{writer.read_layer}) "
        f"on 127.0.0.1:{a.port} (source {a.source}, {a.coupling}, cap {a.cap})",
        flush=True,
    )
    try:
        while True:
            body, done_evt, holder = work.queue.get()
            try:
                if "__config__" in body:
                    cfg_body = body["__config__"]
                    with writer.chat_lock:
                        if "world" in cfg_body and writer.a.engine == "cube3d":
                            w_val = str(cfg_body["world"]).lower()
                            if w_val in ("off", "blind", "qualitative", "on"):
                                writer.world_mode = w_val
                                writer.world_actions = w_val != "off"
                        elif "world_actions" in cfg_body:
                            writer.world_mode = "on" if (bool(cfg_body["world_actions"]) and writer.a.engine == "cube3d") else "off"
                            writer.world_actions = writer.world_mode != "off"
                        if cfg_body.get("reset_session"):
                            writer.abort_event.clear()
                            writer._stop_active_daemon()
                            writer.session = None
                        with writer.status_lock:
                            writer._snapshot = writer._build_status(writer.session)
                    holder["reply"] = {"ok": True, "world_mode": writer.world_mode, "world_actions": writer.world_actions}
                    if cfg_body.get("only_if_idle"):
                        holder["reply"]["idle_reset"] = writer.session is None
                        holder["reply"]["model_only_flow"] = 1
                        if cfg_body.get("one_invitation") == 1:
                            holder["reply"]["one_invitation"] = 1
                        if cfg_body.get("open_page") == 1:
                            holder["reply"]["open_page"] = 1
                        if cfg_body.get("learned_memory") == 1:
                            holder["reply"]["learned_memory"] = 1
                        if cfg_body.get("prime_mover") == 1:
                            holder["reply"]["prime_mover"] = 1
                else:
                    writer.abort_event.clear()
                    # Execute MLX Metal generation strictly on the main thread where Stream(gpu) lives
                    holder["reply"] = writer.chat(body)
            except Exception as e:  # report, keep serving
                writer.abort_event.clear()
                print(f"error: {e!r}", flush=True)
                holder["error"] = e
            finally:
                work.complete(done_evt)
    except KeyboardInterrupt:
        writer._stop_active_daemon()
        httpd.shutdown()


def main() -> None:
    rec_model, rec_name = select_recommended_mlx_model()
    default_record = str(Path.home() / ".cache" / "reservoir-scope" / "records")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--centres", default=None, help="optional centres_25_34.npz; omit to use --ground's own layer/mu/nu")
    p.add_argument("--ground", default=None, help="optional ground.npz; when omitted or missing, auto-calibrates and caches native residual grounds on first launch")
    p.add_argument("--record", default=default_record, help="folder for each session's reservoir record")
    p.add_argument(
        "--engine",
        choices=("six", "cube3d", "torus3d", "chronotope3d"),
        default="chronotope3d",
        help="chronotope3d (50 Hz Persistent Wall-Clock 3-D Wave Chronotope), torus3d (V1.1 toroidal supercurrent), cube3d (19^3 Bragg + 3-D planets), or six (1-D vessels)",
    )
    p.add_argument("--world", choices=("off", "blind", "qualitative", "on"), default="off", help="off (pure sub-verbal), blind (unmarked -3..+3 dial), qualitative (de-numerized 3-D room card), or on (full decimal 3-D room card)")
    p.add_argument("--torus-gestures", action="store_true", help="continuous writer: offer and execute inline commands only for prompted runs")
    p.add_argument("--breath-tokens", type=int, default=190, help="when --engine torus3d, target tokens per streamed breath entry")
    p.add_argument("--allow-brief-turns", action="store_true",
                   help="continuous writer experiment: admit short replies, early gestures and natural endings")
    p.add_argument("--resume-session", default=None, help="append to a saved writer log with approximate reservoir restoration, without original token cache")
    p.add_argument("--model", default=rec_model, help="MLX HuggingFace model repo or local path (auto-selected by Mac unified RAM)")
    p.add_argument("--name", default=None, help="Ollama-compatible model tag served to Reservoir Scope (auto-matched to --model when omitted)")
    p.add_argument("--push-layer", type=int, default=None, help="override hidden layer where push is injected")
    p.add_argument("--read-layer", type=int, default=None, help="override hidden layer read for grounding/trace")
    p.add_argument("--port", type=int, default=11435)
    p.add_argument("--source", choices=("own", "none"), default="own")
    p.add_argument("--coupling", choices=(B.COUPLED, B.ISOLATED), default=B.COUPLED)
    p.add_argument("--cap", type=float, default=0.18)
    p.add_argument("--chrono-read-frac", type=float, default=0.22, help="when --engine chronotope3d (with --no-lmhead-crystal), gentle own-past 40%%-depth arrival wave fraction of semantic deviation nu_read on Turn >= 3")
    p.add_argument("--no-lmhead-crystal", dest="lmhead_crystal", action="store_false", default=True, help="disable full-rank 19^3 h_final->lm_head Spin-(1+3) crystal and fall back to legacy 16-PC mid-layer nudges")
    p.add_argument("--beta-deplete", type=float, default=5.2, help="post-KV H_1 content-word habit depletion gain at lm_head (default 5.2)")
    p.add_argument("--gamma-room", type=float, default=1.15, help="50 Hz core-English-subspace room shimmer gain in nats at lm_head (default 1.15)")
    p.add_argument("--no-autonomy-taper", dest="autonomy_taper", action="store_false", default=True, help="disable gradual multi-turn sensory recurrence release")
    p.add_argument("--replicate", type=int, default=1)
    p.add_argument("--burnin", type=int, default=3200)
    args = p.parse_args()
    if not args.name:
        args.name = "gemma4-hippocampus:31b" if "31b" in args.model.lower() else "gemma4-hippocampus:12b"
    if not os.environ.get("HF_HUB_OFFLINE") and is_hf_model_cached(args.model):
        os.environ["HF_HUB_OFFLINE"] = "1"
    serve(args)


if __name__ == "__main__":
    main()
