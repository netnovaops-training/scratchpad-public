"""mounts.sh: unmount a CIFS mount whose session died ('Host is down' while port 445 answers) so the next cycle
remounts it. Found 12-09: all 5 PC/NAS Find mounts dead for hours, and each statfs stalled node-exporter 10-20 s."""
import pathlib, shutil, time
p = pathlib.Path.home() / "nuc-homelab/abyss/mounts/mounts.sh"
s = p.read_text()
shutil.copy2(p, pathlib.Path.home() / f"archive/2026-12-09/mounts.sh.bak-stale-{time.strftime('%H%M%S')}")
old_up = "up() { timeout 4 nc -z -w 3 \"$1\" \"$2\" >/dev/null 2>&1; }\n"
new_up = old_up + ("# A mount can stay in the table after its SMB session dies: port 445 still answers, but every call on it\n"
  "# fails 'Host is down' after 10-20 s (12-09: all five PC/NAS mounts, for hours; it also stalled node-exporter).\n"
  "alive() { timeout 6 stat -f \"$1\" >/dev/null 2>&1; }\n"
  "drop_dead() { if mounted \"$1\" && ! alive \"$1\"; then umount -l \"$1\" && log \"$2 not answering (stale session): unmounted, remounting\"; fi; }\n")
assert s.count(old_up) == 1
s = s.replace(old_up, new_up)
a = "    name=${pair%%=*}; share=${pair#*=}; d=$ROOT/pc/$name\n    mkdir -p \"$d\"\n    if [ \"$pc_up\" = 1 ]; then\n"
b = "    name=${pair%%=*}; share=${pair#*=}; d=$ROOT/pc/$name\n    [ \"$pc_up\" = 1 ] && drop_dead \"$d\" \"PC $name\"\n    mkdir -p \"$d\" 2>/dev/null\n    if [ \"$pc_up\" = 1 ]; then\n"
assert s.count(a) == 1; s = s.replace(a, b)
a = "  d=$ROOT/nas/photos\n  mkdir -p \"$d\"\n  if up \"$NAS_HOST\" 445; then\n    hit nas\n"
b = "  d=$ROOT/nas/photos\n  if up \"$NAS_HOST\" 445; then\n    hit nas\n    drop_dead \"$d\" \"NAS photos\"\n    mkdir -p \"$d\" 2>/dev/null\n"
assert s.count(a) == 1; s = s.replace(a, b)
p.write_text(s)
print("patched")
