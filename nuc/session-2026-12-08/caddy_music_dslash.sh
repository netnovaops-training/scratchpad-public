#!/bin/bash
# music.: collapse leading double slashes (2026-12-08). An app with server URL ".../" sends //rest/ping.view;
# Navidrome answered that with 302 /app/ and the app said "check your credentials".
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/nuc-homelab/web/Caddyfile.nuc.bak-music-dslash-20261208
t() { curl -s -o /dev/null -w '%{http_code}' -H 'Host: music.example.com' "http://127.0.0.1:8545$1"; }
st() { for h in music drop abyss grab; do printf "%s %s\n" $h "$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $h.example.com" http://127.0.0.1:8545/)"; done
       echo "music-//rest $(t '//rest/ping.view?f=json')"; echo "music-/rest $(t '/rest/ping.view?f=json')"; }
cp -p "$F" "$B"; st > /tmp/ds_before.txt
python3 - "$F" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = "(site_music) {\n\theader X-Robots-Tag \"noindex, nofollow\"\n"
new = ("(site_music) {\n\t# Apps whose server URL ends in \"/\" send //rest/...: collapse to one slash (2026-12-08).\n"
       "\turi path_regexp ^/{2,} /\n\theader X-Robots-Tag \"noindex, nofollow\"\n")
assert s.count(old) == 1, "pattern"
with open(p, "r+") as f:
    f.seek(0); f.write(s.replace(old, new)); f.truncate()
print("edited")
PY
if ! docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/ds_val.txt 2>&1; then
  grep -i error /tmp/ds_val.txt | tail -3; cat "$B" > "$F"; echo "VALIDATE FAILED - restored"; exit 1; fi
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1 | grep -v -i "not formatted" | tail -1
sleep 3; st > /tmp/ds_after.txt; paste /tmp/ds_before.txt /tmp/ds_after.txt
if ! diff <(grep -v "^music-//" /tmp/ds_before.txt) <(grep -v "^music-//" /tmp/ds_after.txt) >/dev/null; then
  cat "$B" > "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile; echo "CHANGED - rolled back"; exit 1; fi
echo OK
