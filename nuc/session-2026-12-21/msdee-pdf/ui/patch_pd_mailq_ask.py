"""12-21 AFK: NUC pd_mailq.py emails Jason each link ASK (kind=linkask) with an Approve button. In place (r+)."""
from pathlib import Path
p = Path.home() / "nuc-homelab/bin/pd_mailq.py"
f = open(p, "r+"); s = f.read()
a = '''        if x.get("kind") == "link":   # 12-21: "email me my link"'''
b = '''        if x.get("kind") == "linkask":   # 12-21: someone asks for a link; Jason approves (or not)
            if dry:
                print("would ask Jason about a", x.get("dev"), "link for", x.get("from"))
                continue
            msg = EmailMessage()
            msg["Subject"], msg["From"], msg["To"] = f"{x['from']} asks for a Print Dammit link ({x['name']})", FROM, x["to"]
            msg.set_content(f"{x['from']} asked for a new Print Dammit link for "
                            f"{'an Android phone' if x.get('dev') == 'android' else 'a computer'}.\\n\\n"
                            f"To say OK, open this (you must be signed in on your own device):\\n"
                            f"https://msdee.example.com/approve/{x['id']}\\n\\nDidn't expect this? Ignore it; nothing is made.\\n")
            pw = pw or app_password()
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
                s.starttls()
                s.login(FROM, pw)
                s.send_message(msg)
            call("/api/mailq/done", {"id": x["id"], "to": x["to"]})
            print(f"{time.strftime('%F %R')} asked Jason about a {x.get('dev')} link for {x.get('from')}")
            continue
''' + a
if "kind\") == \"linkask\"" not in s:
    assert a in s
    s = s.replace(a, b, 1); f.seek(0); f.write(s); f.truncate()
f.close()
print("ok")
