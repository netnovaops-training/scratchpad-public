# LIVE (2026-12-02, Jason: live page + record button over Tailscale only, no router port): adds tmpfs volume
# roomcam_live (live.jpg), mounts it in roomcam, and adds roomcam-view on 127.0.0.1:8787 (loopback only;
# published to the tailnet with `tailscale serve`). Backup: docker-compose.yml.bak-roomcam-view-20261202.
import shutil
C = "/home/user/nuc-homelab/docker-compose.yml"
y = open(C).read()
assert "roomcam-view" not in y
shutil.copy2(C, C + ".bak-roomcam-view-20261202")
y = y.replace("      - ./auth.nuc.env:/secrets/auth.env:ro\n",
              "      - ./auth.nuc.env:/secrets/auth.env:ro\n      - roomcam_live:/live\n", 1)
svc = '''  roomcam-view:   # 2026-12-02 live picture + Record button + clips. LOOPBACK ONLY; tailnet via `tailscale serve`
    # (https://nuc.tail42aedd.ts.net/). Never on the internet, no router port. Undo: tailscale serve reset.
    image: nuc-roomcam:2026-12-02
    container_name: roomcam-view
    restart: unless-stopped
    user: "1000:1000"
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    command: ["python3", "-u", "/app/view.py"]
    ports:
      - "127.0.0.1:8787:8787"
    volumes:
      - roomcam_live:/live:ro
      - /home/user/cam/data:/data
      - /home/user/cam/events:/events:ro
'''
y = y.replace("  roomcam-nas-sync:", svc + "  roomcam-nas-sync:", 1)
vol = '''  roomcam_live:   # 2026-12-02 tmpfs for roomcam's live.jpg (4 writes/s kept off the SSD)
    driver: local
    driver_opts: {type: tmpfs, device: tmpfs, o: "size=16m,uid=1000,gid=1000"}
'''
y = y.replace("  nas_jason_only:   #", vol + "  nas_jason_only:   #", 1)
assert y.count("roomcam_live") == 3, y.count("roomcam_live")
open(C, "w").write(y)
print("compose updated")
