# 2026-12-02 roomcam: motion + sound triggered video/audio recorder that emails each event (roomcam.py, sound.py),
# the Tailscale-only view page (view.py), and roomcam-nas-sync (rsync of the SSD events to the NAS).
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg python3 python3-numpy python3-pip \
    fonts-dejavu-core rsync ca-certificates curl tzdata && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --break-system-packages ai-edge-litert==2.4.1
# YAMNet AudioSet classifier (Google, TF Hub), pinned by sha256 (checked 2026-12-02)
RUN curl -fsSL -o /app-yamnet.tflite "https://tfhub.dev/google/lite-model/yamnet/classification/tflite/1?lite-format=tflite" \
    && echo "10c95ea3eb9a7bb4cb8bddf6feb023250381008177ac162ce169694d05c317de  /app-yamnet.tflite" | sha256sum -c - \
    && mkdir -p /app && mv /app-yamnet.tflite /app/yamnet.tflite
COPY roomcam.py sound.py view.py /app/
WORKDIR /app
CMD ["python3", "-u", "/app/roomcam.py"]
