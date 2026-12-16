#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ]; then
    python3.11 -m venv .venv
fi
.venv/bin/python scripts/setup.py
.venv/bin/python -m pip install -r requirements.txt -e .
