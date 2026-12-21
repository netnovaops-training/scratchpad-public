"""patch_compose.py - put gitea-proxy on tickets-net in docker-compose.yml (P2-OPS-tickets-app-cannot-reach-gitea-gitea).
Run on the NUC in ~/nuc-homelab. Refuses if the text it expects is not there exactly once."""
p = "docker-compose.yml"
s = open(p).read()
a = """    # Gitea door they can reach is this sidecar, which blanks X-Webauth-User for them. Never put gitea itself
    # on ci_scan: Gitea trusts that header from anyone (see app-sso header-trust notes).
    networks: [default, ci_scan]
"""
b = """    # Gitea door they can reach is this sidecar, which blanks X-Webauth-User for them. Never put gitea itself
    # on ci_scan: Gitea trusts that header from anyone (see app-sso header-trust notes).
    # tickets-net (2026-12-06, P2-OPS-tickets-app-cannot-reach-gitea-gitea): the tickets container (docker run, only
    # on tickets-net) calls http://nuc-homelab-gitea-proxy-1/api/v1 with its own token. WAS a hand-made
    # `docker network connect tickets-net ...`, lost when both restarted 18:46 UTC 12-06 ("Couldn't reach Gitea").
    # Its gateway 172.26.0.1 is NOT in the nginx trust map, so tickets gets a blank X-Webauth-User (token auth only).
    # gw_priority pins the host's 127.0.0.1:3000 traffic (Caddy) to the ci_scan gateway 10.250.250.1, which nginx
    # trusts (proxy log 12-06: host traffic already arrives from 10.250.250.1); with a 3rd network Docker could
    # otherwise pick 172.26.0.1 and blank the sign-in header.
    networks:
      default: {}
      ci_scan: {gw_priority: 1}
      tickets-net: {}
"""
assert s.count(a) == 1, "gitea-proxy networks line not found"
s = s.replace(a, b)
a = """  logging_default:
    external: true
"""
assert s.count(a) == 1, "logging_default not found"
s = s.replace(a, a + """  tickets-net:   # made by the tickets container (docker run), see gitea-proxy
    name: tickets-net
    external: true
""")
open(p, "w").write(s)
print("patched")
