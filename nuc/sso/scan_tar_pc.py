"""Read a tar stream from a file (argv[2]); print members holding an old OIDC secret (client ids only).

Old secrets come over ssh from the NUC archive into memory only.
"""
import json, subprocess, sys, tarfile

raw = subprocess.run(["ssh", "server@100.64.0.10", "cat",
                      "/home/user/archive/2026-11-24/oidc-rotate/auth.nuc.env"],
                     capture_output=True, text=True, check=True).stdout
env = dict(l.split("=", 1) for l in raw.splitlines() if "=" in l and not l.lstrip().startswith("#"))
sec = {c["id"].split("-3291")[0]: c["secret"].encode()
       for c in json.loads(env["OIDC_CLIENTS"]) if c.get("secret")}
n = 0
with tarfile.open(sys.argv[2], mode="r") as t:
    for m in t:
        if not m.isfile() or m.size > 300_000_000:
            continue
        b = t.extractfile(m).read()
        n += 1
        hit = [k for k, s in sec.items() if s in b]
        if hit:
            print(sys.argv[1], m.name, ",".join(hit))
print(sys.argv[1], "members scanned", n)
