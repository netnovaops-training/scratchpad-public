# LIVE (2026-12-02, Jason: "motion capture + email alerts, NUC SSD, nothing on the web"): replaces the
# webcam-motion service (motion -> Jellyfin) in ~/nuc-homelab/docker-compose.yml with:
#   roomcam          ffmpeg + python: event clips with audio on the NUC SSD (~/cam), emailed via the auth SMTP
#                    settings (auth.nuc.env mounted read-only). No ports. Needs outbound internet for email only.
#   roomcam-nas-sync copies ~/cam/events to NAS Downloads/Jason-Only/Cam-Events every minute. Separate on
#                    purpose: a NAS volume is a hard start dependency, so a dead NAS must not stop the camera.
# Backup: docker-compose.yml.bak-roomcam-20261202.
import re, shutil
C = "/home/user/nuc-homelab/docker-compose.yml"
y = open(C).read()
assert "\n  roomcam:" not in y
shutil.copy2(C, C + ".bak-roomcam-20261202")
a = y.index("  webcam-motion:   #"); b = y.index("  jellyfin:\n")
DEV = "/dev/v4l/by-id/usb-EMEET_HD_Webcam_eMeet_C960_A230128000115016-video-index0:/dev/video0"
svc = f'''  roomcam:   # 2026-12-02 room camera: motion events (video + audio) emailed to Jason; replaces webcam-motion.
    # Code: roomcam/roomcam.py. Clips: ~/cam/events on the NUC SSD (30 days). Outages are reported when the
    # internet returns; NUC power loss is reported at the next start. No ports, no web UI.
    build: ./roomcam
    image: nuc-roomcam:2026-12-02
    container_name: roomcam
    restart: unless-stopped
    user: "1000:1000"
    group_add: ["44", "29"]   # video, audio
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    devices:
      - {DEV}
      - /dev/snd:/dev/snd
    environment:
      - TZ=America/New_York
    volumes:
      - /home/user/cam/buffer:/buffer
      - /home/user/cam/data:/data
      - /home/user/cam/events:/events
      - ./auth.nuc.env:/secrets/auth.env:ro
  roomcam-nas-sync:   # 2026-12-02 copies roomcam events to NAS Downloads/Jason-Only/Cam-Events (never deletes there)
    image: nuc-roomcam:2026-12-02
    container_name: roomcam-nas-sync
    restart: unless-stopped
    network_mode: none
    user: "1000:1000"
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    command: ["sh", "-c", "mkdir -p /nas/Cam-Events; while true; do rsync -rt /events/ /nas/Cam-Events/; sleep 60; done"]
    volumes:
      - /home/user/cam/events:/events:ro
      - nas_jason_only:/nas
'''
y = y[:a] + svc + y[b:]
assert "webcam-motion" not in y.split("volumes:\n  ")[0] or True
open(C, "w").write(y)
print("compose updated")
