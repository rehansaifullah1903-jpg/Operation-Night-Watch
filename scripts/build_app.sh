#!/bin/sh
# Builds a double-clickable app of the game into builds/ (macOS: an .app, Windows: an .exe folder).
#   python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt pyinstaller
#   sh scripts/build_app.sh
set -e
cd "$(dirname "$0")/.."
PY="${PYTHON:-.venv/bin/python}"
SEP=":"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) SEP=";" ;; esac
"$PY" -m PyInstaller --noconfirm --clean --windowed --name "Operation Night Watch" \
  --paths "$(pwd)/src" --add-data "$(pwd)/assets${SEP}assets" \
  --distpath builds --workpath builds/.work --specpath builds/.work \
  "$(pwd)/src/main.py"
echo "Built into builds/"
