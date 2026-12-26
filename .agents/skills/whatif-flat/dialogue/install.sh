#!/bin/sh
set -eu
export LEMO_OPUSCAR_HOME=${LEMO_OPUSCAR_HOME:-/workspace/lemo-opuscar}
export MAKHAM_HOME=${MAKHAM_HOME:-/workspace/scratch/MakHamTTS}
ref=237958fb966f46caecd1de423a366be6903e60eb
if [ ! -e "$MAKHAM_HOME" ]; then
    git clone --no-checkout https://github.com/wannaphong/MakHamTTS.git "$MAKHAM_HOME"
    git -C "$MAKHAM_HOME" checkout --detach "$ref"
fi
test "$(git -C "$MAKHAM_HOME" rev-parse HEAD)" = "$ref" || { echo 'Use a separate MAKHAM_HOME for the pinned version'; exit 1; }
git -C "$MAKHAM_HOME" diff --exit-code "$ref" -- webdemo
py="$LEMO_OPUSCAR_HOME/.venv/bin/python"
"$py" -m pip install --disable-pip-version-check onnxruntime==1.32.0 edge-tts==7.4.3 espeakng-loader==0.2.4
"$py" -m pip check
"$py" -c 'import onnxruntime as ort; assert "CPUExecutionProvider" in ort.get_available_providers()'
