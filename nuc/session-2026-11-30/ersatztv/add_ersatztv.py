#!/usr/bin/env python3
"""add_ersatztv.py - add the ErsatzTV service + its config volume to ~/nuc-homelab/docker-compose.yml.

Jason 2026-12-01: "Install ErsatzTV to jellyfin". ErsatzTV builds live TV channels from the Jellyfin libraries;
Jellyfin reads them back as a Live TV tuner (M3U + XMLTV) over the compose network at http://ersatztv:8409.
Inserts after the jellyfin block (anchored on its healthcheck line) and after the jellyfin_cache volume.
Refuses to run twice. Backs up the file to docker-compose.yml.bak-before-ersatztv first.
OUTCOME: see the session README, "ErsatzTV".
"""
import pathlib
import shutil
import sys

F = pathlib.Path.home() / "nuc-homelab" / "docker-compose.yml"
DIGEST = "sha256:d1e9085db8e61b4ea42700d473cd918dd71079fab110f26840eabb63b0b0ff60"

SERVICE = f"""
  # ---------------------------------------------------------------------------
  #  ersatztv -- live TV channels made from the Jellyfin libraries.
  #  Jason, 2026-12-01: "Install ErsatzTV to jellyfin".
  #
  #  Jellyfin is the viewer: Dashboard > Live TV adds a tuner (M3U) and a guide (XMLTV) from
  #  http://ersatztv:8409 over this compose network, so nothing new listens on the LAN.
  #  The admin UI is https://tv.example.com (Caddy, sign-in + admin_only), loopback bind only.
  #  Same media paths as Jellyfin (/media/general, /media/private) so the Jellyfin source needs no path
  #  mapping; read-only, ErsatzTV never writes to the libraries.
  #  Image: upstream renamed it to ghcr.io/ersatztv/legacy; the old ghcr.io/ersatztv/ersatztv and
  #  jasongdove/ersatztv stopped at v26.3.0 (2026-02). Pinned by digest (v26.14.0, 2026-11-25).
  #  No /dev/dri on this NUC (see jellyfin above), so transcoding is software: capped at 6 CPUs, 4 GB.
  # ---------------------------------------------------------------------------
  ersatztv:
    image: ghcr.io/ersatztv/legacy:v26.14.0@{DIGEST}
    container_name: ersatztv
    restart: unless-stopped
    environment:
      - TZ=America/New_York
    ports:
      - "127.0.0.1:8409:8409"
    volumes:
      - ersatztv_config:/config
      - nas_videos:/media/general:ro
      - nas_private:/media/private:ro
    tmpfs:
      # HLS segments while a channel plays; RAM, wiped on restart.
      - /transcode:size=3g
    security_opt:
      - no-new-privileges:true
    cpus: 6
    mem_limit: 4g
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS -m 5 -o /dev/null http://127.0.0.1:8409/ || exit 1"]
      interval: 60s
      timeout: 10s
      retries: 3
      start_period: 90s
    logging:
      driver: json-file
      options: {{ max-size: "10m", max-file: "3" }}
"""

ANCHOR = '             "curl -fsS -m 5 http://127.0.0.1:8096/health || exit 1"]'


def main() -> int:
    """Insert the service and volume once; exit 1 if already present or an anchor is missing."""
    text = F.read_text()
    if "\n  ersatztv:\n" in text:
        print("ersatztv already in compose; nothing done")
        return 1
    lines = text.split("\n")
    try:
        i = lines.index(ANCHOR)
    except ValueError:
        print("jellyfin healthcheck anchor not found")
        return 1
    # end of the jellyfin block = the logging options line after the anchor
    j = next(k for k in range(i, i + 20) if lines[k].strip().startswith("options: { max-size"))
    lines[j + 1:j + 1] = SERVICE.rstrip("\n").split("\n")
    v = lines.index("  jellyfin_cache:")
    lines.insert(v + 1, "  ersatztv_config:")
    shutil.copy2(F, F.with_name("docker-compose.yml.bak-before-ersatztv"))
    F.write_text("\n".join(lines))
    print("added ersatztv service + volume")
    return 0


if __name__ == "__main__":
    sys.exit(main())
