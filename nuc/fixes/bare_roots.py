"""Bare-root check (fixes4 item 2, 2026-11-24). Run on the NUC: python3 bare_roots.py
For every site in Caddyfile.nuc, ask the upstream its catch-all handle proxies to for "/" and
flag a 404 (the Abyss bug: the home card link landed on {"detail":"Not Found"}).
drop. and go. are skipped (go. root is Shlink by design). Prints host, upstream, status, body start;
bodies are app pages, never config, but are cut to 60 characters anyway."""
import os
import re
import subprocess

CF = os.path.expanduser("~/nuc-homelab/web/Caddyfile.nuc")
txt = [("" if l.lstrip().startswith("#") else re.sub(r"\s+#.*$", "", l)) for l in open(CF)]
site, d, first = None, 0, {}
for l in txt:
    if d == 0 and l.strip().endswith("{") and re.search(r"[a-z]\.[a-z]", l) and not l.strip().startswith("("):
        site = l.strip()[:-1].split()[0].rstrip(",")
    m = re.search(r"reverse_proxy\s+(\S+)", l)
    if site and m and m.group(1) != "{" and "8113" not in m.group(1):
        first[site] = m.group(1)   # last one wins: usually the catch-all handle at the end
    d += l.count("{") - l.count("}")
    if d == 0:
        site = None if not l.strip().endswith("{") else site
for host, up in sorted(first.items()):
    if host.startswith(("drop.", "go.")):
        continue
    url = up if up.startswith("http") else "http://" + up
    hn = host.split(":")[0]
    cmd = ["curl", "-sk", "-m", "6", "-w", "\n%{http_code}", url + "/"]
    if url.startswith("https://"):
        hostpart = url.split("//")[1].split("/")[0]
        cmd = ["curl", "-sk", "-m", "6", "-w", "\n%{http_code}", "--resolve", f"{hn}:443:{hostpart}", f"https://{hn}/"]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    body, _, code = r.stdout.rpartition("\n")
    flag = "  <-- CHECK" if code in ("404", "000", "502") or '"detail"' in body[:80] else ""
    print(f"{host}\t{up}\t{code}\t{body[:60]!r}{flag}")
