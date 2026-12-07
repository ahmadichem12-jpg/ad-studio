#!/usr/bin/env bash
# Starta studion lokalt: ./studio.sh  (webben på http://localhost:8766, MCP på http://localhost:8766/mcp)
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
exec python -m studio.cli serve --port "${PORT:-8766}"
