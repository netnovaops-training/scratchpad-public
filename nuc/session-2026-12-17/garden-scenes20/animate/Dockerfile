# Pilot image for animate_test.py (Wan 2.2 TI2V-5B + LTX-Video). Based on local imagine image (docker pull failed: credential helper 12-17); newer diffusers (0.31 has no Wan 2.2).
FROM ai-stack/imagine:latest
USER root
ENV PYTHONUNBUFFERED=1 HF_HOME=/models HF_HUB_DISABLE_TELEMETRY=1
RUN pip install --no-cache-dir "diffusers>=0.35" "transformers>=4.51,<5" accelerate sentencepiece ftfy imageio imageio-ffmpeg
WORKDIR /work
