# Phototag image (web, indexer and writer share it). CUDA 12.4 + cuDNN 9 from the PyTorch runtime image; every model
# is downloaded at BUILD time into /models so the running containers never fetch anything.
FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime

ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models/hf HF_HUB_OFFLINE=0 YOLO_CONFIG_DIR=/tmp/ultralytics PHOTOTAG_MODELS=/models
RUN apt-get update && apt-get install -y --no-install-recommends \
      libimage-exiftool-perl ffmpeg libgl1 libglib2.0-0 g++ make \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt \
    && pip install --no-deps nudenet==3.4.2 \
    && apt-get purge -y g++ make && apt-get autoremove -y

# models: InsightFace buffalo_l, YOLO11m, DINOv2-small, NudeNet (ships inside the package)
RUN python - <<'EOF'
import os, urllib.request, zipfile
os.makedirs("/models/insightface/models", exist_ok=True)
z = "/tmp/buffalo_l.zip"
urllib.request.urlretrieve("https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip", z)
zipfile.ZipFile(z).extractall("/models/insightface/models/buffalo_l")
os.remove(z)
urllib.request.urlretrieve("https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11m.pt", "/models/yolo11m.pt")
from transformers import AutoImageProcessor, AutoModel
AutoImageProcessor.from_pretrained("facebook/dinov2-small"); AutoModel.from_pretrained("facebook/dinov2-small")
EOF
ENV HF_HUB_OFFLINE=1

RUN useradd -u 1000 -m phototag && mkdir -p /db /data && chown phototag /db /data
COPY phototag /app
WORKDIR /app
USER phototag
CMD ["uvicorn", "web:app", "--host", "0.0.0.0", "--port", "8560", "--workers", "1", "--proxy-headers", "--no-server-header"]
