#!/bin/bash
# music.: also pass /auth/login and /api/* straight to Navidrome (2026-12-08). Navidrome-native phone apps log in
# with POST /auth/login and then call /api/* with Navidrome's own JWT; behind forward_auth they got a 303 to the
# house sign-in and showed "check your credentials". Navidrome authenticates both itself (login rate limit 5/20 s).
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/nuc-homelab/web/Caddyfile.nuc.bak-music-app-20261208
HOSTS="music drop abyss grab"
st() { for h in $HOSTS; do printf "%s %s\n" $h "$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $h.example.com" http://127.0.0.1:8545/)"; done
       printf "music-login %s\n" "$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: music.example.com' -H 'Content-Type: application/json' -d '{"username":"nobody@example.invalid","password":"x"}' http://127.0.0.1:8545/auth/login)"
       printf "music-api %s\n" "$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: music.example.com' http://127.0.0.1:8545/api/song)"; }
cp -p "$F" "$B"; st > /tmp/ma_before.txt
python3 - "$F" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = "\t# Subsonic API: phone apps (Symfonium, Tempo, DSub). Navidrome checks user + salted token on every request.\n\thandle /rest/* {\n"
new = ("\t# Phone apps: /rest/* = Subsonic API (user + salted token per request); /auth/login + /api/* = Navidrome's own\n"
       "\t# API (password login, rate limited, then its own JWT). Navidrome authenticates all three itself (2026-12-08).\n"
       "\t@nd_selfauth path /rest/* /auth/login /api/*\n\thandle @nd_selfauth {\n")
assert s.count(old) == 1, "pattern"
with open(p, "r+") as f:
    f.seek(0); f.write(s.replace(old, new)); f.truncate()
print("edited")
PY
if ! docker exec caddy-nuc caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/ma_val.txt 2>&1; then
  grep -i error /tmp/ma_val.txt | tail -3; cat "$B" > "$F"; echo "VALIDATE FAILED - restored"; exit 1; fi
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1 | grep -v -i "not formatted" | tail -1
sleep 3; st > /tmp/ma_after.txt; paste /tmp/ma_before.txt /tmp/ma_after.txt
if ! diff <(grep -v "^music-" /tmp/ma_before.txt) <(grep -v "^music-" /tmp/ma_after.txt) >/dev/null; then
  cat "$B" > "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile; echo "OTHER HOSTS CHANGED - rolled back"; exit 1; fi
echo OK
