#!/usr/bin/env python3
"""miner_watch.py - every 5 minutes: does anything on the NUC or Pi look like a crypto miner? (2026-12-02)

    python3 ~/hwmon/miner_watch.py           (cron */5, user server)
    python3 ~/hwmon/miner_watch.py --dry     print what it would alert, send nothing, save nothing

Why: ticket P1-SEC-read-docker-socket-proxy-diun-crowdsec. A process that gets Docker control (or any foothold)
usually starts a miner: either a NEW container, or a steady CPU burn. Two checks:
  1. Host CPU over 80 % averaged over 15 minutes (Prometheus node_cpu_seconds_total, hosts nuc and pi).
     The NUC idles near 10 %, the Pi near 4 % (2026-12-02 09:30 read), so 80 % for 15 minutes is far from normal.
  2. A container name on the NUC that is not in ~/hwmon/miner-known-containers.txt (one name per line, # comments).
     The first run writes that file from `docker ps -a`, so only names that appear LATER alert.
     A real new service: add its name to the file and the alert clears on the next run.
Same pattern as hw_watch.py / egress_watch.py: ONLY CHANGES ALERT. A condition mails once when it starts and once
when it clears (state ~/.miner-watch.json). Mail: ~/miner-watch.alert, then ~/learning-src/nuc_alert_mail.py runs at
once (its ~/*.alert glob picks the file up). The ticket said ntfy; the house alert path is this mail, so it uses that.
Prometheus or docker unreadable: change nothing, log one line (no false "cleared").
OUTCOME 2026-12-02: written by autopilot; --dry and the first real run are in the ticket's Review line.
"""
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

H = Path.home()
STATE = H / ".miner-watch.json"
ALERT = H / "miner-watch.alert"
KNOWN = H / "hwmon" / "miner-known-containers.txt"
PROM = "http://127.0.0.1:9090/api/v1/query?query="
CPU_LIMIT = 80.0
DRY = "--dry" in sys.argv


def cpu_by_host() -> dict:
    """15-minute average CPU busy percent per Prometheus host label (nuc, pi)."""
    expr = '100 * (1 - avg by (host) (rate(node_cpu_seconds_total{mode="idle"}[15m])))'
    with urllib.request.urlopen(PROM + urllib.parse.quote(expr), timeout=15) as r:
        res = json.loads(r.read())["data"]["result"]
    return {x["metric"].get("host", "?"): float(x["value"][1]) for x in res}


def containers() -> dict:
    """All NUC container names (running or not) -> image. Raises if docker cannot be read."""
    out = subprocess.run(["docker", "ps", "-a", "--format", "{{.Names}}\t{{.Image}}"],
                         capture_output=True, text=True, timeout=30, check=True).stdout
    return dict(line.split("\t", 1) for line in out.splitlines() if "\t" in line)


def known_names(current: dict) -> set:
    """Names from the known list; the first run creates the list from what runs now."""
    if not KNOWN.exists():
        if DRY:
            return set(current)
        KNOWN.write_text("# miner_watch.py known NUC containers (2026-12-02 first run). Add a new service's name here.\n"
                         + "".join(f"{n}\n" for n in sorted(current)))
    return {ln.strip() for ln in KNOWN.read_text().splitlines() if ln.strip() and not ln.startswith("#")}


def main() -> int:
    try:
        cpu = cpu_by_host()
        cur = containers()
    except Exception as ex:  # noqa: BLE001 - unknown is not "fixed": keep the old state, say so in the log
        print(time.strftime("%F %T"), "miner_watch: read failed:", type(ex).__name__, flush=True)
        return 1
    conds = {}
    for host, pct in cpu.items():
        if pct > CPU_LIMIT:
            conds[f"cpu|{host}"] = f"{host} CPU {pct:.0f} % averaged over 15 min (limit {CPU_LIMIT:.0f} %)"
    for name in sorted(set(cur) - known_names(cur)):
        conds[f"ctr|{name}"] = f"unknown container on the NUC: {name} (image {cur[name]})"
    try:
        old = json.loads(STATE.read_text()).get("conds", {})
    except (OSError, ValueError):
        old = {}
    lines = [f"NEW: {conds[k]}" for k in sorted(set(conds) - set(old))]
    lines += [f"cleared: {old[k]}" for k in sorted(set(old) - set(conds))]
    if DRY:
        print("cpu:", {h: round(p, 1) for h, p in cpu.items()}, "containers:", len(cur))
        print("\n".join(lines) or "(no change)")
        return 0
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps({"conds": conds, "at": int(time.time())}))
    os.replace(tmp, STATE)
    if not lines:
        return 0
    with ALERT.open("a") as a:
        a.write(time.strftime("%F %T") + " miner_watch (possible crypto miner on the NUC/Pi):\n"
                + "\n".join(f"  {ln}" for ln in lines) + "\n")
    subprocess.run(["python3", str(H / "learning-src" / "nuc_alert_mail.py")], cwd=H / "learning-src",
                   timeout=120, check=False)
    print(time.strftime("%F %T"), "miner_watch: alerted", len(lines), "change(s)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
