# 2026-12-02: headless motion recorder for the eMeet C960 on the NUC (ticket P2-OPS-webcam-motion-events-only-emeet-c960).
# Records ONLY on motion (one mp4 per event), no web UI, no stream, no ports. Clips land on the NAS
# (Downloads/Jason-Only/Webcam) and show up in Jason's own Jellyfin "Webcam" library.
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends motion tzdata && rm -rf /var/lib/apt/lists/*
COPY motion.conf /etc/motion/motion.conf
COPY prune.sh /usr/local/bin/prune.sh
RUN chmod 755 /usr/local/bin/prune.sh
CMD ["motion", "-n", "-c", "/etc/motion/motion.conf"]
