"""T1080 (2026-11-28): Cloudflare Tunnel for example.com, step 1. Run on COPIES: patch_tunnel.py compose Caddyfile refs
- compose: cloudflared service (host network, outbound only, profile "tunnel" until the token is in Pass)
- Caddyfile: test.example.com on 127.0.0.1:8545 (plain http, localhost only: the tunnel carries it encrypted)
- secrets.refs: CLOUDFLARE_TUNNEL_TOKEN reference (never the value)"""
import pathlib
import sys

compose, caddy, refs = (pathlib.Path(a) for a in sys.argv[1:4])

s = compose.read_text()
anchor = "\n  auth-nuc:\n"
assert s.count(anchor) == 1 and "cloudflared:" not in s
s = s.replace(anchor, '''
  cloudflared:
    # T1080 (2026-11-28): the front door for example.com. Dials OUT to Cloudflare (no open ports on the router);
    # Cloudflare sends visitors of the public hostnames set on the tunnel's dashboard page back through it. Host
    # network so it reaches Caddy's localhost-only listener (127.0.0.1:8545, see Caddyfile.nuc). The token comes
    # from Proton Pass through ~/bin/dc (secrets.refs), never a file. Profile "tunnel": off until the token is in
    # Pass; then `~/bin/dc --profile tunnel up -d cloudflared`. Pinned (2026.11.0, 16 days old on 2026-11-28).
    image: cloudflare/cloudflared:2026.11.0
    profiles: ["tunnel"]
    restart: unless-stopped
    network_mode: host
    command: ["tunnel", "--no-autoupdate", "run"]
    environment:
      - TUNNEL_TOKEN=${CLOUDFLARE_TUNNEL_TOKEN:-}
    read_only: true
    security_opt: ["no-new-privileges:true"]
    cap_drop: ["ALL"]
''' + anchor[1:])
compose.write_text(s)

c = caddy.read_text()
assert "test.example.com" not in c
c += '''
# =============================================================================
#  T1080 (2026-11-28): example.com through Cloudflare Tunnel, step 1: a test page only.
#  Localhost-only plain http on 8545: nothing new on the router; the tunnel (cloudflared, host network)
#  carries it encrypted to Cloudflare, which serves https://test.example.com. Your sister opens it from
#  home and from base: if it loads, the .com gets past the filters that block duckdns/zapto names.
# =============================================================================
http://test.example.com:8545 {
	bind 127.0.0.1
	header Content-Type "text/html; charset=utf-8"
	header Cache-Control "no-store"
	respond "<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'><title>It works</title><body style='font:20px/1.5 system-ui;max-width:520px;margin:15vh auto;padding:0 20px;background:#07050d;color:#f1ecff'><h1 style='font-weight:600'>It works.</h1><p>If you can read this, example.com gets through from where you are.</p><p style='color:#bdb3da'>Tell Jason which network you are on (home Wi-Fi, base, phone data).</p>" 200
}
'''
caddy.write_text(c)

r = refs.read_text()
if "CLOUDFLARE_TUNNEL_TOKEN" not in r:
    r = r.rstrip("\n") + "\n# T1080 (2026-11-28): Cloudflare Tunnel token for cloudflared (the long eyJ... string, field Secret)\n" \
        "CLOUDFLARE_TUNNEL_TOKEN=pass://API keys/Cloudflare tunnel token (NUC)/Secret\n"
    refs.write_text(r)
print("tunnel patched")
