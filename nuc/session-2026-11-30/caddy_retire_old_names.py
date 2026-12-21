#!/usr/bin/env python3
"""caddy_retire_old_names.py IN OUT - T1114: drop every old-name (:8543) site block and Caddy's own ACME/TLS ports.

Removes each top-level block whose header line ends in ':8543 {' (duckdns + zapto names; they only 308 to the
.com or served the PC gate, now on :8549) up to its closing '}' in column 0, and the comment lines directly above
it. In the global options: drops http_port 8480, https_port 8543, the ACME email, and adds `auto_https off`
(Cloudflare holds the certificates; every remaining site is plain http on loopback or the tailnet IP). Leaves the
proxy_protocol listener wrapper out too (it existed only for haproxy). Prints what it removed.
OUTCOME 2026-11-30: see T1114 Review in TODO-ALL.md.
"""
import re
import sys

src, dst = sys.argv[1], sys.argv[2]
lines = open(src, encoding="utf-8").read().split("\n")
out, removed, i = [], [], 0
while i < len(lines):
    line = lines[i]
    if re.match(r"^[^\s#].*:8543 \{\s*$", line):
        while out and out[-1].startswith("#"):
            out.pop()
        j = i + 1
        while j < len(lines) and lines[j] != "}":
            j += 1
        removed.append(line.strip(" {"))
        i = j + 1
        continue
    out.append(line)
    i += 1
text = "\n".join(out)

glob_old = re.search(r"\A(.*?)^\{\n(.*?)^\}\n", text, re.S | re.M)
if not glob_old:
    sys.exit("global options block not found; nothing written")
body = glob_old.group(2)
for pat in (r"^\thttp_port 8480\n", r"^\thttps_port 8543\n", r"^\temail \{\$ACME_EMAIL\}\n"):
    body, n = re.subn(pat, "", body, flags=re.M)
    if n != 1:
        sys.exit(f"global line not found once: {pat}; nothing written")
wrap = re.search(r"^\tservers \{\n\t\tlistener_wrappers \{.*?^\t\}\n", body, re.S | re.M)
if wrap:
    body = body.replace(wrap.group(0), "")
body = ("\t# T1114 (2026-11-30): no certificates here any more. Cloudflare terminates TLS for the .com; every site\n"
        "\t# below is plain http on 127.0.0.1 or the tailnet IP. Old names, ports 8480/8543 and haproxy are retired.\n"
        "\tauto_https off\n") + body
text = text[: glob_old.start(2)] + body + text[glob_old.end(2):]
open(dst, "w", encoding="utf-8").write(text)
print(f"removed {len(removed)} old-name blocks: {', '.join(removed)}")
print(f"proxy_protocol wrapper removed: {bool(wrap)}")
