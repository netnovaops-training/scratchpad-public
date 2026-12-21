# imagine, brought back 2026-12-16 on RealVisXL V5 (the model that draws the
# ticket pictures) at Jason's direction. Same API as the sdxl-turbo version
# retired 2026-08-31: GET /health, POST /draw, POST /release.
#
# The CUDA runtime base, not the devel one: nothing here compiles kernels.
FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime@sha256:77f17f843507062875ce8be2a6f76aa6aa3df7f9ef1e31d9d7432f4b0f563dee

ENV PYTHONUNBUFFERED=1 \
    HF_HOME=/models/hf \
    HF_HUB_OFFLINE=1 \
    HF_HUB_DISABLE_TELEMETRY=1

WORKDIR /app

RUN pip install --no-cache-dir \
      diffusers==0.31.0 \
      transformers==4.46.3 \
      accelerate==1.1.1 \
      safetensors==0.4.5 \
      fastapi==0.115.5 \
      "uvicorn[standard]==0.32.1" \
      pydantic==2.10.3

COPY app.py ./

# The model lives on the imagine_models volume, not in the image (7GB).
# Filled once from D:\models\realvisxl-v5 -- see README.md.
VOLUME ["/models"]

USER 1000:1000
EXPOSE 8020
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8020"]
