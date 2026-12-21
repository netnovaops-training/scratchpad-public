"""Report where old OIDC secrets appear: path + client ids only, never values."""
import json,os,sys
env={}
src=sys.argv[1]
for l in open(src):
    l=l.rstrip("\n")
    if "=" in l and not l.lstrip().startswith("#"):
        k,v=l.split("=",1); env[k]=v
cl=json.loads(env["OIDC_CLIENTS"])
sec={c["id"].split("-3291")[0]:c["secret"].encode() for c in cl if c.get("secret")}
roots=sys.argv[2:]
hits={}
n=0
for root in roots:
    for dp,dn,fn in os.walk(root):
        dn[:]=[d for d in dn if d not in(".git","node_modules","proc")]
        for f in fn:
            p=os.path.join(dp,f)
            try:
                if os.path.islink(p) or os.path.getsize(p)>200_000_000: continue
                b=open(p,"rb").read()
            except Exception: continue
            n+=1
            m=[k for k,s in sec.items() if s in b]
            if m: hits[p]=m
print("files scanned",n)
for p,m in sorted(hits.items()): print(p, ",".join(m))
