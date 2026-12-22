"""Email Jason a progress preview (12-21 AFK): files given on the command line, body from preview/body.txt.
Runs on the NUC: Gmail app password from Pass via pd_printer_alerts.app_password() (never printed)."""
import mimetypes, smtplib, sys
from email.message import EmailMessage
from pathlib import Path
sys.path.insert(0, str(Path.home() / "nuc-homelab/bin"))
from pd_printer_alerts import FROM, app_password  # noqa: E402
m = EmailMessage()
m["Subject"], m["From"], m["To"] = sys.argv[1], FROM, "user3@example.com"
m.set_content(Path(sys.argv[2]).read_text())
for f in sys.argv[3:]:
    t = (mimetypes.guess_type(f)[0] or "application/octet-stream").split("/")
    m.add_attachment(Path(f).read_bytes(), maintype=t[0], subtype=t[1], filename=Path(f).name)
with smtplib.SMTP("smtp.gmail.com", 587, timeout=120) as s:
    s.starttls(); s.login(FROM, app_password()); s.send_message(m)
print("sent", len(sys.argv) - 3, "files")
