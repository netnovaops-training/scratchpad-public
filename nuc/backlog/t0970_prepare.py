#!/usr/bin/env python3
"""T0970 step 1 (autopilot 2026-11-17): prepare ~/backlog-page.new for the swap.

Writes .env and fixes backlog.caddy/docker-compose.yml using the values the RUNNING
backlog container still holds (docker inspect), so the rebuilt folder matches what
Caddy sends. Prints only counts and lengths, never the key.

OUTCOME: run once by the to-do autopilot; see the T0970 Review line for the result.
"""
import json
import re
import subprocess
from pathlib import Path

NEW = Path.home() / "backlog-page.new"

env_list = json.loads(subprocess.check_output(
    ["docker", "inspect", "backlog", "--format", "{{json .Config.Env}}"]))
env = dict(e.split("=", 1) for e in env_list)
key = env["BACKLOG_PROXY_KEY"]

# .env: the same values the container was started with (LISTEN = loopback, as before).
env_file = NEW / ".env"
env_file.write_text(
    f"BACKLOG_PROXY_KEY={key}\n"
    f"BACKLOG_OWNERS={env['BACKLOG_OWNERS']}\n"
    "LISTEN=127.0.0.1\n")
env_file.chmod(0o600)

# backlog.caddy: the PC copy holds an older key literal; swap in the live one.
caddy = NEW / "backlog.caddy"
text = caddy.read_text()
new_text, n = re.subn(r'(X-Backlog-Key\s+)"?[^"\s]+"?', lambda m: f'{m.group(1)}"{key}"', text)
caddy.write_text(new_text)
caddy.chmod(0o600)

# compose: restart policy as setup_reboot_window.sh set it on 2026-11-04.
comp = NEW / "docker-compose.yml"
c = comp.read_text()
c, r = re.subn(r'restart: "no".*$', 'restart: unless-stopped   # Jason said go 2026-11-04 (setup_reboot_window.sh)', c, flags=re.M)
comp.write_text(c)

# Does the live Caddyfile carry the same key? (count only)
live = (Path.home() / "nuc-homelab/web/Caddyfile.nuc").read_text()
print(f"env written (key len {len(key)}), caddy key lines replaced: {n}, "
      f"restart lines set: {r}, live Caddyfile has key: {live.count(key)}")
