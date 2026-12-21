#!/usr/bin/env python3
"""old_name_watch.py - T1085 (2026-11-28): tell Jason when someone still uses an old address.

Jason 2026-11-28: after the move to example.com, "have a helper for the old domain that notifies me that the
old invites are trying to login and I'll reach out to notify them. After 30 days I'll send new invites."

Every old-name request is now a 308 to the .com (Caddyfile.nuc, snippet `moved` + the zapto main block). This job
reads the last 16 minutes of Caddy's access log (`docker logs caddy-nuc`, JSON lines), keeps 308s on
*.home.example.net / example.org from real browsers, and appends one line per device + page per
day to ~/old-name-visits.alert. nuc_alert_mail.py (cron 05:20) emails that file to Jason and removes it.

Privacy: no IP addresses, no query strings (an invite or share link carries its token there), no cookies (Caddy
does not log them). A line says: time, old host + path, browser family.
Bots and tools (crawler, curl, python, Go, scanners), robots.txt, favicons and /.well-known are skipped.

Cron (every 15 min): */15 * * * * /usr/bin/python3 ~/learning-src/old_name_watch.py >> ~/old_name_watch.log 2>&1
Ends by itself: after STOP_AFTER it does nothing (30 days after the cut-over, then T1086 new invites).
OUTCOME 2026-11-28: first run found 1 browser visit (zapto /grafana/) and wrote ~/old-name-visits.alert; wired into nuc_alert_mail.py NOTES (backup ~/archive/2026-11-28/nuc_alert_mail.py.before-t1085); cron */15.
"""
import datetime as dt
import json
import pathlib
import re
import subprocess
from zoneinfo import ZoneInfo

STOP_AFTER = dt.date(2026, 12, 28)
OLD = re.compile(r"^([a-z0-9-]+\.example\.duckdns\.org|example\.zapto\.org)(:\d+)?$")
BOT = re.compile(r"bot|crawl|spider|curl|wget|python|go-http|scan|zgrab|httpx|okhttp|headless|uptime|kuma|monitor",
                 re.I)
SKIP_PATH = re.compile(r"^/(robots\.txt|favicon|\.well-known/|apple-touch-icon)")
HOME = pathlib.Path.home()
ALERT = HOME / "old-name-visits.alert"
STATE = HOME / ".old-name-watch.json"


def family(ua: str) -> str:
    """A rough browser + system name, never the full user agent."""
    b = next((n for k, n in (("Edg/", "Edge"), ("Brave", "Brave"), ("Firefox", "Firefox"), ("Chrome", "Chrome"),
                             ("Safari", "Safari")) if k in ua), "a browser")
    s = next((n for k, n in (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows"),
                             ("Mac OS", "Mac"), ("Linux", "Linux")) if k in ua), "")
    return f"{b} on {s}" if s else b


def main() -> None:
    today = dt.date.today()
    if today > STOP_AFTER:
        return
    out = subprocess.run(["docker", "logs", "--since", "16m", "caddy-nuc"], capture_output=True, text=True)
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    state = {k: v for k, v in state.items() if v == today.isoformat()}     # one line per device + page per day
    new = []
    for line in (out.stdout + out.stderr).splitlines():
        if not line.startswith("{"):
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        r = d.get("request") or {}
        host, path = r.get("host", ""), (r.get("uri", "") or "").split("?")[0]
        ua = " ".join((r.get("headers") or {}).get("User-Agent") or [])
        if d.get("status") != 308 or not OLD.match(host) or not ua or BOT.search(ua) or SKIP_PATH.match(path):
            continue
        fam = family(ua)
        key = f"{fam}|{host}{path}"
        if key in state:
            continue
        state[key] = today.isoformat()
        when = dt.datetime.fromtimestamp(d.get("ts", 0), ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M")
        new.append(f"{when} | {host}{path} | {fam}")
    if new:
        with ALERT.open("a", encoding="utf-8") as f:
            if ALERT.stat().st_size == 0:
                f.write("Someone used an OLD address (they were sent on to example.com). "
                        "If it looks like a person you invited, reach out with the new link.\n")
            f.write("\n".join(new) + "\n")
    STATE.write_text(json.dumps(state))
    print(f"{dt.datetime.now():%F %T} checked; new visits: {len(new)}")


if __name__ == "__main__":
    main()
