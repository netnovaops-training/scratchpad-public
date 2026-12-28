# Phototag image (web, indexer and writer share it). CUDA 12.4 + cuDNN 9 from the PyTorch runtime image; every model
# is downloaded at BUILD time into /models so the running containers never fetch anything.
FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime

ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models/hf HF_HUB_OFFLINE=0 YOLO_CONFIG_DIR=/tmp/ultralytics PHOTOTAG_MODELS=/models
RUN apt-get update && apt-get install -y --no-install-recommends \
      libimage-exiftool-perl ffmpeg libgl1 libglib2.0-0 g++ make \
    && apt-get install -y --only-upgrade --no-install-recommends linux-libc-dev \
    && rm -rf /var/lib/apt/lists/*
# 12-22 (autopilot, ticket P1-SEC-kev-cve-2022-0995 + 10 sibling KEV tickets): the base ships linux-libc-dev
# 5.15.0-124 (kernel headers only, not the running kernel); jammy has 5.15.0-217, past the highest fix needed
# (5.15.0-198). Same line cleared all 11 KEV CVEs in ai-stack/imagine (Trivy 12-22). Not rebuilt here on 12-22
# because the writer was mid-run; takes effect on the next phototag rebuild.

# 12-22: Ubuntu's exiftool 12.40 cannot write WebP ("Writing of WEBP files is not yet supported"; 10 parked writes).
# 13.70 from SourceForge (exiftool.org drops old tarballs), checksum pinned; /usr/local/bin wins over /usr/bin.
RUN python - <<'EOF'
import hashlib, tarfile, urllib.request
u = "https://sourceforge.net/projects/exiftool/files/Image-ExifTool-13.70.tar.gz/download"
urllib.request.urlretrieve(u, "/tmp/et.tgz")
assert hashlib.sha256(open("/tmp/et.tgz", "rb").read()).hexdigest() == \
    "ccbdf91d0d1ce9e2178f543eade27fc68353b9ee9f69f153d97506a4705484b9", "exiftool checksum mismatch"
tarfile.open("/tmp/et.tgz").extractall("/opt", filter="data")
EOF
RUN ln -s /opt/Image-ExifTool-13.70/exiftool /usr/local/bin/exiftool && rm /tmp/et.tgz && exiftool -ver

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
# 12-22: onnxruntime-gpu (InsightFace, NudeNet) needs cuDNN 9 / cuBLAS from torch's pip wheels; without this path
# it logged "libcudnn_adv.so.9: cannot open shared object file" and fell back to CPU.
ENV LD_LIBRARY_PATH=/opt/conda/lib/python3.11/site-packages/nvidia/cublas/lib:/opt/conda/lib/python3.11/site-packages/nvidia/cuda_nvrtc/lib:/opt/conda/lib/python3.11/site-packages/nvidia/cuda_runtime/lib:/opt/conda/lib/python3.11/site-packages/nvidia/cudnn/lib:/opt/conda/lib/python3.11/site-packages/nvidia/cufft/lib:/opt/conda/lib/python3.11/site-packages/nvidia/curand/lib:/opt/conda/lib/python3.11/site-packages/nvidia/cusolver/lib:/opt/conda/lib/python3.11/site-packages/nvidia/cusparse/lib:/opt/conda/lib/python3.11/site-packages/nvidia/nvjitlink/lib:/usr/local/nvidia/lib:/usr/local/nvidia/lib64

RUN useradd -u 1000 -m phototag && mkdir -p /db /data && chown phototag /db /data
COPY phototag /app
WORKDIR /app
USER phototag
CMD ["uvicorn", "web:app", "--host", "0.0.0.0", "--port", "8560", "--workers", "1", "--proxy-headers", "--no-server-header"]
