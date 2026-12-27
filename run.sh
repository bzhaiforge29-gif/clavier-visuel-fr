#!/usr/bin/env bash
# Lance le clavier depuis les sources (Linux/macOS : rendu hors écran, pas d'injection réelle).
set -euo pipefail
cd "$(dirname "$0")"
if [ -x ".venv/bin/python" ]; then
    PY=".venv/bin/python"
else
    PY="python3"
fi
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
exec "$PY" -m app "$@"
