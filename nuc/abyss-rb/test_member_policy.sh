#!/bin/sh
# test_member_policy.sh (Abyss Stream, 2026-11-24): proves the member's Chromium policies, against fake hosts on a
# throwaway internal network, with a CONTROL run where the policy folder is hidden (tmpfs over it).
#   sh test_member_policy.sh            (on the NUC, after `docker build -t abyssrb-sb-member .`)
# Checks: (1) the allowed host is reached; (2) another host on the same network is never requested (URLBlocklist);
# (3) a download is refused (DownloadRestrictions 3); (4) remote debugging is refused (DeveloperToolsAvailability 2);
# (5) no internet from a hardened member. The control run must show (2) and (3) DO happen without the policy,
# so the checks can fail. Both runs make ~/Downloads first (without it Chromium writes nothing even with no policy;
# seen 2026-11-24) and use the same flags; a download counts as written if got.bin or Chromium's pending
# "Unconfirmed *.crdownload" file appears. Prints PASS/FAIL; exit 1 if any fail. Cleans up its own containers and network.
IMG=abyssrb-sb-member
NET=abyssrb-policytest
FAILS=0
ok() { echo "PASS $1"; }
bad() { echo "FAIL $1"; FAILS=$((FAILS + 1)); }
SRV='import http.server,sys
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        print("GOT",self.path,flush=True)
        b=b"<html><body>page</body></html>" if self.path!="/dl" else b"DOWNLOADED-BYTES"
        self.send_response(200)
        self.send_header("Content-Type","text/html" if self.path!="/dl" else "application/octet-stream")
        if self.path=="/dl": self.send_header("Content-Disposition","attachment; filename=got.bin")
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
http.server.ThreadingHTTPServer(("0.0.0.0",8300),H).serve_forever()'
HARD="--read-only --tmpfs /tmp:uid=1000,gid=1000,mode=1777 --cap-drop ALL --security-opt no-new-privileges:true --memory 512m --cpus 1 --pids-limit 256"
KIOSK='mkdir -p /tmp/.X11-unix /tmp/rb/home/Downloads; Xvfb :1 -screen 0 800x600x24 -nolisten tcp 2>/dev/null & sleep 2;
HOME=/tmp/rb/home DISPLAY=:1 /usr/lib/chromium/chromium --no-sandbox $2 --no-first-run --disable-gpu --disable-dev-shm-usage --user-data-dir=/tmp/rb/p "$1" >/dev/null 2>&1 &
sleep 12; find /tmp/rb -name "got.bin*" -o -name "Unconfirmed*" -o -name "*.crdownload" 2>/dev/null | head -1'

cleanup() { docker rm -f rbpt-abyss rbpt-other rbpt-m >/dev/null 2>&1; docker network rm $NET >/dev/null 2>&1; }
cleanup
docker network create --internal $NET >/dev/null
docker run -d --name rbpt-abyss --network $NET --network-alias abyss --entrypoint python3 $IMG -c "$SRV" >/dev/null
docker run -d --name rbpt-other --network $NET --network-alias other --entrypoint python3 $IMG -c "$SRV" >/dev/null
sleep 2
run() {  # $1 = extra docker args, $2 = url, $3 = chromium mode flags; prints the downloaded file path if any
  docker run --rm --name rbpt-m --network $NET $HARD $1 --entrypoint sh $IMG -c "$KIOSK" sh "$2" "${3:---kiosk --incognito}"
}
# The download checks run Chromium WITHOUT --kiosk --incognito in both runs: with them, nothing was written even
# with no policy (2026-11-24), so the control could not show that the policy is what blocks. Same flags both runs.
PLAIN="--window-size=800,600"
# ---- with the policy (the real image)
dl=$(run "" http://abyss:8300/dl "$PLAIN")
docker logs rbpt-abyss 2>&1 | grep -q "GOT /dl" && ok "policy: allowed host abyss:8300 is reached" || bad "policy: allowed host not reached"
[ -z "$dl" ] && ok "policy: download refused (no got.bin written)" || bad "policy: a download was written ($dl)"
run "" http://other:8300/blocked >/dev/null
docker logs rbpt-other 2>&1 | grep -q "GOT /blocked" && bad "policy: other host was requested" || ok "policy: other host never requested (URLBlocklist *)"
rd=$(docker run --rm $HARD --network $NET --entrypoint sh $IMG -c 'mkdir -p /tmp/h; HOME=/tmp/h timeout 20 /usr/lib/chromium/chromium --headless=new --no-sandbox --disable-gpu --user-data-dir=/tmp/p --remote-debugging-port=9222 about:blank >/tmp/o 2>&1 & sleep 8; wget -q -T 3 -O- http://127.0.0.1:9222/json/version >/dev/null 2>&1 && echo OPEN; grep -o "DevTools remote debugging is disallowed by the system admin" /tmp/o | head -1')
case "$rd" in *OPEN*) bad "policy: remote debugging port answered" ;; *disallowed*) ok "policy: remote debugging refused ('disallowed by the system admin')" ;; *) bad "policy: remote debugging result unclear: $rd" ;; esac
net=$(docker run --rm $HARD --network $NET --entrypoint sh $IMG -c 'wget -q -T 4 -O- http://1.1.1.1 >/dev/null 2>&1 && echo NET; wget -q -T 4 -O- https://example.com >/dev/null 2>&1 && echo NET')
[ -z "$net" ] && ok "no internet from a member on an internal network" || bad "a member reached the internet"
# ---- CONTROL: the policy folder hidden -> the same actions must succeed, else the checks above prove nothing
docker rm -f rbpt-other >/dev/null; docker run -d --name rbpt-other --network $NET --network-alias other --entrypoint python3 $IMG -c "$SRV" >/dev/null; sleep 2
dl=$(run "--tmpfs /etc/chromium/policies/managed" http://abyss:8300/dl "$PLAIN")
[ -n "$dl" ] && ok "control (no policy): the same download IS written" || bad "control: no download even without the policy (check is not meaningful)"
run "--tmpfs /etc/chromium/policies/managed" http://other:8300/blocked >/dev/null
docker logs rbpt-other 2>&1 | grep -q "GOT /blocked" && ok "control (no policy): the other host IS requested" || bad "control: other host not requested even without the policy"
cleanup
[ $FAILS -eq 0 ] && echo "ALL PASS" || echo "SOME FAILED"
[ $FAILS -eq 0 ]
