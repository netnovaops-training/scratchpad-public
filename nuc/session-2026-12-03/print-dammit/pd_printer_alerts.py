#!/usr/bin/env python3
"""pd_printer_alerts.py (2026-12-03): email Jason when Mom's printer needs something. NUC cron, every 15 min.

Step 6 of Print Dammit. Reads pat GET /api/state (the NUC is the only address pat trusts). Its "printer" block is
CUPS/IPP state already turned into plain words by app.py REASONS (out of paper, jam, toner low, cover open, offline...)
plus toner %. Alerts:
- each printer alert, when it first appears; a reminder if it is still there after 3 days; "fixed" when it clears
- toner at or under 15% (Brother DCP-L2550DW: toner TN-760 high yield / TN-730, drum DR-730)
- pat itself unreachable for 2 runs in a row (30 min): the Pi is off or offline
"missing" (no printer queue on the Pi yet: Brother not plugged in, true until the setup at Mom's house) is ignored.
Mom already sees the same alerts as a banner in the app; this email is so Jason can help or order toner.
State: ~/.pd-alerts.json (alert -> first seen / last emailed). Sent from Jason's Gmail; app password from Pass
("API keys" / "Gmail app password (weekly email)") via ~/bin/pass at send time, never printed.
Usage: pd_printer_alerts.py [--dry-run] [--fake "Out of paper"]       Status: written 2026-12-03.
"""
import json
import smtplib
import subprocess
import sys
import time
import urllib.request
from email.message import EmailMessage
from pathlib import Path

PAT = "http://100.64.0.16:8790"
TO = FROM = "user3@example.com"
STATE = Path.home() / ".pd-alerts.json"
PAUSE = Path.home() / ".pd-alerts-paused"   # exists = no checks, no mail (Pi packed / moving). rm it to resume.
TONER_LOW = 15
REMIND = 3 * 86400
# Cheap high-yield TN-760 (web search 12-03; prices change): Walmart compatible 4-pack ~ $15/cartridge; CompAndSave
# DCP-L2550DW page as the steadier fallback. Same links as push.py on pat.
SHOP = ("https://www.walmart.com/ip/TN760-4PK-4000-Pages-TN760-TN-760-Hige-Yield-Toner-Cartridge-4-Pack-Compatible-"
        "for-Brother-HL-L2395DW-DCP-L2550DW-MFC-L2710DW-Printer/1272737668"
        + chr(10) + "  or "
        "https://www.compandsave.com/brother/dcp/dcp-l2550dw-toner-cartridges")
TIPS = {
    "Out of paper": "Ask Mom to load paper in the tray.",
    "Paper jam": "Open the front cover, pull the drum and toner out, remove the paper slowly.",
    "Toner is low": "Buy the HIGH-YIELD TN-760 toner (not the TN-730). Cheap: " + SHOP,
    "Out of toner": "Buy the HIGH-YIELD TN-760 toner now (not the TN-730). Cheap: " + SHOP,
    "Drum is wearing out": "Order a Brother DR-730 drum.",
    "Replace the drum": "Order a Brother DR-730 drum; then reset the drum counter.",
    "Printer is off or unplugged": "Ask Mom to check the printer's power button and USB cable.",
    "Pi is offline": "Mom's Pi (pat) is not answering: power, Wi-Fi, or Tailscale.",
}


def current():
    """Set of alert strings right now (raises if pat cannot be reached)."""
    req = urllib.request.Request(f"{PAT}/api/state", headers={"X-Auth-Email": "user1@example.com"})
    with urllib.request.urlopen(req, timeout=30) as r:
        p = json.load(r)["printer"]
    if p.get("state") == "missing":
        return set()
    alerts = set(p.get("alerts") or [])
    if isinstance(p.get("toner"), int) and 0 <= p["toner"] <= TONER_LOW and "Out of toner" not in alerts:
        alerts.add("Toner is low")
    return alerts


def app_password():
    """Gmail app password from Proton Pass (16 letters), never printed."""
    r = subprocess.run([str(Path.home() / "bin/pass"), "item", "view", "--vault-name", "API keys", "--item-title",
                        "Gmail app password (weekly email)", "--field", "password"],
                       capture_output=True, text=True, timeout=90)
    pw = "".join(c for c in r.stdout if c.isalnum())
    if r.returncode or len(pw) != 16:
        sys.exit("No usable Gmail app password in Pass; nothing sent.")
    return pw


def send(subject, lines):
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, FROM, TO
    msg.set_content("\n".join(lines) + "\n\nMom's Print Dammit: https://msdee.example.com\n-- pd_printer_alerts.py")
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
        s.starttls()
        s.login(FROM, app_password())
        s.send_message(msg)


def main():
    dry = "--dry-run" in sys.argv
    if PAUSE.exists():   # 12-03: Jason packed the Pi to take it to Mom's; no "Pi is offline" mails while it travels
        return
    now = time.time()
    st = json.loads(STATE.read_text()) if STATE.exists() else {"active": {}, "fails": 0}
    try:
        alerts = current()
        st["fails"] = 0
    except Exception as e:  # noqa: BLE001 -- pat down: count it, alert after 2 runs
        st["fails"] = st.get("fails", 0) + 1
        print(f"{time.strftime('%F %R')} pat unreachable ({type(e).__name__}), run {st['fails']}")
        alerts = {"Pi is offline"} if st["fails"] >= 2 else set(st["active"]) - {"Pi is offline"}
    if "--fake" in sys.argv:
        alerts.add(sys.argv[sys.argv.index("--fake") + 1])
    active = st["active"]
    new = sorted(a for a in alerts if a not in active)
    due = sorted(a for a in alerts if a in active and now - active[a]["sent"] >= REMIND)
    cleared = sorted(a for a in active if a not in alerts)
    lines = []
    if new:
        lines += ["New:"] + [f"- {a}. {TIPS.get(a, '')}".rstrip() for a in new] + [""]
    if due:
        lines += ["Still there (3+ days):"] + [f"- {a}. {TIPS.get(a, '')}".rstrip() for a in due] + [""]
    if cleared:
        lines += ["Fixed:"] + [f"- {a}" for a in cleared]
    if lines:
        subject = ("Mom's printer: " + ", ".join(new + due)) if new or due else "Mom's printer: all fixed"
        if dry:
            print("would send:", subject, "|", " / ".join(l for l in lines if l))
        else:
            send(subject[:120], lines)
            print(f"{time.strftime('%F %R')} sent: {subject}")
    if not dry:
        for a in new + due:
            active[a] = {"first": active.get(a, {}).get("first", now), "sent": now}
        for a in cleared:
            active.pop(a, None)
        STATE.write_text(json.dumps(st))


if __name__ == "__main__":
    main()
