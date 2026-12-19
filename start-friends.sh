#!/usr/bin/env bash
# Launch Reservoir Scope for the Friends' Build after cloning the repository.
# Usage:
#   ./start-friends.sh             # check Ollama + writer model, then launch the desktop app
#   ./start-friends.sh --check     # verify prerequisites without opening the window
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$ROOT/desktop/ReservoirScope"
OLLAMA_URL="${OLLAMA_HOST_URL:-http://127.0.0.1:11434}"
CHECK_ONLY=0
if [[ "${1:-}" == "--check" ]]; then
  CHECK_ONLY=1
fi

echo "== Reservoir Scope · Friends' Build =="

if ! command -v ollama >/dev/null 2>&1; then
  echo "1. Ollama was not found on PATH."
  echo "   Install it from https://ollama.com/ and run: ollama pull gemma4:12b"
  exit 1
fi

TAGS_JSON="$(curl -fsS --max-time 3 "$OLLAMA_URL/api/tags" 2>/dev/null || true)"
if [[ -z "$TAGS_JSON" ]]; then
  echo "1. Ollama is installed, but nothing answered at $OLLAMA_URL."
  echo "   Open the Ollama app (or run 'ollama serve'), then re-run ./start-friends.sh"
  exit 1
fi

WRITER_MODEL="$(python3 -c '
import json, re, sys
data = json.loads(sys.argv[1])
embed_re = re.compile(r"(?:^|[-_:/])(embed|embedding|embeddings|bge|minilm|snowflake-arctic-embed|mxbai-embed|nomic-embed)(?:[-_:/0-9.]|$)", re.I)
names = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
writers = [n for n in names if not embed_re.search(n)]
writers.sort(key=lambda n: (0 if n.lower().startswith("gemma4:12b") else 1 if n.lower().startswith("gemma4:31b") else 2 if n.lower().startswith("gemma4") else 3))
print(writers[0] if writers else "")
' "$TAGS_JSON")"

if [[ -z "$WRITER_MODEL" ]]; then
  echo "1. Ollama is running at $OLLAMA_URL, but no writing model was found (only embedding models or empty inventory)."
  echo "   Pull a writing model first, for example:"
  echo "     ollama pull gemma4:12b"
  exit 1
fi

echo "1. Local Ollama ready at $OLLAMA_URL (recommended installed writer: $WRITER_MODEL)"

if [[ "$CHECK_ONLY" -eq 1 ]]; then
  echo "2. Check passed (--check). Run ./start-friends.sh to open Reservoir Scope."
  exit 0
fi

BUILT_APP="$APP_DIR/target/release/bundle/macos/Reservoir Scope.app"
SHARED_APP="$ROOT/desktop/ReservoirScope/target/release/bundle/macos/Reservoir Scope.app"
if [[ -d "$BUILT_APP" ]]; then
  echo "2. Opening packaged Reservoir Scope.app..."
  open "$BUILT_APP"
  exit 0
elif [[ -d "$SHARED_APP" ]]; then
  echo "2. Opening packaged Reservoir Scope.app..."
  open "$SHARED_APP"
  exit 0
fi

if [[ ! -d "$APP_DIR/node_modules" ]]; then
  echo "2. Installing frontend dependencies in desktop/ReservoirScope..."
  npm --prefix "$APP_DIR" install
fi

echo "3. Launching Reservoir Scope (click 'Find installed models', then 'Create and start')..."
exec npm --prefix "$APP_DIR" run tauri dev
