# Pi copy of the NUC kev-layer (~/nuc-homelab/kev-layer/gotenberg/Dockerfile), ticket
# P1-SEC-pi-critical-images-uptime-kuma-1, autopilot 2026-12-24.
# Why: upstream gotenberg/gotenberg:8 (8.40.0, built 2026-11-05) still ships chromium 156.0.8078.79 with CISA KEV
# CVE-2026-125350 + CVE-2026-118333/-118337/-153128; Debian 13 already has the fixed .159. This adds one OS-upgrade layer.
# OUTCOME on the NUC 12-24: CRITICAL 3 -> 1 (libxml2 CVE-2026-6653 has no fix yet). Pi result: see the ticket History.
# Rebuild when upstream :8 moves: docker build --pull -t kev-patch/gotenberg:$(date +%F) ~/gotenberg/kev-layer
FROM gotenberg/gotenberg:8
USER root
RUN apt-get update && apt-get -y upgrade && rm -rf /var/lib/apt/lists/*
USER gotenberg
