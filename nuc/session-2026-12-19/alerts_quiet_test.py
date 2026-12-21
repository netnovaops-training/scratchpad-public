"""12-19 test of the quiet alert rules: fake HOME, stubbed SMTP + password + trash-put; nothing is sent."""
import os, time, sys, smtplib, runpy, subprocess as sp
H = "/tmp/alt1219"; os.makedirs(H + "/alerts", exist_ok=True); os.environ["HOME"] = H
sent = []
class S:
    def __init__(s, *a, **k): pass
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def starttls(s): pass
    def login(s, *a): pass
    def send_message(s, m): sent.append(m["Subject"])
smtplib.SMTP = S
sys.path.insert(0, os.path.expanduser("~server/learning-src"))
import weekly_updates; weekly_updates.gmail_app_password = lambda: "x"
real = sp.run; sp.run = lambda a, **k: os.remove(a[1]) if a and a[0] == "trash-put" else real(a, **k)
f = lambda m: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - m * 60))
with open(H + "/alerts/vpn-watch.alert", "w") as o:
    for m in range(60, 0, -5):
        o.write(f"{f(m)} vpn-watch: NUC: " + ("NUC gluetun-tor has no internet" if m % 10 else "back to normal") + "\n")
open(H + "/alerts/hw-watch.alert", "w").write(f"{f(45)} hw-watch: NEW: NAS pool degraded\n")
open(H + "/egress-watch.alert", "w").write(f"{f(10)} egress-watch: upload 2.3 MB/s\n")
runpy.run_path(os.path.expanduser("~server/learning-src/nuc_alert_mail.py"), run_name="__main__")
print("SENT:", sent)
print("LEFT:", sorted(os.listdir(H + "/alerts")) + [x for x in os.listdir(H) if x.endswith(".alert")])
