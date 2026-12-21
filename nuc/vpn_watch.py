#!/usr/bin/env python3
"""vpn_watch.py - every 5 minutes: are both VPNs up, and is neither one leaking the home IP? (2026-11-23)

    python3 ~/learning-src/vpn_watch.py          (cron */5)

Jason, 11-23: "The VPN connection is more important than anything else" -> yes to an alert.
Checks:
  NUC  gluetun-tor (Tor proxy, onion links): container healthy, exit IP != home IP
  Pi   gluetun (qBittorrent, sandbox Firefox, MeTube): container healthy, exit IP != home IP (over ssh, Tailscale)
Home IP = what the NUC itself shows to ipinfo.io. A problem writes ~/alerts/vpn-watch.alert and sends it at once
through nuc_alert_mail.py (email). Only CHANGES alert: a VPN that stays down mails once, and once more when it is
back (state in ~/.vpn-watch.json). Kill switches stay on in both containers, so "down" means no traffic, not a leak;
a leak (exit IP == home IP) is the serious case and is said so in the subject line.
Variables: STATE, checks (name -> problem text or ""), home (home IP).
"""
import json
import pathlib
import subprocess
import time

H = pathlib.Path.home()
STATE = H / ".vpn-watch.json"
ALERT = H / "alerts" / "vpn-watch.alert"
IPINFO = "https://ipinfo.io/ip"


def run(cmd, timeout=40):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout.strip()


def check_nuc(home):
    rc, health = run(["docker", "inspect", "-f", "{{.State.Health.Status}}", "nuc-homelab-gluetun-tor-1"])
    if rc != 0:
        return "NUC gluetun-tor is not running"
    if health != "healthy":
        return f"NUC gluetun-tor is {health}"
    rc, ip = run(["docker", "exec", "nuc-homelab-gluetun-tor-1", "wget", "-qO-", "-T", "15", IPINFO])
    if rc != 0 or not ip:
        return "NUC gluetun-tor has no internet (kill switch holding)"
    return f"LEAK: NUC gluetun-tor exits from the HOME IP {ip}" if ip == home else ""


def check_pi(home):
    remote = ("h=$(docker inspect -f '{{.State.Health.Status}}' gluetun 2>/dev/null || echo missing); "
              f"ip=$(docker exec gluetun wget -qO- -T 15 {IPINFO} 2>/dev/null); echo \"$h $ip\"")
    rc, out = run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-p", "1143", "jason@100.64.0.11", remote])
    if rc != 0 or not out:
        return "Pi not reachable over Tailscale (cannot check its VPN)"
    health, _, ip = out.partition(" ")
    if health != "healthy":
        return f"Pi gluetun is {health}"
    if not ip:
        return "Pi gluetun has no internet (kill switch holding)"
    return f"LEAK: Pi gluetun exits from the HOME IP {ip}" if ip == home else ""


def main():
    _, home = run(["curl", "-s", "-m", "15", IPINFO])
    checks = {"nuc": check_nuc(home), "pi": check_pi(home)}
    try:
        old = json.loads(STATE.read_text())
    except (OSError, ValueError):
        old = {}
    changed = {k: v for k, v in checks.items() if v != old.get(k, "")}
    STATE.write_text(json.dumps(checks))
    if not changed:
        return
    lines = [f"{time.strftime('%F %T')} vpn-watch: {k.upper()}: {v or 'back to normal'}" for k, v in changed.items()]
    ALERT.parent.mkdir(exist_ok=True)
    with ALERT.open("a") as a:
        a.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    subprocess.run(["python3", str(H / "learning-src" / "nuc_alert_mail.py")], cwd=H / "learning-src",
                   capture_output=True, timeout=120)


if __name__ == "__main__":
    main()
