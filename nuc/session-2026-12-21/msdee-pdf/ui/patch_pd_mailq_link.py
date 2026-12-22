"""12-21 AFK: NUC pd_mailq.py sends "email me my link" requests (kind=link) from msdee /link. In place (r+)."""
from pathlib import Path
p = Path.home() / "nuc-homelab/bin/pd_mailq.py"
f = open(p, "r+"); s = f.read()
a = "    for x in todo:\n        pdf = call("
b = '''    for x in todo:
        if x.get("kind") == "link":   # 12-21: "email me my link"; the link is made now and only lives in this email
            if dry:
                print("would send a", x.get("dev"), "link to", NAMES.get(x["to"], "Jason"))
                continue
            try:
                r = json.loads(call("/api/mailq/link", {"id": x["id"]}))
            except Exception as e:  # noqa: BLE001  one bad request must not block the rest of the queue
                print(f"{time.strftime('%F %R')} link {x['id']}: {type(e).__name__}")
                call("/api/mailq/done", {"id": x["id"], "to": x["to"]})
                continue
            dev = "Android phone" if r.get("dev") == "android" else "computer"
            msg = EmailMessage()
            msg["Subject"], msg["From"], msg["To"] = f"Your Print Dammit link for your {dev}", FROM, x["to"]
            msg.set_content(f"Here is your Print Dammit link for your {dev}.\\n\\nOpen it on that {dev} and you are in. "
                            f"No password:\\n\\n{r['link']}\\n\\nIt keeps working. Keep this email: if the {dev} ever "
                            "forgets you, open the link again.\\n\\nDidn't ask for this? Just ignore it. Only you got it.\\n")
            pw = pw or app_password()
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
                s.starttls()
                s.login(FROM, pw)
                s.send_message(msg)
            call("/api/mailq/done", {"id": x["id"], "to": x["to"]})
            print(f"{time.strftime('%F %R')} sent a {x.get('dev')} link to {NAMES.get(x['to'], 'Jason')}")
            continue
        pdf = call('''
if "email me my link" not in s:
    assert a in s
    s = s.replace(a, b, 1); f.seek(0); f.write(s); f.truncate()
f.close()
print("ok")
