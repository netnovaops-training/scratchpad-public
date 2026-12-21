# LIVE (2026-12-02, Jason: webcam events only, watched in Jellyfin): edits ~/nuc-homelab/docker-compose.yml.
# Adds volume nas_jason_only (NAS Downloads/Jason-Only, same NAS login as nas_downloads, never printed),
# mounts it in Jellyfin at /media/jason-only, and adds service webcam-motion (eMeet C960, no network, no ports).
# Backup: docker-compose.yml.bak-webcam-20261202.
import re, shutil
C = "/home/user/nuc-homelab/docker-compose.yml"
y = open(C).read()
assert "nas_jason_only" not in y
o = re.search(r'^  nas_downloads:.*?\n      o: "([^"]+)"', y, re.S | re.M).group(1)
shutil.copy2(C, C + ".bak-webcam-20261202")
y = y.replace("      - nas_private:/media/private\n",
              "      - nas_private:/media/private\n"
              "      # 2026-12-02: Jason-only (Webcam library + Live TV recordings); in no guest library.\n"
              "      - nas_jason_only:/media/jason-only\n", 1)
vol = ('  nas_jason_only:   # 2026-12-02 NAS Downloads/Jason-Only (Webcam + Recordings). Jellyfin (Jason only) and\n'
       '    # webcam-motion. Hard start dependency of Jellyfin: the folder must exist on the NAS.\n'
       '    driver: local\n    driver_opts:\n      type: cifs\n'
       '      device: "//192.168.1.68/Downloads/Jason-Only"\n'
       f'      o: "{o}"\n')
y = y.replace("  nas_downloads:", vol + "  nas_downloads:", 1)
svc = '''  webcam-motion:   # 2026-12-02 ticket P2-OPS-webcam-motion-events-only-emeet-c960
    # Records ONLY on motion: one mp4 per event to NAS Jason-Only/Webcam, kept 30 days (webcam/prune.sh).
    # Watched in Jason's Jellyfin "Webcam" library (realtime monitor picks new clips up: same mount).
    # No network, no web UI, no stream, no ports. Config: webcam/motion.conf.
    build: ./webcam
    image: nuc-webcam-motion:2026-12-02
    container_name: webcam-motion
    restart: unless-stopped
    network_mode: none
    user: "1000:1000"
    group_add: ["44"]   # video
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    devices:
      - /dev/v4l/by-id/usb-EMEET_HD_Webcam_eMeet_C960_A230128000115016-video-index0:/dev/video0
    environment:
      - TZ=America/New_York
    volumes:
      - nas_jason_only:/clips
'''
y = y.replace("  jellyfin:\n", svc + "  jellyfin:\n", 1)
assert y.count("nas_jason_only") == 3 and y.count("\n  webcam-motion:") == 1
open(C, "w").write(y)
print("compose updated")
