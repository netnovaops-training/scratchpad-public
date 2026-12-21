"""2026-12-13 (ticket P1-SEC-nas-move-nfs-shares-smb-3): abyss-mounts takes music straight from the NAS over SMB 3.1.1
(the Pi's NFS /mnt/music is retired), all NAS mounts go 3.0 -> 3.1.1 + seal, and PI_PORT follows the Pi to 850.
Run on the NUC from ~/nuc-homelab. Backups were taken first (~/backups/smb-20261213/)."""
p = "abyss/mounts/mounts.sh"
t = open(p).read()
start, end = t.index("nas_cycle() {"), t.index("pi_cycle() {")
new = r'''# 2026-12-13 (ticket P1-SEC-nas-move-nfs-shares-smb-3): one function for every NAS share, SMB 3.1.1 + seal (was 3.0).
# Music moved here from the Pi (its NFS /mnt/music is retired): NAS_MUSIC_DIRS = "name=share/sub ..." (\040 = space),
# login NAS_MUSIC_USER/NAS_MUSIC_PASS (Pass via ~/bin/dc), mounted read-only like photos.
nas_one() {   # nas_one NAME SHARE USER PASS
  d=$ROOT/nas/$1
  drop_dead "$d" "NAS $1"
  mkdir -p "$d" 2>/dev/null
  mounted "$d" && return 0
  if PASSWD="$4" mount.cifs "//$NAS_HOST/$2" "$d" -o \
      "ro,username=$3,vers=3.1.1,seal,uid=1000,gid=1000,file_mode=0444,dir_mode=0555,noserverino,soft,echo_interval=10,actimeo=30,nosuid,nodev,noexec" \
      >/tmp/nas_mount.err 2>&1; then
    log "NAS $1 mounted (read-only)"
  else
    log "NAS $1 mount failed: $(head -c 200 /tmp/nas_mount.err | tr -d '\n')"
  fi
}
nas_cycle() {
  [ -n "${NAS_HOST:-}" ] || return 0
  if up "$NAS_HOST" 445; then
    hit nas
    [ -n "${NAS_PHOTOS_SHARE:-}" ] && [ -n "${NAS_PHOTOS_PASS:-}" ] && nas_one photos "$NAS_PHOTOS_SHARE" "$NAS_PHOTOS_USER" "$NAS_PHOTOS_PASS"
    if [ -n "${NAS_MUSIC_PASS:-}" ]; then
      for pair in ${NAS_MUSIC_DIRS:-}; do nas_one "${pair%%=*}" "$(printf '%b' "${pair#*=}")" "$NAS_MUSIC_USER" "$NAS_MUSIC_PASS"; done
    fi
  elif [ "$(miss nas)" -ge 2 ]; then
    for d in "$ROOT"/nas/*; do mounted "$d" && umount -l "$d" && log "NAS $(basename "$d") offline: unmounted"; done
  fi
  return 0
}

'''
open(p, "w").write(t[:start] + new + t[end:])

p = "docker-compose.yml"
t = open(p).read()
def rep(a, b):
    global t
    assert a in t, a[:60]
    t = t.replace(a, b, 1)
rep("      - PI_PORT=1143\n", "      - PI_PORT=850   # 2026-12-13: Pi SSH moved 1143 -> 850\n")
rep("music=/mnt/music/Library jmusic=/mnt/music/Jason's\\040Music   # 2026-12-09 only the deduped Library (ticket P2-BAK-music-sort)",
    "   # 2026-12-13: music + jmusic now come straight from the NAS (NAS_MUSIC_DIRS); Pi NFS /mnt/music retired")
rep("      - NAS_PHOTOS_PASS=${NAS_PHOTOS_PASS:-}\n",
    "      - NAS_PHOTOS_PASS=${NAS_PHOTOS_PASS:-}\n      - NAS_MUSIC_DIRS=music=Music/Library jmusic=Music/Jason's\\040Music\n"
    "      - NAS_MUSIC_USER=music-svc\n      - NAS_MUSIC_PASS=${NAS_MUSIC_PASS:-}\n")
rep("pi-music=/find/remote/pi/music!", "nas-music=/find/remote/nas/music!")
rep("pi-jason-music=/find/remote/pi/jmusic!", "nas-jason-music=/find/remote/nas/jmusic!")
open(p, "w").write(t)
print("edited")
