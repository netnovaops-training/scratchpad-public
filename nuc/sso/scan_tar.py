"""Read a tar stream on stdin; print member names holding an old OIDC secret (client ids only)."""
import json,sys,tarfile
env={}
for l in open("/home/user/archive/2026-11-24/oidc-rotate/auth.nuc.env"):
    l=l.rstrip("\n")
    if "=" in l and not l.lstrip().startswith("#"):
        k,v=l.split("=",1); env[k]=v
sec={c["id"].split("-3291")[0]:c["secret"].encode() for c in json.loads(env["OIDC_CLIENTS"]) if c.get("secret")}
n=0
with tarfile.open(fileobj=sys.stdin.buffer,mode="r|") as t:
    for m in t:
        if not m.isfile() or m.size>300_000_000: continue
        b=t.extractfile(m).read(); n+=1
        hit=[k for k,s in sec.items() if s in b]
        if hit: print(sys.argv[1], m.name, ",".join(hit))
print(sys.argv[1],"members scanned",n)
