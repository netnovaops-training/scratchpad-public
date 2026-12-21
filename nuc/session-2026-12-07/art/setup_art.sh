#!/usr/bin/env bash
# One-time setup for card art on the PC GPU (2026-12-07): a venv that reuses the system PyTorch (CUDA),
# plus diffusers; then the RealVisXL V5.0 fp16 weights (OpenRAIL++, not gated) into the Hugging Face cache.
set -euo pipefail
V=/c/Users/USER/.venvs/cardart
[ -d "$V" ] || py -3 -m venv --system-site-packages "$V"
"$V/Scripts/python.exe" -m pip install -q --disable-pip-version-check diffusers transformers accelerate safetensors
"$V/Scripts/python.exe" -m pip freeze --local > "D:/scratchpad/nuc/session-2026-12-07/art/requirements.lock"
"$V/Scripts/python.exe" - <<'PY'
from huggingface_hub import snapshot_download
p = snapshot_download("SG161222/RealVisXL_V5.0", allow_patterns=["model_index.json", "scheduler/*", "tokenizer*/*",
    "text_encoder*/config.json", "text_encoder*/model.fp16.safetensors", "unet/config.json",
    "unet/diffusion_pytorch_model.fp16.safetensors", "vae/config.json", "vae/diffusion_pytorch_model.fp16.safetensors"])
print("MODEL", p)
PY
echo SETUP-DONE
