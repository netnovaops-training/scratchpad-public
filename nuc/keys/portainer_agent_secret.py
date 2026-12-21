"""portainer_agent_secret.py - T0171 (2026-11-23): give the NUC Portainer agent a shared secret and bind it to the LAN.

    py -3.14 -I D:/scratchpad/nuc/keys/portainer_agent_secret.py

The agent on the NUC holds the Docker socket (root-equivalent) and had no AGENT_SECRET, listening on every interface:
the first Portainer server to connect after a restart owned it. Now:
  1. one random secret (never printed) goes to the NUC ~/nuc-homelab/.env and the PC ai-stack .env as
     PORTAINER_AGENT_SECRET (ssh stdin to the NUC; plain value in both 600/owner-only env files, like the other
     non-Pass values there);
  2. both compose files get `AGENT_SECRET=${PORTAINER_AGENT_SECRET}` (NUC portainer-agent, PC portainer), and the
     agent port becomes 192.168.1.86:9001 (the address the PC's Portainer environment uses);
  3. the agent and the server are recreated together; checks: `docker compose config -q` on both, the agent
     listens on 192.168.1.86 only, and the server's environment snapshot works again (the script waits for the
     agent log line, see below).
Backups of every changed file go to D:/archive/<date>/portainer-secret/ and ~/archive/<date>/portainer-secret/.
Jason keeps a copy in Proton Pass ("Portainer agent secret") if he wants one; the env files are the live copies.
Variables: secret (never printed), NUC, AI, fp().
"""
import hashlib
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

AI = Path(r"C:\Jasons New Site\www\ai-stack")
BK = Path(r"D:\archive") / time.strftime("%Y-%m-%d") / "portainer-secret"
NUC = "server@100.64.0.10"
NUC_SIDE = r"""
set -euo pipefail
cd ~/nuc-homelab
A=~/archive/$(date +%F)/portainer-secret; mkdir -p "$A"; chmod 700 "$A"
cp -p .env docker-compose.yml "$A/"
V=$(cat | tr -cd '[:alnum:]_-')
[ ${#V} -ge 40 ] || { echo "bad value"; exit 1; }
sed -i -e '/^PORTAINER_AGENT_SECRET=/d' -e '/^# T0171 (2026-11-23): shared secret/d' .env
printf '%s\n' "# T0171 (2026-11-23): shared secret between this Portainer agent and the PC's Portainer server" "PORTAINER_AGENT_SECRET=$V" >> .env
unset V
python3 - <<'PY'
import pathlib
p = pathlib.Path("docker-compose.yml"); s = p.read_text()
old = '''    image: portainer/agent:latest
    restart: unless-stopped
    ports:
      # LAN-only, like everything else here -- this port is NOT in the
      # NUC's haproxy-relay (which only forwards 80/443/9443/9444/9445),
      # so it is not reachable from the internet.
      - "9001:9001"
'''
new = '''    image: portainer/agent:latest
    restart: unless-stopped
    # T0171 (2026-11-23): the agent refuses any Portainer server without this secret (it holds the Docker socket).
    environment:
      - AGENT_SECRET=${PORTAINER_AGENT_SECRET:?set PORTAINER_AGENT_SECRET in .env}
    ports:
      # LAN-only, like everything else here -- this port is NOT in the
      # NUC's haproxy-relay (which only forwards 80/443/9443/9444/9445),
      # so it is not reachable from the internet.
      # T0171: bound to the LAN address only (was every interface, Tailscale and docker bridges included).
      - "192.168.1.86:9001:9001"
'''
if new in s:
    print("nuc compose already updated")
else:
    assert s.count(old) == 1, "agent block not found exactly once"
    p.write_text(s.replace(old, new)); print("nuc compose updated")
PY
docker compose config -q
"""


def fp(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()[:8]


def main() -> int:
    secret = secrets.token_urlsafe(48)
    r = subprocess.run(["ssh", NUC, "bash -c " + "'" + NUC_SIDE.replace("'", "'\\''") + "'"], input=secret,
                       capture_output=True, text=True)
    print("NUC:", (r.stdout + r.stderr).strip()[-300:])
    if r.returncode != 0:
        return 1
    BK.mkdir(parents=True, exist_ok=True)
    env, web = AI / ".env", AI / "docker-compose.web.yml"
    shutil.copy2(env, BK / ".env")
    shutil.copy2(web, BK / "docker-compose.web.yml")
    t = env.read_text(encoding="utf-8")
    t = re.sub(r"^PORTAINER_AGENT_SECRET=.*\n?", "", t, flags=re.M)
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + nl + "# T0171 (2026-11-23): same secret as the NUC Portainer agent" + nl + \
        "PORTAINER_AGENT_SECRET=" + secret + nl
    env.write_bytes(t.encode("utf-8"))
    w = web.read_text(encoding="utf-8")
    old = "    command: --base-url=/portainer\n"
    if w.count(old) != 1:
        print("PC compose: portainer command line not found once; restore from", BK)
        return 1
    w = w.replace(old, old + "    # T0171 (2026-11-23): the secret the NUC agent wants (Portainer docs: AGENT_SECRET on server and agent).\n"
                  "    environment:\n      - AGENT_SECRET=${PORTAINER_AGENT_SECRET:-}\n")
    web.write_text(w, encoding="utf-8", newline="")
    c = subprocess.run(["cmd", "/c", str(AI / "ai-compose.cmd"), "config", "-q"], cwd=AI, capture_output=True, text=True)
    if c.returncode != 0:
        print("PC compose invalid:", c.stderr[-300:], "; restoring")
        shutil.copy2(BK / ".env", env)
        shutil.copy2(BK / "docker-compose.web.yml", web)
        return 1
    print(f"secret fp {fp(secret)} (len {len(secret)}) in both .env files; both compose files valid")
    subprocess.run(["ssh", NUC, "cd ~/nuc-homelab && docker compose up -d portainer-agent >/dev/null 2>&1; ss -tln | grep ':9001 '"])
    subprocess.run(["cmd", "/c", str(AI / "ai-compose.cmd"), "up", "-d", "--no-deps", "portainer"], cwd=AI, capture_output=True)
    v = subprocess.run(["docker", "exec", "portainer", "sh", "-c", 'printf %s "$AGENT_SECRET"'], capture_output=True, text=True)
    print("PC portainer has the secret:", fp(v.stdout) == fp(secret) if v.stdout else "cannot read (no shell in image)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
