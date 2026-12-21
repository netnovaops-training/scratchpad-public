#!/usr/bin/env bash
# T1023 step 4 behavior test: sandbox Caddyfile in front of a header-echo server named "abyss".
set -uo pipefail
N=t1023echo
docker network create $N >/dev/null
cat > /tmp/t1023_echo.py <<'PY'
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        b = (self.headers.get('X-Auth-Email') or '-').encode()
        self.send_response(200); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
HTTPServer(('0.0.0.0', 8300), H).serve_forever()
PY
docker run -d --rm --name abyss --network $N -v /tmp/t1023_echo.py:/e.py:ro python:3.12-slim python /e.py >/dev/null 2>&1 \
  || docker run -d --rm --name abyss --network $N -v /tmp/t1023_echo.py:/e.py:ro python:3-alpine python /e.py >/dev/null
pass=0; fail=0
for d in abyss-links abyss-shares; do
  docker run -d --rm --name t1023caddy --network $N -e ABYSS_PROXY_SECRET=x -p 127.0.0.1:18399:80 \
    -v ~/sandbox/$d/Caddyfile.sandbox:/etc/caddy/Caddyfile:ro caddy:2.11.4 >/dev/null
  sleep 2
  for case in "/api/owner-pin keep" "/api/owner-pin/set keep" "/new keep" "/api/album/list keep" "/v/abc strip" "/api/items/x strip" "/api/a/x strip" "/rb/x strip"; do
    set -- $case
    got=$(curl -s -H 'X-Auth-Email: pw@example.test' http://127.0.0.1:18399$1)
    want=$([ $2 = keep ] && echo pw@example.test || echo -)
    if [ "$got" = "$want" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL $d $1 got=$got want=$want"; fi
  done
  docker rm -f t1023caddy >/dev/null
done
docker rm -f abyss >/dev/null; docker network rm $N >/dev/null
echo "echo test: $pass pass, $fail fail"
