#!/bin/bash
# caddy_music_share.sh - NUC, 12-11 (Jason: option 2, share from Navsonic): open music.example.com/share/* without
# the house sign-in (Navidrome share links; Navidrome itself checks the share id and expiry). Everything else stays gated.
# Recipe: cp -p backup (chmod 600), edit a /tmp copy, docker cp + caddy validate, cat > in place (keeps the inode),
# reload, status checks, automatic rollback if any check is wrong.
set -u
F=/home/user/nuc-homelab/web/Caddyfile.nuc
B=/home/user/archive/2026-12-11/Caddyfile.nuc.before-music-share
mkdir -p /home/user/archive/2026-12-11
cp -p "$F" "$B" && chmod 600 "$B"
python3 - "$F" /tmp/Caddyfile.share <<'EOF'
import sys
src = open(sys.argv[1]).read()
anchor = "\t# Phone apps: /rest/* = Subsonic API (user + salted token per request);"
assert src.count(anchor) == 1 and "@nd_share" not in src
block = (
    "\t# 2026-12-11 (Jason: share from Navsonic): Navidrome share links. ND_ENABLESHARING=true on the Pi; the page, its\n"
    "\t# assets, the stream (/share/s/) and cover art (/share/img/) all live under /share/. Navidrome checks the share id\n"
    "\t# and its expiry itself; X-Auth-Email is stripped above, so this path can never act as a signed-in user.\n"
    "\t@nd_share path /share/*\n"
    "\thandle @nd_share {\n"
    "\t\treverse_proxy 100.64.0.11:4533 {\n"
    "\t\t\timport appproxy\n"
    "\t\t\tflush_interval -1\n"
    "\t\t\ttransport http {\n"
    "\t\t\t\tread_timeout 12h\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\t}\n\n")
open(sys.argv[2], "w").write(src.replace(anchor, block + anchor))
print("edited copy ok")
EOF
docker cp /tmp/Caddyfile.share caddy-nuc:/tmp/Caddyfile.share >/dev/null
docker exec caddy-nuc caddy validate --config /tmp/Caddyfile.share --adapter caddyfile >/tmp/caddy-validate.log 2>&1 \
  || { echo "VALIDATE FAILED"; tail -3 /tmp/caddy-validate.log; exit 1; }
echo "validate ok"
code() { curl -s -o /dev/null -w "%{http_code}" --max-time 20 "$1"; }
before_root=$(code https://music.example.com/); before_home=$(code https://example.com/home/)
cat /tmp/Caddyfile.share > "$F"
docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile >/tmp/caddy-reload.log 2>&1
sleep 3
root=$(code https://music.example.com/); home=$(code https://example.com/home/)
share=$(code "https://music.example.com/share/$1"); asset=$(code "https://music.example.com/share/$2")
api=$(code https://music.example.com/api/song); nope=$(code https://music.example.com/sharex)
echo "root $before_root->$root home $before_home->$home share=$share asset=$asset api=$api /sharex=$nope"
if [ "$root" != "$before_root" ] || [ "$home" != "$before_home" ] || [ "$share" != 200 ] || [ "$asset" != 200 ] \
   || [ "$api" = 200 ] || [ "$nope" = 200 ]; then
  cat "$B" > "$F"; docker exec caddy-nuc caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1
  echo "ROLLED BACK"; exit 1
fi
docker exec caddy-nuc grep -c "@nd_share path /share/\*" /etc/caddy/Caddyfile
echo "APPLIED"
