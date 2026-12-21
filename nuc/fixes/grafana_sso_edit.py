"""Grafana SSO fix (2026-11-24, fixes4). Run on the NUC from ~/nuc-homelab/logging.

Outcome it is for: /grafana showed Grafana's own login page because the sidecar's port moved
to 127.0.0.1:3003 today, so Caddy's requests reached nginx from the Docker gateway instead of
192.168.1.86 and nginx blanked X-Auth-Email. This pins the sidecar on its own network with a
fixed address, trusts that network's gateway in nginx, whitelists the sidecar in Grafana and
turns the login form off.
"""
p = "docker-compose.override.yml"
s = open(p).read()
old = """    ports: !override []
    env_file:
      - .env
"""
new = old + """    # 2026-11-24 (fixes4): SSO only. The login form is off; Grafana signs in whoever
    # X-Auth-Email names, but ONLY from the sidecar's fixed address (GF_AUTH_PROXY_WHITELIST).
    # Anything else on logging_default (loki, prometheus) cannot use the header.
    environment:
      - GF_AUTH_PROXY_WHITELIST=10.251.40.2
      - GF_AUTH_DISABLE_LOGIN_FORM=true
    networks:
      default: {}
      grafana_auth:
        ipv4_address: 10.251.40.3
"""
assert s.count(old) == 1
s = s.replace(old, new)
old2 = """    volumes:
      - ./nuc/grafana-proxy.nginx.conf:/etc/nginx/conf.d/default.conf:ro
"""
new2 = old2 + """    # 2026-11-24 (fixes4): its own small network with a FIXED address, so Grafana whitelists
    # exactly this container (10.251.40.2), and Caddy's loopback connections arrive from this
    # network's gateway (10.251.40.1). See grafana-proxy.nginx.conf.
    networks:
      grafana_auth:
        ipv4_address: 10.251.40.2
"""
assert s.count(old2) == 1
s = s.replace(old2, new2)
s = s.rstrip("\n") + """

networks:
  grafana_auth:
    ipam:
      config:
        - subnet: 10.251.40.0/29
"""
open(p, "w").write(s)

q = "nuc/grafana-proxy.nginx.conf"
t = open(q).read()
o = "    192.168.1.86 $http_x_auth_email;\n"
n = """    # 2026-11-24 (fixes4): the port moved to 127.0.0.1:3003 today, so Caddy (host network)
    # now arrives from the grafana_auth gateway, not 192.168.1.86: the header was blanked and
    # Grafana showed its login page. Only this host can reach 127.0.0.1:3003, so the gateway
    # is trusted; the LAN cannot reach the port at all any more.
    10.251.40.1   $http_x_auth_email;
"""
assert t.count(o) == 1
t = t.replace(o, n)
open(q, "w").write(t)
print("edited")
