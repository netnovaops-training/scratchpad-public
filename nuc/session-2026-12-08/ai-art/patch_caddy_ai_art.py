"""patch_caddy_ai_art.py - add /ai-art/ to Caddyfile.nuc as a copy of the /documents block (sign-in + owner check +
file_server). 2026-12-08. Prints no addresses. Writes in place (same inode: the file is bind-mounted into caddy-nuc).
Run on the NUC: python3 patch_caddy_ai_art.py ~/nuc-homelab/web/Caddyfile.nuc"""
import re
import sys

p = sys.argv[1]
s = open(p).read()
assert "/ai-art" not in s, "already has /ai-art"
m = re.search(r"\n\thandle_path /documents/\* \{\n.*?\n\t\}\n", s, re.S)
assert m, "documents block not found"
block = m.group(0)
assert block.count("forward_auth") == 1 and "@not_owner" in block and "root * /srv/public/documents" in block
new = block.replace("handle_path /documents/*", "handle_path /ai-art/*").replace(
    "root * /srv/public/documents", "root * /srv/public/ai-art")
new = ("\n\t# --- ai-art (added 2026-12-08) --- Jason's AI art, one page built by ~/nuc-homelab/bin/build_ai_art.py.\n"
       "\t# Same sign-in + owner check as /documents. Without this block the catch-all served the folder to anyone\n"
       "\t# (found 12-08: it was public ~2 min before this block existed).\n"
       "\tredir /ai-art /ai-art/ 308" + new)
s = s[:m.end()] + new + s[m.end():]
with open(p, "r+") as f:
    f.seek(0)
    f.write(s)
    f.truncate()
print("added /ai-art block,", new.count("\n"), "lines")
