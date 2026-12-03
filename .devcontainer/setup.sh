#!/usr/bin/env bash
# Runs once when the codespace is created.
set -euo pipefail
# Git refuses a repository owned by another user, which a mounted folder can be. This one is yours.
git config --global --add safe.directory "$PWD"

curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
# Node's types, so the editor understands node:net, node:fs and the rest (package.json at the top).
npm install --no-audit --no-fund --silent || true
python run.py setup
python run.py doctor || true
