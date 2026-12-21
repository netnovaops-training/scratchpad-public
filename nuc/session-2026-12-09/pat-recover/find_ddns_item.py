"""Find vault items whose TITLE mentions No-IP / DDNS. Prints vault + title + field NAMES only, never values. 2026-12-10."""
import json, os, re, subprocess
env = {**os.environ, "PROTON_PASS_KEY_PROVIDER": "fs"}
def run(*a):
    p = subprocess.run(["pass-cli", *a], capture_output=True, text=True, env=env, encoding="utf-8")
    return json.loads(p.stdout) if p.returncode == 0 and p.stdout.strip() else None
SKIP = {"Cards and IDs", "Crypto", "Wifi"}
vs = run("vault", "list", "--output", "json") or []
vs = vs.get("vaults", vs) if isinstance(vs, dict) else vs
pat = re.compile(r"no-?ip|ddns|dyn|msdee", re.I)
for v in vs:
    name = v.get("name") or v.get("title")
    if not name or name in SKIP: continue
    items = run("item", "list", name, "--output", "json") or []
    items = items.get("items", items) if isinstance(items, dict) else items
    for it in items:
        c = it.get("content", it)
        t = c.get("title") or it.get("title") or ""
        if pat.search(t):
            fields = []
            for k in ("username", "email", "password", "urls"):
                if (c.get("content") or {}).get("Login", {}).get(k) not in (None, "", []): fields.append(k)
            for s in (c.get("extra_fields") or []): fields.append(s.get("name"))
            print(f"{name} | {t} | fields: {fields}")
