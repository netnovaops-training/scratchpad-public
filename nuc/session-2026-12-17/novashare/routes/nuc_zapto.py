"""12-17: NUC -> PC hops use the private name pc.home.arpa instead of the dead example.org. Edits in place (caddy-nuc follows the inode)."""
p = "/home/user/nuc-homelab/web/Caddyfile.nuc"
s = open(p, encoding="utf-8").read()
n = s.count("header_up Host example.org") + s.count("tls_server_name example.org")
s = s.replace("header_up Host example.org", "header_up Host pc.home.arpa").replace(
    "tls_server_name example.org", "tls_server_name pc.home.arpa")
with open(p, "r+", encoding="utf-8") as f:
    f.seek(0); f.write(s); f.truncate()
print("replaced", n)
