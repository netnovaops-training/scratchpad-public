"""12-19 patch for ~/learning-src/nuc_alert_mail.py (Jason: "stop sending me so many emails ... false positives").
Replaces the send loop with: at-once mail only for a problem open 30+ min with no recovery in between, max one
mail per note per 6 h; everything else waits for ONE morning summary at the 05:20 run."""
import pathlib
p = pathlib.Path.home() / "learning-src/nuc_alert_mail.py"
s = p.read_text()
start = s.index("for note in NOTES:")
new = '''# 2026-12-19 (Jason: "stop sending me so many emails every day ... every little incident becomes an email").
# BEFORE: every watcher change (cron */5) mailed at once, so a VPN or disk flapping at its limit sent ~25 mails in
# 3 hours. NOW: a note is mailed at once only when a problem has stayed open OPEN_MIN minutes with no "back to
# normal" / "cleared" line after it, and at most once per note per COOLDOWN_H hours. Everything else waits for the
# 05:20 cron run, which sends ONE summary with every held note. abyss.alert (message opened/burned) stays at once.
import json, re, time
OPEN_MIN, COOLDOWN_H = 30, 6
STATE = pathlib.Path.home() / "alerts" / ".mail-state.json"
RECOVER = re.compile(r"back to normal|cleared", re.I)
TS = re.compile(r"^(\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2})")
IMMEDIATE = {"abyss"}
now = time.time()
lt = time.localtime(now)
digest_run = lt.tm_hour == 5 and 15 <= lt.tm_min <= 35
try:
    state = json.loads(STATE.read_text())
except (OSError, ValueError):
    state = {}


def open_since(note):
    """Start time of the problem still open at the end of the note, or None if the last event was a recovery."""
    since = None
    for line in note.read_text().splitlines():
        if not line.strip():
            continue
        m = TS.match(line)
        t = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")) if m else note.stat().st_mtime
        if RECOVER.search(line) and not re.search(r"no internet|NEW:", line):
            since = None
        elif since is None:
            since = t
    return since


def send(subject, body):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"Homelab <{GMAIL}>"
    msg["To"] = GMAIL
    msg.set_content(body)
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as s:
        s.starttls()
        s.login(GMAIL, gmail_app_password())
        s.send_message(msg)


held = []
for note in NOTES:
    if not note.exists() or not note.read_text().strip():
        continue
    if note.stem in IMMEDIATE:
        send(f"{socket.gethostname()}: {note.stem} needs a look", note.read_text())
        subprocess.run(["trash-put", str(note)], check=False)
        print("sent", note)
        continue
    since = open_since(note)
    recent = now - state.get(note.stem, 0) < COOLDOWN_H * 3600
    if since is not None and now - since >= OPEN_MIN * 60 and not recent:
        send(f"{socket.gethostname()}: {note.stem} still a problem after {int((now - since) / 60)} min",
             note.read_text())
        state[note.stem] = now
        subprocess.run(["trash-put", str(note)], check=False)
        print("sent", note)
    else:
        held.append(note)

if digest_run and held:
    parts = []
    for note in held:
        lines = [l for l in note.read_text().splitlines() if l.strip()]
        parts.append(f"== {note.stem} ({len(lines)} events, still open: {'yes' if open_since(note) else 'no'})\\n"
                     + "\\n".join(lines[-15:]))
    send(f"Homelab morning summary: {len(held)} item(s)", "\\n\\n".join(parts))
    for note in held:
        subprocess.run(["trash-put", str(note)], check=False)
    print("summary sent", len(held))
elif held:
    print("held", " ".join(n.stem for n in held))
STATE.parent.mkdir(exist_ok=True)
STATE.write_text(json.dumps(state))
'''
p.write_text(s[:start] + new)
print("patched")
