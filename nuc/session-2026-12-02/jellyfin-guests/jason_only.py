# LIVE (2026-12-02, Jason: "Folder in Pictures share"): Jason-only NAS folder for Jellyfin.
# NAS //192.168.1.68/Pictures/Jason-Only/{Webcam,Recordings}; Pictures is in no Jellyfin library, so guests
# (Matt, Mikey) cannot see it. Step 1 makes the folders through a temporary read-write CIFS volume (same login
# as nas_pictures, never printed). Step 2 adds volume nas_jason_only (rw, subdir mount) + the Jellyfin mount
# /media/jason-only to docker-compose.yml (backup: docker-compose.yml.bak-jason-only-20261202).
# Hazard (see nas_private notes): every NAS volume is a hard start dependency of Jellyfin, so the folder must
# exist before the mount is added.
import re, shutil, subprocess
C = "/home/user/nuc-homelab/docker-compose.yml"
y = open(C).read()
m = re.search(r'^  nas_pictures:.*?\n      o: "([^"]+)"', y, re.S | re.M)
o = m.group(1)
rw = re.sub(r",ro,", ",rw,", o).replace("file_mode=0444", "file_mode=0664").replace("dir_mode=0555", "dir_mode=0775")
assert ",rw," in rw and "0664" in rw and "0775" in rw
def run(*a):
    subprocess.run(a, check=True, stdout=subprocess.DEVNULL)
run("docker", "volume", "create", "--driver", "local", "--opt", "type=cifs",
    "--opt", "device=//192.168.1.68/Pictures", "--opt", f"o={rw}", "tmp_pictures_rw")
try:
    r = subprocess.run(["docker", "run", "--rm", "-v", "tmp_pictures_rw:/p", "alpine", "sh", "-c",
                        "mkdir -p /p/Jason-Only/Webcam /p/Jason-Only/Recordings && ls /p/Jason-Only"],
                       capture_output=True, text=True)
    print("mkdir:", r.returncode, r.stdout.split(), r.stderr[-200:])
    assert r.returncode == 0
finally:
    run("docker", "volume", "rm", "tmp_pictures_rw")
if "nas_jason_only" not in y:
    shutil.copy2(C, C + ".bak-jason-only-20261202")
    y = y.replace("      - nas_private:/media/private\n",
                  "      - nas_private:/media/private\n"
                  "      # 2026-12-02: Jason-only (Webcam library + Live TV recordings). Not in any guest library.\n"
                  "      - nas_jason_only:/media/jason-only\n", 1)
    vol = ('  nas_jason_only:   # 2026-12-02 NAS Pictures/Jason-Only, READ-WRITE, Jellyfin only. Jason-only Webcam\n'
           '    # library + Live TV recordings. Same NAS login as nas_pictures. Folder must exist (hard dependency).\n'
           '    driver: local\n    driver_opts:\n      type: cifs\n'
           '      device: "//192.168.1.68/Pictures/Jason-Only"\n'
           f'      o: "{rw}"\n')
    y = y.replace("  nas_pictures:", vol + "  nas_pictures:", 1)
    assert y.count("nas_jason_only") == 3
    open(C, "w").write(y)
    print("compose updated")
