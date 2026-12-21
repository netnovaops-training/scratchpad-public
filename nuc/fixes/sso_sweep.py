"""SSO link sweep (fixes4 item 4, 2026-11-24). Run on the NUC: python3 sso_sweep.py [Caddyfile]

Lists every route in Caddyfile.nuc that sits behind the household sign-in (forward_auth to
127.0.0.1:8113): each site whose block uses it, and each handle/handle_path on the main host.
For each route it probes the reverse_proxy upstream directly (or checks the static root exists)
and prints one TSV line: host, path, upstream, upstream status. Public 303 checks run from the
PC (sso_public.py) with the list this writes to /tmp/sso_routes.tsv.
Never prints header values: only directive targets (addresses and folders)."""
import os
import re
import subprocess
import sys

CF = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/nuc-homelab/web/Caddyfile.nuc")
lines = [l.rstrip("\n") for l in open(CF)]


def strip_comment(l):
    return "" if l.lstrip().startswith("#") else re.sub(r"\s+#.*$", "", l)


# split into top-level blocks
blocks, cur, depth = [], None, 0
for l in lines:
    c = strip_comment(l)
    if not c.strip():
        continue
    if depth == 0 and c.rstrip().endswith("{"):
        cur = {"head": c.strip()[:-1].strip(), "body": []}
    elif cur is not None:
        cur["body"].append(c)
    depth += c.count("{") - c.count("}")
    if depth == 0 and cur is not None:
        blocks.append(cur)
        cur = None


def sub_blocks(body):
    """Yield (matcher line, text) for depth-1 handle/handle_path/route blocks of a site."""
    out, cur, d = [], None, 0
    for l in body:
        if d == 0 and re.match(r"\s*(handle|handle_path)\b.*\{\s*$", l):
            cur = [l]
        elif cur is not None:
            cur.append(l)
        d += l.count("{") - l.count("}")
        if d == 0 and cur is not None:
            out.append(cur)
            cur = None
    return out


def probe(target):
    if target.startswith("/"):
        return "dir-ok" if os.path.isdir(target.replace("/srv/public", os.path.expanduser("~/nuc-homelab/web/public"), 1)) or os.path.isdir(target) else "dir-missing"
    url = target if target.startswith("http") else "http://" + target
    r = subprocess.run(["curl", "-sk", "-o", "/dev/null", "-m", "6", "-w", "%{http_code}", url + "/"],
                       capture_output=True, text=True)
    return r.stdout or "000"


rows = []
for b in blocks:
    head = b["head"]
    if head.startswith("(") or not re.search(r"[a-z]\.[a-z]", head):
        continue
    host = head.split()[0].split(":")[0].rstrip(",")
    text = "\n".join(b["body"])
    if "127.0.0.1:8113" not in text:
        continue
    for sb in sub_blocks(b["body"]):
        t = "\n".join(sb)
        if "forward_auth 127.0.0.1:8113" not in t:
            continue
        m = re.match(r"\s*(?:handle_path|handle)\s+(\S*)", sb[0])
        path = m.group(1) if m and m.group(1) != "{" else "/"
        ups = re.findall(r"reverse_proxy\s+(\S+)", t)
        roots = re.findall(r"root\s+\*\s+(\S+)", t)
        redirs = re.findall(r"redir\s+\*\s+(\S+)", t)
        targets = [u for u in ups if u != "{"] + roots
        if not targets:
            targets = ["(none:" + ",".join(redirs[:1] or ["respond"]) + ")"]
        for tg in dict.fromkeys(targets):
            st = probe(tg) if not tg.startswith("(") else "-"
            rows.append((host, path, tg, st))

with open("/tmp/sso_routes.tsv", "w") as f:
    for r in rows:
        f.write("\t".join(r) + "\n")
        print("\t".join(r))
