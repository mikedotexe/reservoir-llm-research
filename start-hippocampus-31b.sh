#!/usr/bin/env bash
# Launch the V1.1 50 Hz Persistent Wall-Clock 3-D Wave Chronotope (`chronotope3d`, or `torus3d` via
# HIPPOCAMPUS_ENGINE=torus3d): live hyperbolic Huygens echoes, Dual-Polarization Spin-(1+6) novelty
# crystal, S^-1.64 critical sleep avalanches, symplectic Keplerian orbital parallax, and Dual-Cortex
# (L24 sensory + L50 Second-Wind) Metal writer for Gemma-4 31B on 127.0.0.1:11435.
#
# Usage:
#   ./start-hippocampus-31b.sh                 # check GPU, start 31B chronotope3d writer on :11435
#   ./start-hippocampus-31b.sh --check         # verify assets and GPU availability only
set -euo pipefail

# The model probe and the writer import Python modules from signed app resources.
# Keep the bundle unchanged even when the current user can write there.
export PYTHONDONTWRITEBYTECODE=1

# Finder / Dock macOS app launches only inherit `/usr/bin:/bin:/usr/sbin:/sbin`;
# include standard Apple Silicon & Intel package paths so Homebrew tools resolve cleanly.
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ACT_VENV="$HOME/Library/Application Support/research.reservoir.scope.tauri/activation-setup-v1/venv/bin/python"
DEFAULT_VENV_A="$HOME/.cache/reservoir-scope/mlx-venv/bin/python3"
DEFAULT_VENV_B="$HOME/.cache/reservoir-research/mlx-venv/bin/python3.14"
DEFAULT_VENV_C="$HOME/.cache/reservoir-research/mlx-venv/bin/python3"
if [[ -n "${MLX_PYTHON:-}" ]]; then
  PY="$MLX_PYTHON"
elif [[ -x "$DEFAULT_VENV_B" ]]; then
  PY="$DEFAULT_VENV_B"
elif [[ -x "$DEFAULT_VENV_C" ]]; then
  PY="$DEFAULT_VENV_C"
elif [[ -x "$DEFAULT_VENV_A" ]]; then
  PY="$DEFAULT_VENV_A"
elif [[ -x "$APP_ACT_VENV" ]]; then
  PY="$APP_ACT_VENV"
else
  PY="$DEFAULT_VENV_A"
fi

if [[ "${1:-}" == "--bootstrap-venv" ]] || [[ ! -x "$PY" ]]; then
  if [[ "${1:-}" == "--check" ]]; then
    echo "error: MLX Python environment not initialized yet at $PY (run ./start-hippocampus-31b.sh or ./start-friends.sh to bootstrap)." >&2
    exit 1
  fi
  VENV_DIR="$HOME/.cache/reservoir-scope/mlx-venv"
  SYS_PY="$(command -v python3.14 || command -v python3.13 || command -v python3.12 || command -v python3.11 || true)"
  BUNDLED_CPYTHON_TAR="$ROOT/../activation_setup_bundle/assets/cpython-3.12.13+20260510-aarch64-apple-darwin-install_only.tar.gz"
  if [[ -z "$SYS_PY" && -f "$BUNDLED_CPYTHON_TAR" ]]; then
    CPY_CACHE="$HOME/.cache/reservoir-scope/cpython-3.12"
    if [[ ! -x "$CPY_CACHE/python/bin/python3.12" ]]; then
      mkdir -p "$CPY_CACHE"
      tar -xzf "$BUNDLED_CPYTHON_TAR" -C "$CPY_CACHE"
    fi
    if [[ -x "$CPY_CACHE/python/bin/python3.12" ]]; then
      SYS_PY="$CPY_CACHE/python/bin/python3.12"
    fi
  fi
  if [[ -z "$SYS_PY" ]]; then
    SYS_PY="$(command -v python3 || true)"
  fi
  if [[ -z "$SYS_PY" ]]; then
    echo "error: Python 3.11+ is required on macOS to bootstrap the local MLX Metal writer." >&2
    exit 1
  fi
  echo "Bootstrapping local Apple Silicon MLX runtime in $VENV_DIR..."
  mkdir -p "$(dirname "$VENV_DIR")"
  "$SYS_PY" -m venv "$VENV_DIR"
  "$VENV_DIR/bin/pip" install --upgrade pip -q
  "$VENV_DIR/bin/pip" install mlx mlx-lm numpy -q
  PY="$VENV_DIR/bin/python3"
  if [[ "${1:-}" == "--bootstrap-venv" ]]; then
    echo "OK: MLX runtime ready at $PY"
    exit 0
  fi
fi

# Auto-select model & served tag by Mac unified RAM unless overridden via HIPPOCAMPUS_MODEL / HIPPOCAMPUS_NAME
AUTO_PAIR="$("$PY" -c '
import sys
sys.path.insert(0, "'"$ROOT/desktop/ReservoirScope/layer_writer"'")
sys.path.insert(0, "'"$ROOT/research/arms"'")
sys.path.insert(0, "'"$ROOT/lock_solve"'")
sys.path.insert(0, "'"$ROOT/probes"'")
import ollama_beneath as OB
m, n = OB.select_recommended_mlx_model()
cached = "1" if OB.is_hf_model_cached(m) else "0"
print(f"{m}|{n}|{cached}")
')"
AUTO_MODEL="${AUTO_PAIR%%|*}"
REST_PAIR="${AUTO_PAIR#*|}"
AUTO_NAME="${REST_PAIR%%|*}"
AUTO_CACHED="${REST_PAIR#*|}"

MODEL="${HIPPOCAMPUS_MODEL:-$AUTO_MODEL}"
IS_31B=0
case "$MODEL" in
  *31b*|*31B*) IS_31B=1 ;;
esac

if [[ -n "${HIPPOCAMPUS_NAME:-}" ]]; then
  NAME="$HIPPOCAMPUS_NAME"
elif [[ "$MODEL" == "$AUTO_MODEL" ]]; then
  NAME="$AUTO_NAME"
elif [[ "$IS_31B" == "1" ]]; then
  NAME="gemma4-hippocampus:31b"
else
  NAME="gemma4-hippocampus:12b"
fi

LEGACY_GROUND="$ROOT/research/outputs/hippocampus-31b-live-2026-12-19/ground-L24/ground.npz"
if [[ -n "${HIPPOCAMPUS_GROUND:-}" ]]; then
  GROUND="$HIPPOCAMPUS_GROUND"
elif [[ "$IS_31B" == "1" ]] && [[ -f "$LEGACY_GROUND" ]]; then
  GROUND="$LEGACY_GROUND"
else
  GROUND=""
fi

if [[ -d "$ROOT/research/outputs/hippocampus-31b-live-2026-12-19/records" ]]; then
  DEFAULT_REC="$ROOT/research/outputs/hippocampus-31b-live-2026-12-19/records"
else
  DEFAULT_REC="$HOME/.cache/reservoir-scope/records"
fi
RECORD_DIR="${HIPPOCAMPUS_RECORD:-$DEFAULT_REC}"
PORT="${HIPPOCAMPUS_PORT:-11435}"
ENGINE="${HIPPOCAMPUS_ENGINE:-chronotope3d}"
CAP="${HIPPOCAMPUS_CAP:-0.18}"
PUSH_LAYER="${HIPPOCAMPUS_LAYER:-}"
READ_LAYER="${HIPPOCAMPUS_READ_LAYER:-}"
WORLD="${HIPPOCAMPUS_WORLD:-off}"
GESTURES="${HIPPOCAMPUS_GESTURES:-off}"
BREATH_TOKENS="${HIPPOCAMPUS_BREATH_TOKENS:-190}"
RESUME="${HIPPOCAMPUS_RESUME:-}"
if [[ "${1:-}" == "--resume" && -n "${2:-}" ]]; then
  RESUME="$2"
  shift 2
fi

if pgrep -fl "subverbal_controls|two_writers_one_room|ollama_beneath|native_memory" >/dev/null 2>&1; then
  echo "error: another MLX model writer process is already running; one GPU model process at a time." >&2
  pgrep -fl "subverbal_controls|two_writers_one_room|ollama_beneath|native_memory" >&2 || true
  exit 1
fi

if [[ "${1:-}" == "--check" ]]; then
  echo "OK: MLX runtime ($PY), model ($MODEL -> $NAME, cached=$AUTO_CACHED), ground (${GROUND:-auto-calibrate}), and single-GPU check passed."
  exit 0
fi

mkdir -p "$RECORD_DIR"
if [[ "$MODEL" == "$AUTO_MODEL" && "$AUTO_CACHED" == "1" ]]; then
  export HF_HUB_OFFLINE="${HF_HUB_OFFLINE:-1}"
fi
export PYTHONUNBUFFERED=1

EXTRA_ARGS=()
if [[ -n "$GROUND" ]]; then
  EXTRA_ARGS+=(--ground "$GROUND")
fi
if [[ -n "$PUSH_LAYER" ]]; then
  EXTRA_ARGS+=(--push-layer "$PUSH_LAYER")
fi
if [[ -n "$READ_LAYER" ]]; then
  EXTRA_ARGS+=(--read-layer "$READ_LAYER")
fi
if [[ -n "$RESUME" ]]; then
  EXTRA_ARGS+=(--resume-session "$RESUME")
fi
if [[ "$ENGINE" == "torus3d" || "$ENGINE" == "chronotope3d" ]]; then
  EXTRA_ARGS+=(--breath-tokens "$BREATH_TOKENS")
  if [[ "${HIPPOCAMPUS_ALLOW_BRIEF_TURNS:-off}" == "on" ]]; then
    EXTRA_ARGS+=(--allow-brief-turns)
  fi
  if [[ "$GESTURES" == "on" ]]; then
    EXTRA_ARGS+=(--torus-gestures)
  fi
fi

exec caffeinate -dims "$PY" -u "$ROOT/desktop/ReservoirScope/layer_writer/ollama_beneath.py" \
  --engine "$ENGINE" \
  --model "$MODEL" \
  --name "$NAME" \
  --record "$RECORD_DIR" \
  --world "$WORLD" \
  --port "$PORT" \
  --cap "$CAP" \
  ${EXTRA_ARGS[@]+"${EXTRA_ARGS[@]}"}
