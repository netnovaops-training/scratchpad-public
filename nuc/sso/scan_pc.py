"""Report PC files holding any old OIDC client secret: path + client ids, never values.

Old secrets are read into memory over ssh from a NUC file (argv[1], a remote path).
Remaining args: local roots to walk.
"""
import json, os, subprocess, sys

raw = subprocess.run(["ssh", "server@100.64.0.10", "cat", sys.argv[1]],
                     capture_output=True, text=True, check=True).stdout
env = {}
for line in raw.splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        env[k] = v
sec = {c["id"].split("-3291")[0]: c["secret"].encode()
       for c in json.loads(env["OIDC_CLIENTS"]) if c.get("secret")}
n = 0
hits = {}
for root in sys.argv[2:]:
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "node_modules", "target", ".venv", "__pycache__")]
        for f in fn:
            p = os.path.join(dp, f)
            try:
                if os.path.getsize(p) > 200_000_000:
                    continue
                b = open(p, "rb").read()
            except Exception:
                continue
            n += 1
            m = [k for k, s in sec.items() if s in b]
            if m:
                hits[p] = m
print("secrets loaded", len(sec), "files scanned", n)
for p, m in sorted(hits.items()):
    print(p, ",".join(m))
