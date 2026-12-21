#!/bin/sh
# Sandbox test for P2-DB-show-analysis-file-formatted-page-tables step 2. Read-only GETs on 127.0.0.1:18788.
cd ~/sandbox/code-md || exit 1
PYTHONPATH=~/sandbox/code-md:~/learning-src timeout 60 python3 -c "
import sys; sys.path[:0]=['/home/user/sandbox/code-md']
import todo_api as t
from http.server import ThreadingHTTPServer
ThreadingHTTPServer(('127.0.0.1',18788),t.H).serve_forever()" 2>sb.err &
sleep 3
H='X-Auth-Email: user1@example.com'
U=http://127.0.0.1:18788
N=P2-DB-show-analysis-file-formatted-page-tables
C=$(ls ~/nuc-homelab/todo-code | grep '^P[0-3]-' | head -1 | sed 's/\.md$//')
echo "with code file: $C"
curl -s -D h1 -H "$H" "$U/code/$C" -o p1.html; grep -iE '^(HTTP|content-type|content-security)' h1
printf 'tables=%s pre=%s mermaid=%s script=%s\n' $(grep -o '<table>' p1.html | wc -l) $(grep -o '<pre' p1.html | wc -l) $(grep -o 'class="mermaid"' p1.html | wc -l) $(grep -oi '<script' p1.html | wc -l)
curl -s -D h2 -H "$H" "$U/code/$C?raw=1" -o p2.txt; grep -iE '^content-type' h2; head -c 80 p2.txt; echo
curl -s -H "$H" "$U/code/$N" | grep -o '<h1>[^<]*</h1>'
curl -s -o /dev/null -w 'no auth: %{http_code}\n' "$U/code/$N"
curl -s -o /dev/null -w 'bad name: %{http_code}\n' -H "$H" "$U/code/P2-DB-no-such-ticket-xyz"
curl -s -H "$H" "$U/code/" | grep -c '<a href' | sed 's/^/index links: /'
curl -s -H "$H" "$U/old/" | grep -c 'code/"+id+"?raw=1' | sed 's/^/old list uses raw: /'
# every ticket with a code file renders 200 html
bad=0; n=0
for f in ~/nuc-homelab/todo-code/P[0-3]-*.md; do b=$(basename "$f" .md); [ -f ~/nuc-homelab/tickets/$b.md ] || continue; n=$((n+1)); c=$(curl -s -o /dev/null -w '%{http_code}' -H "$H" "$U/code/$b"); [ "$c" = 200 ] || { bad=$((bad+1)); echo "  $b -> $c"; }; done
echo "open tickets with code file: $n, non-200: $bad"
kill %1 2>/dev/null
echo "server stderr lines: $(grep -vc 'GET /' sb.err)"
