#!/usr/bin/env python3
"""pi_mailq.py (12-21 AFK): backup mail sender on msdee (host cron every 5 min). Runs the SAME pd_mailq.py as the NUC
(copy in ~/print-dammit/, keep in sync) but: talks to 127.0.0.1:8790 with the mailer token, uses the Gmail app
password copied from Pass into ~/print-dammit/gmail-app.secret (600, never printed) and the sender address in
~/print-dammit/mail-from.txt, and only sends emails that have waited 10+ minutes (= the NUC, which sends within 2,
is down). Both senders claim an email first: never sent twice.
Usage: python3 pi_mailq.py [--dry-run]
"""
import json
import os
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
stub = types.ModuleType("pd_printer_alerts")
stub.PAT, stub.FROM = "http://127.0.0.1:8790", (HERE / "mail-from.txt").read_text().strip()


def app_password():
    pw = "".join(c for c in (HERE / "gmail-app.secret").read_text() if c.isalnum())
    if len(pw) != 16:
        sys.exit("No usable Gmail app password on this Pi; nothing sent.")
    return pw


stub.app_password = app_password
sys.modules["pd_printer_alerts"] = stub
sys.path.insert(0, str(HERE))
import pd_mailq as m  # noqa: E402

m.H = {"X-Mailer-Token": (HERE / "mailer.token").read_text().strip(), "X-Requested-With": "printdammit"}
_call = m.call


def call(path, body=None):
    r = _call(path, body)
    if path == "/api/mailq" and body is None:   # only what the NUC has not sent for 10+ minutes
        return json.dumps([x for x in json.loads(r) if x.get("at", 0) < time.time() - int(os.environ.get("PD_MIN_AGE", "600"))]).encode()
    return r


m.call = call
if __name__ == "__main__":
    m.main()
