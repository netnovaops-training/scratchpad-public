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
import urllib.error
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


def firmware(st, dry):
    """Email once when the printer's firmware changes or an automatic update stops (12-21, Jason: "do future firmware
    updates by themselves, no button presses" -> weekly auto run on msdee, this mail says what it did)."""
    req = urllib.request.Request(f"{PAT}/api/printer/fw", headers={"X-Auth-Email": "user1@example.com"})
    with urllib.request.urlopen(req, timeout=30) as r:
        fw = json.load(r)
    main_now = (fw.get("versions") or {}).get("MAIN", "")
    status = fw.get("status") or ""
    seen = st.setdefault("fw", {})
    lines, subject = [], ""
    if main_now and seen.get("main") and main_now != seen["main"]:
        subject = f"Mom's printer updated itself: {seen['main']} -> {main_now}"
        lines = [subject + ".", "If the printer now says 'Replace toner' with toner left, the new firmware may be "
                 "refusing a non-Brother cartridge: buy a genuine Brother TN-760."]
    elif not fw.get("busy") and status.startswith(("Stopped", "Update did not finish", "Could not")) \
            and status != seen.get("error"):
        subject = "Mom's printer update did not work"
        lines = [status, "Details are on the Printer update card (Phone setup) on Mom's page."]
        seen["error"] = status
    if subject and not dry:
        send(subject, lines)
        print(f"{time.strftime('%F %R')} sent: {subject}")
    elif subject:
        print("would send:", subject)
    if main_now:
        seen["main"] = main_now


PST = __import__("zoneinfo").ZoneInfo("America/Los_Angeles")   # Jason 12-21: "emails to me PST"


def gates():
    """Weekly safety checks (Sundays, G7): the front door still keeps strangers out. Returns failure lines."""
    def code(url, hdr=None, data=None):
        req = urllib.request.Request(url, headers={"User-Agent": "msdee-weekly-check", **(hdr or {})}, data=data)
        try:
            with urllib.request.build_opener(NoRedirect).open(req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception:  # noqa: BLE001
            return 0
    j = {"X-Auth-Email": "user1@example.com"}
    tests = [("signed out is sent to sign-in", code("https://msdee.example.com/find"), (302, 303)),
             ("a stranger's email is refused", code(f"{PAT}/api/visits", {"X-Auth-Email": "someone@example.com"}), (403,)),
             ("a change without the app's own header is refused",
              code(f"{PAT}/api/visits", {**j, "Content-Type": "application/json"}, b"{}"), (403,)),
             ("Jason can read Find", code(f"{PAT}/api/find?q=va", j), (200,))]
    return [f"{name}: got {got}" for name, got, want in tests if got not in want]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def maint(st, dry):
    """ONE email per night about msdee's 01:00 self-update (12-21, G7): "all OK" or what failed, times in PST.
    Waits while the Pi is still rebooting (up to 45 min), then reports whatever it has."""
    req = urllib.request.Request(f"{PAT}/api/maint", headers={"X-Auth-Email": "user1@example.com"})
    with urllib.request.urlopen(req, timeout=30) as r:
        m = json.load(r)
    day = m.get("day") or ""
    if not day or day == st.get("maint_day"):
        return
    fin = m.get("finished") or 0
    if m.get("note") == "rebooting" and time.time() - fin < 45 * 60:
        return
    when = __import__("datetime").datetime.fromtimestamp(fin, PST).strftime("%a %b %-d, %-I:%M %p PST")
    failed = list(m.get("failed") or [])
    if m.get("note") == "rebooting":
        failed.append({"step": "came back after restart", "detail": "no report 45 min after the restart"})
    sunday = __import__("datetime").datetime.now(PST).weekday() == 6
    gate_bad = gates() if sunday else []
    ok = not failed and not gate_bad
    subject = f"msdee: all OK ({when})" if ok else f"msdee: {len(failed) + len(gate_bad)} problem(s) ({when})"
    lines = [f"Nightly self-update finished {when}."]
    lines += [("  OK    " if x["ok"] else "  FAIL  ") + f"{x['step']}: {x.get('detail', '')}" for x in m.get("steps", [])]
    if failed:
        lines += ["", "Needs a look:"] + [f"- {x['step']}: {x.get('detail', '')}" for x in failed]
    if sunday:
        lines += ["", "Weekly safety checks: " + ("all pass" if not gate_bad else "")] + [f"- FAIL {g}" for g in gate_bad]
    lines += ["", f"Log on the Pi: /mnt/pat-usb/papers/maint/{day}.log"]
    if dry:
        print("would send:", subject, "|", " / ".join(lines))
        return
    send(subject, lines)
    st["maint_day"] = day
    print(f"{time.strftime('%F %R')} sent: {subject}")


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
    try:
        firmware(st, dry)
    except Exception as e:  # noqa: BLE001  firmware mail is extra; never block the printer alerts
        print(f"{time.strftime('%F %R')} firmware check skipped ({type(e).__name__})")
    try:
        maint(st, dry)
    except Exception as e:  # noqa: BLE001  extra; never block the printer alerts
        print(f"{time.strftime('%F %R')} maint report skipped ({type(e).__name__})")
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
