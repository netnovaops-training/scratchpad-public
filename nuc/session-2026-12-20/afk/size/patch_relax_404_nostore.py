"""12-20 ticket P3-OPS-relax-caddy-do-send-cache-control: relax 404s carried no Cache-Control, so Cloudflare added
max-age=14400 (a missing file was kept 4 h). Errors and the hand-written 404s now say no-store. In place (r+)."""
import os
p = os.path.expanduser("~/nuc-homelab/web/Caddyfile.nuc"); s = open(p).read()
blk = s.index("http://relax.example.com:8545 {"); end = s.index("\n}\n", blk)
b = s[blk:end]
if "handle_errors" in b: print("already"); raise SystemExit
o1 = "\thandle @blocked {\n\t\trespond \"Not found.\" 404\n\t}"
o2 = "\thandle /media/* {\n\t\trespond \"Not found.\" 404\n\t}"
assert b.count(o1) == 1 and b.count(o2) == 1
b = b.replace(o1, "\thandle @blocked {\n\t\theader Cache-Control \"no-store\"\n\t\trespond \"Not found.\" 404\n\t}")
b = b.replace(o2, "\thandle /media/* {\n\t\theader Cache-Control \"no-store\"\n\t\trespond \"Not found.\" 404\n\t}")
b += ("\n\t# 12-20 errors (file_server 404 etc.) say no-store: with no Cache-Control, Cloudflare added max-age=14400 and kept a\n"
      "\t# missing file 4 h (ticket P3-OPS-relax-caddy-do-send-cache-control)\n"
      "\thandle_errors {\n\t\theader Cache-Control \"no-store\"\n\t\trespond \"{err.status_code} {err.status_text}\" {err.status_code}\n\t}")
s = s[:blk] + b + s[end:]
with open(p, "r+") as f: f.write(s); f.truncate()
print("patched")
