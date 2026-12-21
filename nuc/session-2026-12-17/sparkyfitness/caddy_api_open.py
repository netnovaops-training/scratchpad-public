"""fitness.example.com: let /api/* and /mcp (+ its OAuth discovery file) past the house sign-in
(Jason 12-17: "Yes open /api and /mcp"). The phone app and Claude Code have no house cookie; SparkyFitness checks its
own session or API key on these paths. Pages stay behind sign-in + the fitness grant. In place (inode bind mount)."""
import pathlib
import shutil

F = pathlib.Path.home() / "nuc-homelab/web/Caddyfile.nuc"
shutil.copy2(F, pathlib.Path.home() / "archive/2026-12-17/Caddyfile.nuc.before-fitness-api")
t = F.read_text()
start = t.index("http://fitness.example.com:8545 {")
anchor = "\thandle {\n\t\tforward_auth 127.0.0.1:8113 {"
i = t.index(anchor, start)
add = ("\t# 12-17 Jason: \"open /api and /mcp\": phone app + Claude Code. The app checks its own login / API key here.\n"
       "\t@appapi path /api/* /mcp /mcp/* /.well-known/oauth-protected-resource /.well-known/oauth-protected-resource/*\n"
       "\thandle @appapi {\n\t\treverse_proxy 127.0.0.1:3004\n\t}\n")
if "@appapi path /api/*" not in t[start:start + 2000]:
    t = t[:i] + add + t[i:]
    with open(F, "r+") as f:
        f.seek(0)
        f.write(t)
        f.truncate()
print("ok")
