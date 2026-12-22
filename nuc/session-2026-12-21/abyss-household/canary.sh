#!/bin/bash
# canary.sh - proof that abyss-direct keeps nothing on disk or in logs (Jason 12-21 approved the root grep).
# Sends 2 MB holding a unique marker straight to abyss-direct (127.0.0.1:8310, proxy secret read from the
# container env into a variable, never printed), takes it once, then greps swap, /var/lib/docker, /var/log and
# the homelab log folders for the marker and the send id, as root in a throwaway read-only container.
# Prints counts only.
set -u
C=nuc-homelab-abyss-direct-1
S=$(docker exec $C printenv ABYSS_PROXY_SECRET)
M="ABYSS-DIRECT-CANARY-$(head -c8 /dev/urandom | od -An -tx1 | tr -d ' \n')"
T=$(mktemp -d)
python3 - "$M" "$T" <<'PY'
import hashlib, secrets, sys
m, t = sys.argv[1], sys.argv[2]
open(t + "/blob", "wb").write((m + "\n").encode() * (2 * 1048576 // (len(m) + 1)))
h = secrets.token_bytes(32)
open(t + "/h", "w").write(h.hex())
open(t + "/hs", "w").write(hashlib.sha256(h).hexdigest())
PY
H=(-H "X-Abyss-Proxy: $S" -H "X-Auth-Email: canary@test.invalid" -H "Origin: https://abyss.example.com")
P=(-H "Origin: https://abyss.example.com" -H "Content-Type: application/json")
SZ=$(stat -c %s "$T/blob")
ID=$(curl -s "${H[@]}" -H "Content-Type: application/json" -d "{\"total\":$SZ,\"proof_sha\":\"$(cat "$T/hs")\"}" \
     http://127.0.0.1:8310/api/dsend/start | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
curl -s -o /dev/null -w "put %{http_code}\n" "${H[@]}" -X PUT --data-binary @"$T/blob" "http://127.0.0.1:8310/api/dsend/$ID?offset=0"
curl -s -o /dev/null -w "finish %{http_code}\n" "${H[@]}" -X POST "http://127.0.0.1:8310/api/dsend/$ID/finish"
curl -s -o "$T/got" -w "take %{http_code}\n" "${P[@]}" -d "{\"proof\":\"$(cat "$T/h")\"}" "http://127.0.0.1:8310/api/d/$ID/take"
cmp -s "$T/blob" "$T/got" && echo "bytes back: same" || echo "bytes back: DIFFERENT"
curl -s -o /dev/null -w "second take %{http_code}\n" "${P[@]}" -d "{\"proof\":\"$(cat "$T/h")\"}" "http://127.0.0.1:8310/api/d/$ID/take"
shred -u "$T/blob" "$T/got" "$T/h" "$T/hs"; rmdir "$T"
sync
echo "docker diff lines: $(docker diff $C | wc -l)"
echo "container log hits: $(docker logs $C 2>&1 | grep -c -e "$M" -e "$ID")"
# Patterns go in over stdin into a RAM tmpfs, so they never land in the scan container's config or layer.
# Every file is streamed in 64 MB chunks by Python (GNU grep reads binary files as giant "lines" and was OOM-killed on
# swap and in /var/lib/docker; BusyBox grep crawled for 20+ min). Counts only. One filesystem per folder.
printf '%s\n%s\n' "$M" "$ID" | docker run -i --rm --network none --read-only --tmpfs /p -u 0 -v /:/host:ro \
  --entrypoint sh python:3.12-slim -c '
  cat > /p/pat; echo "patterns: $(wc -l < /p/pat)"
  python3 -c "
import os, stat
pats = [l.encode() for l in open(\"/p/pat\").read().split() if l]
keep = max(map(len, pats)) - 1
def scan(path):
    hits = 0; tail = b\"\"
    with open(path, \"rb\") as f:
        while True:
            c = f.read(64 << 20)
            if not c: return hits
            buf = tail + c; hits += sum(buf.count(p) for p in pats); tail = buf[-keep:]
print(\"swap.img hits:\", scan(\"/host/swap.img\"), \"(8 GB)\")
for top in (\"/host/var/lib/docker\", \"/host/var/log\", \"/host/home/user/nuc-homelab/web/logs\", \"/host/home/user/nuc-homelab/logs\"):
    files = hit = err = 0; mb = 0
    if not os.path.isdir(top): print(top[5:], \"missing\"); continue
    dev = os.stat(top).st_dev   # stay on this filesystem: skip merged overlay mounts and container /proc (12-21: pagemap)
    for d, dirs, names in os.walk(top):
        dirs[:] = [x for x in dirs if os.lstat(os.path.join(d, x)).st_dev == dev]
        for n in names:
            p = os.path.join(d, n)
            try:
                st = os.lstat(p)
                if not stat.S_ISREG(st.st_mode): continue
                files += 1; mb += st.st_size >> 20
                if scan(p): hit += 1
            except OSError:
                err += 1
    print(top[5:], \"files:\", files, \"MB:\", mb, \"files with a hit:\", hit, \"unreadable:\", err)
"
'
echo "marker length ${#M}, id length ${#ID}"
