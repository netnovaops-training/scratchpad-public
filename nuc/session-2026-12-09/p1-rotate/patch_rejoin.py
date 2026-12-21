"""Patch ~/bin/gluetun-rejoin on the Pi (2026-12-09): compose-recreate fallback when restart fails."""
p = "/home/user/bin/gluetun-rejoin"
s = open(p).read()
old = 'docker restart "${stale[@]}"\n'
new = '''# 2026-12-09: a RECREATED gluetun has a new container id, and restart fails with "joining network namespace
# of container: No such container" (seen after a compose up of gluetun). Then recreate them through compose.
if ! docker restart "${stale[@]}"; then
  echo "$(date -Is) restart failed (gluetun was recreated) -> compose recreate"
  /home/user/bin/dc-stack up -d --no-deps --force-recreate "${stale[@]}"
fi
'''
assert s.endswith(old), "tail changed"
open(p, "w").write(s[:-len(old)] + new)
print("patched")
