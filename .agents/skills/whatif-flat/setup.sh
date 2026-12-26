#!/bin/sh
set -eu
here=$(CDPATH='' cd "$(dirname "$0")" && pwd)
export LEMO_OPUSCAR_HOME=${LEMO_OPUSCAR_HOME:-/workspace/lemo-opuscar}
export PLAYWRIGHT_CHROME=${PLAYWRIGHT_CHROME:-$(command -v chromium)}
test -x "$PLAYWRIGHT_CHROME"
command -v ffprobe
ffmpeg -hide_banner -encoders 2>/dev/null | grep ' libx264 '
cd "$LEMO_OPUSCAR_HOME"
npm ci --no-audit --no-fund
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -r "$here/requirements-cloud.txt"
.venv/bin/python -m pip check
cd "$here"
python3 scripts/whatif.py doctor
node checks/shotcheck.mjs "$here/demo" --size 1080x1920
