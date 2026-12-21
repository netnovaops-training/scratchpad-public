#!/bin/bash
# 2026-12-08: door 8556 (PC -> Gitea) must strip X-Webauth-* like the /git block (Caddyfile.nuc ~1660):
# Gitea trusts X-Webauth-User as identity, so without this the PC could act as any user. Token auth still works.
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/nuc-homelab/web/Caddyfile.nuc.bak-pc-door-gitea-strip-20261208
st() { for h in music drop abyss grab; do printf "%s %s\n" $h "$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $h.example.com" http://127.0.0.1:8545/)"; done
       for p in 8551 8552 8553 8555 8556 8557; do printf "door%s %s\n" $p "$(curl -s -o /dev/null -w '%{http_code}' http://100.64.0.10:$p/)"; done; }
cp -p "$F" "$B"; st > /tmp/gs_before.txt
python3 - "$F" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = "\thandle @pc {\n\t\treverse_proxy 127.0.0.1:3000\n\t}\n"
new = ("\thandle @pc {\n\t\t# Gitea trusts X-Webauth-User as identity: never pass it from the PC (token auth only).\n"
       "\t\treverse_proxy 127.0.0.1:3000 {\n\t\t\theader_up -X-Webauth-User\n\t\t\theader_up -X-Webauth-Email\n"
       "\t\t\theader_up -X-Webauth-Fullname\n\t\t}\n\t}\n")
assert s.count(old) == 1, "pattern"
with open(p, "r+") as f:
    f.seek(0); f.write(s.replace(old, new)); f.truncate()
print("edited")
PY
if ! docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/gs_val.txt 2>&1; then
  grep -i error /tmp/gs_val.txt | tail -3; cat "$B" > "$F"; echo "VALIDATE FAILED - restored"; exit 1; fi
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1 | grep -v -i "not formatted" | tail -1
sleep 3; st > /tmp/gs_after.txt; paste /tmp/gs_before.txt /tmp/gs_after.txt
if ! diff /tmp/gs_before.txt /tmp/gs_after.txt >/dev/null; then
  cat "$B" > "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile; echo "CHANGED - rolled back"; exit 1; fi
echo OK
