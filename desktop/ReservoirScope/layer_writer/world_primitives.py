#!/usr/bin/env python3
"""Actionable 3-D wave-room primitives (`ACT:`) for Reservoir Scope's 3-D Spatial Hippocampus.

Gives an LLM writer optional physical affordances inside the `19 x 19 x 19` (`6,859`-voxel) 3-D
Dirichlet wave room (`hippocampus_3d.py`):

  ACT: NONE
  ACT: PING [z y x]
  ACT: SWEEP [far | port 0..15 | turn N]
  ACT: NUDGE <0..5> <impulse 0.1..3.5> [outward | inward | tangent | toward 0..5]
  ACT: PLACE <z y x> [glass | baffle]
  ACT: CLEAR [z y x | all]
  ACT: GAIN <-3..+3 | up | down>
  ACT: ETCH
  ACT: QUIET

All substrate descriptions and action receipts are strictly physical and coordinate-based, with
zero inner-life or psychological vocabulary. Omitting `ACT:` is always valid (`implicit_none`).
"""
from __future__ import annotations

import math
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "lock_solve") not in sys.path:
    sys.path.insert(0, str(ROOT / "lock_solve"))
if str(ROOT / "research" / "arms") not in sys.path:
    sys.path.insert(0, str(ROOT / "research" / "arms"))

import beneath_reference as B  # noqa: E402
import cube3d as C3  # noqa: E402

MAX_IMPULSE = 3.5
MAX_PLACED_CELLS = 24
MIN_GAIN_LEVEL = -3
MAX_GAIN_LEVEL = 3
GAIN_STEP_EXP = 0.75
ACT_PREFIX_RE = re.compile(r"^\s*[*_`>\- ]*ACT\s*:\s*(.+?)\s*[*_`]*\s*$", re.IGNORECASE)


def gain_for_level(level: int) -> float:
    """Symmetric log-parity reception gain around `0` (`-3..+3` -> `0.21x .. 1.00x .. 4.76x`)."""
    clamped = int(np.clip(int(level), MIN_GAIN_LEVEL, MAX_GAIN_LEVEL))
    return round(float(2.0 ** (GAIN_STEP_EXP * clamped)), 4)


def parse_world_action(text: str, blind_only: bool = False) -> tuple[str, dict[str, Any]]:
    """Inspect only the final non-empty line of `text` for an optional `ACT: ...` directive.

    Returns `(body_without_act_line, action_spec)`. If no `ACT:` line is present at the end,
    returns `(text, {"kind": "implicit_none", "raw": None, "valid": True})`.
    When `blind_only=True`, only the unmarked `-3..+3` dial (`ACT: -3..+3 | up | down | NONE`) is active.
    """
    lines = text.rstrip().splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return text, {"kind": "implicit_none", "raw": None, "valid": True}

    m = ACT_PREFIX_RE.match(lines[-1])
    if not m:
        return text.strip(), {"kind": "implicit_none", "raw": None, "valid": True}

    raw_cmd = m.group(1).strip()
    body = "\n".join(lines[:-1]).rstrip()
    tokens = re.sub(r"[,()\[\]]", " ", raw_cmd).split()
    if not tokens:
        return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "empty ACT directive"}

    verb = tokens[0].upper()
    rest = tokens[1:]

    if verb == "NONE":
        return body, {"kind": "none", "raw": raw_cmd, "valid": True}

    # Unmarked dial form: `ACT: +2`, `ACT: -1`, `ACT: 0`, `ACT: up`, `ACT: down`
    if verb in ("UP", "RAISE", "HIGHER"):
        return body, {"kind": "gain", "raw": raw_cmd, "valid": True, "mode": "step", "delta": 1, "level": None}
    if verb in ("DOWN", "LOWER"):
        return body, {"kind": "gain", "raw": raw_cmd, "valid": True, "mode": "step", "delta": -1, "level": None}
    try:
        bare_lvl = int(np.clip(int(round(float(verb))), MIN_GAIN_LEVEL, MAX_GAIN_LEVEL))
        if not rest:
            return body, {"kind": "gain", "raw": raw_cmd, "valid": True, "mode": "set", "level": bare_lvl, "delta": 0}
    except ValueError:
        pass

    if blind_only and verb not in ("GAIN", "NOISE", "DAMPEN"):
        return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "expected -3..+3"}

    if verb == "ETCH":
        return body, {"kind": "etch", "raw": raw_cmd, "valid": True, "multiplier": 3.0}

    if verb == "QUIET":
        return body, {"kind": "quiet", "raw": raw_cmd, "valid": True, "multiplier": 0.0}

    if verb == "PING":
        if not rest or rest[0].lower() == "center":
            return body, {"kind": "ping", "raw": raw_cmd, "valid": True, "origin": [C3.CENTER, C3.CENTER, C3.CENTER]}
        if rest[0].lower() in ("near", "body") and len(rest) >= 2:
            try:
                b_idx = int(np.clip(int(rest[1].lstrip("rRbB")), 0, B.RESERVOIRS - 1))
                return body, {"kind": "ping", "raw": raw_cmd, "valid": True, "origin": None, "anchor_mode": "near", "anchor_bodies": [b_idx]}
            except ValueError:
                return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PING near expects body 0..5"}
        if len(rest) == 1:
            try:
                b_idx = int(rest[0].lstrip("rRbB"))
                if 0 <= b_idx < B.RESERVOIRS:
                    return body, {"kind": "ping", "raw": raw_cmd, "valid": True, "origin": None, "anchor_mode": "near", "anchor_bodies": [b_idx]}
            except ValueError:
                pass
        if len(rest) >= 3:
            try:
                coords = [float(np.clip(float(rest[i]), 2.0, 16.0)) for i in range(3)]
                return body, {"kind": "ping", "raw": raw_cmd, "valid": True, "origin": coords}
            except ValueError:
                return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PING expects center, near 0..5, or z y x"}
        return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PING expects center, near 0..5, or z y x"}

    if verb == "SWEEP":
        if not rest or rest[0].lower() == "far":
            return body, {"kind": "sweep", "raw": raw_cmd, "valid": True, "mode": "far", "target": None}
        sub = rest[0].lower()
        if sub == "port" and len(rest) >= 2:
            try:
                port = int(np.clip(int(rest[1]), 0, 15))
                return body, {"kind": "sweep", "raw": raw_cmd, "valid": True, "mode": "port", "target": port}
            except ValueError:
                pass
        if sub == "turn" and len(rest) >= 2:
            try:
                t_num = max(1, int(rest[1].lstrip("#")))
                return body, {"kind": "sweep", "raw": raw_cmd, "valid": True, "mode": "turn", "target": t_num}
            except ValueError:
                pass
        # Allow bare integer as port 0..15
        try:
            port = int(np.clip(int(sub), 0, 15))
            return body, {"kind": "sweep", "raw": raw_cmd, "valid": True, "mode": "port", "target": port}
        except ValueError:
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "SWEEP expects far, port 0..15, or turn N"}

    if verb == "NUDGE":
        if len(rest) < 1:
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "NUDGE expects body 0..5"}
        try:
            b_idx = int(rest[0].lstrip("rRbB"))
        except ValueError:
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "NUDGE body must be 0..5"}
        if not 0 <= b_idx < B.RESERVOIRS:
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "NUDGE body must be 0..5"}

        # Form A: explicit 3-vector `NUDGE k dz dy dx`
        if len(rest) == 4 and rest[2].lstrip("+-").replace(".", "", 1).isdigit():
            try:
                vec = np.array([float(rest[1]), float(rest[2]), float(rest[3])], dtype=np.float64)
                nrm = float(np.linalg.norm(vec))
                if nrm > MAX_IMPULSE:
                    vec = vec * (MAX_IMPULSE / nrm)
                return body, {
                    "kind": "nudge",
                    "raw": raw_cmd,
                    "valid": True,
                    "body": b_idx,
                    "impulse": round(min(nrm, MAX_IMPULSE), 3),
                    "direction_mode": "vector",
                    "vector": np.round(vec, 4).tolist(),
                    "target_body": None,
                }
            except ValueError:
                pass

        # Form B: qualitative or numeric `NUDGE k [impulse | gentle | strong] [outward | inward | tangent | toward J]`
        tail = list(rest[1:])
        imp = 1.1
        if tail:
            w0 = tail[0].lower()
            if w0 in ("gentle", "soft", "small"):
                imp = 0.6
                tail = tail[1:]
            elif w0 in ("strong", "hard", "far", "large"):
                imp = 2.0
                tail = tail[1:]
            elif w0 not in ("outward", "inward", "tangent", "toward"):
                try:
                    imp = float(np.clip(abs(float(tail[0])), 0.1, MAX_IMPULSE))
                    tail = tail[1:]
                except ValueError:
                    return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "NUDGE expects direction or impulse 0.1..3.5"}

        d_mode = tail[0].lower() if tail else "outward"
        target_b: int | None = None
        if d_mode == "toward" and len(tail) >= 2:
            try:
                target_b = int(np.clip(int(tail[1].lstrip("rRbB")), 0, B.RESERVOIRS - 1))
            except ValueError:
                return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "toward expects body 0..5"}
        elif d_mode not in ("outward", "inward", "tangent"):
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "direction must be outward, inward, tangent, or toward 0..5"}

        return body, {
            "kind": "nudge",
            "raw": raw_cmd,
            "valid": True,
            "body": b_idx,
            "impulse": round(imp, 3),
            "direction_mode": d_mode,
            "vector": None,
            "target_body": target_b,
        }

    if verb == "PLACE":
        if not rest:
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PLACE expects glass or baffle"}
        # Accept either `PLACE <glass|baffle> ...` or `PLACE <z y x> [glass|baffle]`
        first_low = rest[0].lower()
        first_mat = "glass" if ("glass" in first_low or "lens" in first_low) else ("baffle" if ("baffle" in first_low or "wall" in first_low or "damp" in first_low) else "")
        if first_mat:
            mat = first_mat
            loc = rest[1:]
            if not loc or loc[0].lower() == "center":
                return body, {"kind": "place", "raw": raw_cmd, "valid": True, "coords": [C3.CENTER, C3.CENTER, C3.CENTER], "material": mat}
            if loc[0].lower() in ("near", "body") and len(loc) >= 2:
                try:
                    b_idx = int(np.clip(int(loc[1].lstrip("rRbB")), 0, B.RESERVOIRS - 1))
                    return body, {"kind": "place", "raw": raw_cmd, "valid": True, "coords": None, "anchor_mode": "near", "anchor_bodies": [b_idx], "material": mat}
                except ValueError:
                    return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PLACE near expects body 0..5"}
            if loc[0].lower() == "between" and len(loc) >= 3:
                try:
                    b1 = int(np.clip(int(loc[1].lstrip("rRbB")), 0, B.RESERVOIRS - 1))
                    b2 = int(np.clip(int(loc[2].lstrip("rRbB")), 0, B.RESERVOIRS - 1))
                    return body, {"kind": "place", "raw": raw_cmd, "valid": True, "coords": None, "anchor_mode": "between", "anchor_bodies": [b1, b2], "material": mat}
                except ValueError:
                    return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PLACE between expects two bodies 0..5"}
            if len(loc) >= 3:
                try:
                    coords = [round(float(np.clip(float(loc[i]), 2.0, 16.0)), 2) for i in range(3)]
                    return body, {"kind": "place", "raw": raw_cmd, "valid": True, "coords": coords, "material": mat}
                except ValueError:
                    pass
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PLACE expects center, near 0..5, between 0..5 0..5, or z y x"}

        if len(rest) < 3:
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PLACE expects glass/baffle or z y x [glass|baffle]"}
        try:
            coords = [round(float(np.clip(float(rest[i]), 2.0, 16.0)), 2) for i in range(3)]
        except ValueError:
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PLACE coordinates must be numbers 2..16"}
        mat = rest[3].lower() if len(rest) >= 4 else "glass"
        if mat not in ("glass", "baffle"):
            mat = "glass" if "glass" in mat or "lens" in mat else ("baffle" if "wall" in mat or "damp" in mat else "")
            if not mat:
                return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "PLACE material must be glass or baffle"}
        return body, {"kind": "place", "raw": raw_cmd, "valid": True, "coords": coords, "material": mat}

    if verb == "CLEAR":
        if not rest or rest[0].lower() == "all":
            return body, {"kind": "clear", "raw": raw_cmd, "valid": True, "mode": "all", "coords": None}
        if len(rest) >= 3:
            try:
                coords = [round(float(np.clip(float(rest[i]), 2.0, 16.0)), 2) for i in range(3)]
                return body, {"kind": "clear", "raw": raw_cmd, "valid": True, "mode": "point", "coords": coords}
            except ValueError:
                pass
        return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "CLEAR expects all or z y x"}

    if verb in ("GAIN", "NOISE", "DAMPEN"):
        if verb == "DAMPEN":
            step = -1
            if rest:
                try:
                    step = -max(1, abs(int(float(rest[0]))))
                except ValueError:
                    pass
            return body, {"kind": "gain", "raw": raw_cmd, "valid": True, "mode": "step", "delta": step, "level": None}
        if not rest:
            return body, {"kind": "gain", "raw": raw_cmd, "valid": True, "mode": "set", "level": 0, "delta": 0}
        arg = rest[0].lower()
        if arg in ("up", "raise", "higher", "more", "open"):
            return body, {"kind": "gain", "raw": raw_cmd, "valid": True, "mode": "step", "delta": 1, "level": None}
        if arg in ("down", "lower", "dampen", "damp", "less", "attenuate"):
            return body, {"kind": "gain", "raw": raw_cmd, "valid": True, "mode": "step", "delta": -1, "level": None}
        if arg in ("reset", "center", "baseline", "zero", "neutral"):
            return body, {"kind": "gain", "raw": raw_cmd, "valid": True, "mode": "set", "level": 0, "delta": 0}
        try:
            lvl = int(np.clip(int(round(float(arg))), MIN_GAIN_LEVEL, MAX_GAIN_LEVEL))
            return body, {"kind": "gain", "raw": raw_cmd, "valid": True, "mode": "set", "level": lvl, "delta": 0}
        except ValueError:
            return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": "GAIN expects -3..+3, up, down, or 0"}

    return body, {"kind": "invalid", "raw": raw_cmd, "valid": False, "reason": f"unknown action {verb}"}


def build_medium_and_phase(placed_cells: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
    """Construct inhomogeneous 3-D wave transmission `medium` `(19, 19, 19)` and optical `phase_screen`
    `(19, 19, 19)` from placed `glass` (focusing/phase-shifting) and `baffle` (damping) cells."""
    medium = np.ones((C3.CUBE, C3.CUBE, C3.CUBE), dtype=np.float64)
    phase_theta = np.zeros((C3.CUBE, C3.CUBE, C3.CUBE), dtype=np.float64)
    for cell in placed_cells:
        cz, cy, cx = cell["coords"]
        d2 = (C3.GZ - cz) ** 2 + (C3.GY - cy) ** 2 + (C3.GX - cx) ** 2
        patch = np.exp(-d2 / (2.0 * 1.25 ** 2))
        if cell["material"] == "glass":
            # Gentle local refractive amplification (kept strictly sub-critical for reach <= 0.1645)
            medium += 0.045 * patch
            phase_theta += 0.65 * patch
        else:
            # Wave-damping baffle casting a genuine 3-D shadow behind (cz, cy, cx)
            medium *= (1.0 - 0.82 * patch)
            phase_theta -= 0.35 * patch
    medium = np.clip(medium, 0.08, 1.048)
    return medium, np.exp(1j * phase_theta)


def propagate_inhomogeneous(src: np.ndarray, reach: float, medium: np.ndarray, n_iter: int = 34) -> np.ndarray:
    """Solve `(I - reach * M * spread3d) f = M * src` on `19^3` when `placed_cells` alter the room."""
    m_b = medium[None] if src.ndim == 4 else medium
    src_m = src * m_b
    f = np.zeros_like(src_m)
    for _ in range(n_iter):
        f = (float(reach) * C3.spread3d(f) + src) * m_b
    return f


def compute_nudge_vector(pos: np.ndarray, body: int, impulse: float, mode: str, target_body: int | None, vec: list[float] | None) -> np.ndarray:
    if mode == "vector" and vec is not None:
        return np.asarray(vec, dtype=np.float64)
    here = pos[body]
    center_vec = here - C3.CENTER
    if float(np.linalg.norm(center_vec)) < 1e-6:
        center_vec = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    radial = B.unit(center_vec)
    if mode == "outward":
        return impulse * radial
    if mode == "inward":
        return -impulse * radial
    if mode == "toward" and target_body is not None and target_body != body:
        diff = pos[target_body] - here
        return impulse * (B.unit(diff) if float(np.linalg.norm(diff)) > 1e-6 else radial)
    # tangent: cross with z-axis (or y-axis if parallel to z)
    ref = np.array([1.0, 0.0, 0.0]) if abs(radial[0]) < 0.85 else np.array([0.0, 1.0, 0.0])
    tang = B.unit(np.cross(radial, ref))
    return impulse * tang


def resolve_spatial_target(pos: np.ndarray, spec: dict[str, Any], key: str = "coords") -> list[float]:
    """Resolve explicit `coords`/`origin` or relational `near`/`between` anchors into `[z, y, x]` in `2..16`."""
    raw = spec.get(key)
    if raw is not None:
        return [round(float(np.clip(float(c), 2.0, 16.0)), 2) for c in raw]
    mode = spec.get("anchor_mode")
    bodies = spec.get("anchor_bodies") or []
    center = np.array([C3.CENTER, C3.CENTER, C3.CENTER], dtype=np.float64)
    if mode == "near" and len(bodies) >= 1:
        b = int(np.clip(int(bodies[0]), 0, len(pos) - 1))
        pt = pos[b] if key == "origin" else (0.75 * pos[b] + 0.25 * center)
        return [round(float(np.clip(float(v), 2.0, 16.0)), 2) for v in pt]
    if mode == "between" and len(bodies) >= 2:
        b1 = int(np.clip(int(bodies[0]), 0, len(pos) - 1))
        b2 = int(np.clip(int(bodies[1]), 0, len(pos) - 1))
        pt = 0.5 * (pos[b1] + pos[b2])
        return [round(float(np.clip(float(v), 2.0, 16.0)), 2) for v in pt]
    return [float(C3.CENTER), float(C3.CENTER), float(C3.CENTER)]


def qualitative_action_summary(last_receipt: dict[str, Any] | None) -> str:
    """Translate a physical action receipt into plain, non-numerical spatial feedback (zero decimals, zero inner-life words)."""
    if not last_receipt:
        return "none"
    kind = last_receipt.get("kind")
    if not last_receipt.get("valid", True) or kind == "invalid":
        return "unrecognized directive; room evolved naturally"
    if kind in ("none", "implicit_none"):
        return "none (room evolved naturally)"
    if kind == "ping":
        echoes = last_receipt.get("echoes") or {}
        if echoes:
            ranked = sorted(echoes.keys(), key=lambda k: float(echoes[k]), reverse=True)
            near = ", ".join(ranked[:2])
            far = ", ".join(ranked[-2:])
            return f"wave pulse returned clearest from bodies {near} and faintest from bodies {far}"
        return "wave pulse rippled across the six bodies"
    if kind == "nudge":
        b = last_receipt.get("body", 0)
        d_mode = last_receipt.get("direction_mode", "outward")
        cp = float(last_receipt.get("coupling_change_pct", 0.0))
        coup_phrase = (
            "tighter wave coupling" if cp > 5.0 else ("looser wave coupling" if cp < -5.0 else "steady wave coupling")
        )
        return f"body {b} shifted {d_mode} into {coup_phrase}"
    if kind == "sweep":
        if last_receipt.get("matched_turn") is not None:
            return "crystal sweep illuminated an older stored interference grating for the next turn"
        return "crystal sweep probed the volume lattice"
    if kind == "place":
        mat = last_receipt.get("material", "glass")
        role = "wave-focusing glass" if mat == "glass" else "wave-damping baffle"
        return f"placed {role} in the medium"
    if kind == "clear":
        return "cleared placed medium elements"
    if kind == "gain":
        prev_l = int(last_receipt.get("previous_level", 0))
        new_l = int(last_receipt.get("level", 0))
        p_str = f"{prev_l:+d}" if prev_l != 0 else "0"
        n_str = f"{new_l:+d}" if new_l != 0 else "0"
        if new_l > prev_l:
            return f"room static reception opened from {p_str} to {n_str}"
        if new_l < prev_l:
            return f"room static reception dampened from {p_str} to {n_str}"
        return f"room static reception held at {n_str}"
    if kind == "etch":
        return "previous turn etched deeply into the volume crystal"
    if kind == "quiet":
        return "previous turn omitted from the volume crystal"
    return "completed"


def format_qualitative_world_block(bridge: Any, last_receipt: dict[str, Any] | None) -> str:
    """Render a de-numerized, zero-inner-life-word 3-D wave-room card (no decimal coordinate scoreboard)."""
    geom = bridge.last_telemetry
    kr = geom.get("kuramoto_r")
    if not isinstance(kr, (int, float)):
        coh_desc = "warming up"
    elif kr < 0.45:
        coh_desc = "drifting independently"
    elif kr < 0.68:
        coh_desc = "loosely coupled"
    elif kr < 0.85:
        coh_desc = "partially phase-locked"
    else:
        coh_desc = "strongly phase-locked"

    min_pair = str(geom.get("planet_closest_pair", "0-1")).replace("R", "")
    cells = bridge.placed_cells
    if not cells:
        cells_desc = "none"
    else:
        n_g = sum(1 for c in cells if c.get("material") == "glass")
        n_b = sum(1 for c in cells if c.get("material") == "baffle")
        parts = []
        if n_g:
            parts.append(f"{n_g} glass" if n_g > 1 else "glass")
        if n_b:
            parts.append(f"{n_b} baffle" if n_b > 1 else "baffle")
        cells_desc = ", ".join(parts)

    n_gratings = len(bridge.stored_gratings)
    gratings_desc = "empty" if n_gratings == 0 else ("one stored grating" if n_gratings == 1 else "multiple stored gratings")

    g_lvl = int(getattr(bridge, "ambient_gain_level", 0))
    cur_g = f"{g_lvl:+d}" if g_lvl != 0 else "0"
    receipt_desc = qualitative_action_summary(last_receipt)

    return "\n".join([
        "---",
        "",
        "3-D wave room (cubic volume crystal with six oscillating bodies 0..5 and shared room static)",
        f"room state: bodies {coh_desc} (closest pair {min_pair}) | crystal: {gratings_desc} | placed elements: {cells_desc}",
        f"room static reception: {cur_g} (notches -3..+3; negative dampens, positive amplifies)",
        f"last action: {receipt_desc}",
        "",
        "Optional final line (at the very end of an entry, or omit):",
        "  ACT: GAIN <-3..+3 | up | down>",
        "  ACT: PING [center | near 0..5]",
        "  ACT: SWEEP [far]",
        "  ACT: NUDGE <0..5> <inward | outward | tangent | toward 0..5>",
        "  ACT: PLACE <glass | baffle> [center | near 0..5 | between 0..5 0..5]",
        "  ACT: CLEAR",
        "  ACT: ETCH | QUIET",
    ])


def format_blind_dial_block(bridge: Any) -> str:
    """Render an unmarked 7-notch (`-3..+3`) dial with zero room, geometry, wave, or noise words."""
    g_lvl = int(getattr(bridge, "ambient_gain_level", 0))
    cur = f"{g_lvl:+d}" if g_lvl != 0 else "0"
    return "\n".join([
        "---",
        "",
        "Optional final line (place at the very end of an entry, or omit):",
        f"  ACT: -3 | -2 | -1 | 0 | +1 | +2 | +3   (current: {cur})",
    ])


def format_world_block(bridge: Any, last_receipt: dict[str, Any] | None) -> str:
    """Render the strictly neutral, zero-inner-life-word 3-D wave-room state & optional `ACT:` card."""
    geom = bridge.last_telemetry
    pos = bridge.pos
    coords_str = " ".join(
        f"{k}:({pos[k, 0]:.1f},{pos[k, 1]:.1f},{pos[k, 2]:.1f})" for k in range(B.RESERVOIRS)
    )
    kr = geom.get("kuramoto_r")
    kr_str = f"{kr:.2f}" if isinstance(kr, (int, float)) else "—"
    min_pair = geom.get("planet_closest_pair", "—")
    min_dist = geom.get("planet_min_dist", 0.0)
    cells = bridge.placed_cells
    if cells:
        cells_str = " ".join(
            f"{c['material']}@({c['coords'][0]:.0f},{c['coords'][1]:.0f},{c['coords'][2]:.0f})"
            for c in cells[-6:]
        )
        if len(cells) > 6:
            cells_str = f"{len(cells)} total, latest: {cells_str}"
    else:
        cells_str = "none"

    receipt_line = "none"
    if last_receipt:
        receipt_line = last_receipt.get("summary", "none")

    g_lvl = int(getattr(bridge, "ambient_gain_level", 0))
    g_mult = gain_for_level(g_lvl)

    lines = [
        "---",
        "",
        "3-D wave room (19x19x19 lattice, coordinates 2..16 on z, y, x; center 9 9 9)",
        f"bodies 0..5: {coords_str}",
        f"phase coherence R: {kr_str} | closest pair: {min_pair} ({min_dist:.2f} voxels) | crystal gratings: {len(bridge.stored_gratings)} | placed cells: {cells_str}",
        f"shared ambient noise: 1.00x (fixed in room) | reception gain: {g_lvl:+d} ({g_mult:.2f}x, range -3..+3)",
        f"last action outcome: {receipt_line}",
        "",
        "Optional final line (place at the very end of an entry, or omit):",
        "  ACT: NONE",
        "  ACT: PING [z y x]                                         (emit wave pulse; measure echoes at bodies 0..5)",
        "  ACT: SWEEP [far | port 0..15 | turn N]                    (probe volume crystal away from recent turns)",
        "  ACT: NUDGE <0..5> <0.2..3.5> <outward|inward|tangent|toward 0..5>",
        "  ACT: PLACE <z y x> <glass|baffle>                         (add wave-focusing glass or wave-damping baffle)",
        "  ACT: CLEAR [z y x | all]                                  (remove placed cell or all placed cells)",
        "  ACT: GAIN <-3..+3 | up | down>                            (adjust reception gain on shared room noise; 0 is 1.00x)",
        "  ACT: ETCH                                                 (record this turn 3x stronger in volume crystal)",
        "  ACT: QUIET                                                (omit this turn from volume crystal)",
    ]
    return "\n".join(lines)
