#!/bin/bash
# 2026-12-08: door 8557 (PC -> Prometheus) read-only. Prometheus runs with --web.enable-lifecycle, so a POST to
# /-/quit would stop it. Only GET/HEAD from the PC, and never /-/*. Same validate/diff/rollback shape.
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/nuc-homelab/web/Caddyfile.nuc.bak-pc-door-prom-ro-20261208
st() { for h in music drop abyss grab; do printf "%s %s\n" $h "$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $h.example.com" http://127.0.0.1:8545/)"; done
       for p in 8551 8552 8553 8555 8556 8557; do printf "door%s %s\n" $p "$(curl -s -o /dev/null -w '%{http_code}' http://100.64.0.10:$p/)"; done; }
cp -p "$F" "$B"; st > /tmp/pr_before.txt
cat > /tmp/pr_edit.py <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = "\t@pc remote_ip 100.92.184.4/32\n\thandle @pc {\n\t\treverse_proxy 127.0.0.1:9090\n"
new = ("\t# Read-only: Prometheus runs with --web.enable-lifecycle, so /-/quit must never pass. GET/HEAD only.\n"
       "\t@pc {\n\t\tremote_ip 100.92.184.4/32\n\t\tmethod GET HEAD\n\t\tnot path /-/*\n\t}\n"
       "\thandle @pc {\n\t\treverse_proxy 127.0.0.1:9090\n")
assert s.count(old) == 1, "pattern"
with open(p, "r+") as f:
    f.seek(0); f.write(s.replace(old, new)); f.truncate()
print("edited")
PY
python3 /tmp/pr_edit.py "$F" || exit 1
if ! docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/pr_val.txt 2>&1; then
  grep -i error /tmp/pr_val.txt | tail -3; cat "$B" > "$F"; echo "VALIDATE FAILED - restored"; exit 1; fi
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1 | grep -v -i "not formatted" | tail -1
sleep 3; st > /tmp/pr_after.txt; paste /tmp/pr_before.txt /tmp/pr_after.txt
if ! diff /tmp/pr_before.txt /tmp/pr_after.txt >/dev/null; then
  cat "$B" > "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile; echo "CHANGED - rolled back"; exit 1; fi
echo OK
