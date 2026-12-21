"""caddy_lean_cache.py (12-09, P2-UI-tickets-lean-optimize C2): in the /tickets block of Caddyfile.nuc, let the
lean copy's WebP pictures and woff2 fonts be cached 30 days (private); everything else stays no-store.
Edits line 277 IN PLACE (open "w" truncates the same inode; caddy-nuc's bind mount follows the inode)."""
p = "/home/user/nuc-homelab/web/Caddyfile.nuc"
lines = open(p).read().split("\n")
assert lines[276].strip() == 'header Cache-Control "no-store"', "unexpected line 277"
assert "forward_auth 127.0.0.1:8113" in "\n".join(lines[268:276]) and "8788" in "\n".join(lines[276:300]), "not the tickets block"
ind = lines[276][:len(lines[276]) - len(lines[276].lstrip())]
rx = r"^/lean/(img|fonts)/[a-z0-9-]+\.(webp|woff2)$"
lines[276:277] = [
    ind + "# 12-09 lean build (P2-UI-tickets-lean-optimize): the lean copy's pictures and fonts are fixed decor files,",
    ind + "# so the browser may keep them (private) for 30 days. Everything else under /tickets stays no-store.",
    ind + f"@tix_static path_regexp tix_static {rx}",
    ind + f"@tix_nostore not path_regexp tix_nostore {rx}",
    ind + 'header @tix_nostore Cache-Control "no-store"',
    ind + 'header @tix_static Cache-Control "private, max-age=2592000, immutable"',
]
with open(p, "w") as f:
    f.write("\n".join(lines))
print("ok")
