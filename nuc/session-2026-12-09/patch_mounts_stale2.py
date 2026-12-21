"""mounts.sh part 2: drop_dead also clears dead FUSE (rclone) mounts ('Socket not connected' after the container is
recreated: the old rclone died, its mount stayed in the shared table) for the Pi and HTTP sources. 12-09."""
import pathlib, shutil, time
NL = chr(10)
p = pathlib.Path.home() / "nuc-homelab/abyss/mounts/mounts.sh"
s = p.read_text()
shutil.copy2(p, pathlib.Path.home() / f"archive/2026-12-09/mounts.sh.bak-stale2-{time.strftime('%H%M%S')}")


def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)


rep('then umount -l "$1" && log', 'then { umount -l "$1" 2>/dev/null || fusermount3 -uz "$1"; } && log')
rep('(12-09)' + NL + '    mkdir -p "$d"' + NL,
    '(12-09)' + NL + '    [ "$pi_up" = 1 ] && drop_dead "$d" "Pi $name"' + NL + '    mkdir -p "$d" 2>/dev/null' + NL)
rep('port=${hp##*:}' + NL + '    mkdir -p "$d"' + NL + '    if up "$host" "$port"; then' + NL + '      hit "http-$name"' + NL,
    'port=${hp##*:}' + NL + '    if up "$host" "$port"; then' + NL + '      hit "http-$name"' + NL
    + '      drop_dead "$d" "HTTP $name"' + NL + '      mkdir -p "$d" 2>/dev/null' + NL)
p.write_text(s)
print("patched")
