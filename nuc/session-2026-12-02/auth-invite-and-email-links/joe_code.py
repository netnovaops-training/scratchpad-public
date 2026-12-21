# LIVE fix (2026-12-02): joe_live.py saved a Joe invite but could not save its code (out/ permission), so that
# code is unknown. Retire every unused Joe invite and add one new code, saved to /o/joe-code first.
import json, hashlib, secrets, time, os, shutil
D = "/d"
A = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
code = "".join(secrets.choice(A) for _ in range(14))
with open("/o/joe-code", "w") as fh:
    fh.write(code)
os.chmod("/o/joe-code", 0o600); os.chown("/o/joe-code", 1000, 1000)
inv = json.load(open(f"{D}/guest-invites.json"))
now = int(time.time())
joe = [i for i in inv["invites"] if i["label"] == "Joe"]
email = joe[-1]["target_email"]
n = 0
for i in joe:
    if not i["redeemed"]:
        i["redeemed"] = True; i["redeemed_at"] = now; n += 1
inv["invites"].append({"code_hash": hashlib.sha256(code.encode()).hexdigest(), "target_email": email, "label": "Joe",
                       "days": 7, "created": now, "redeemed": False, "redeemed_at": 0})
tmp = f"{D}/.guest-invites.json.tmp"
with open(tmp, "w") as fh:
    json.dump(inv, fh, indent=2)
shutil.copymode(f"{D}/guest-invites.json", tmp); os.chown(tmp, 999, 1000)
os.replace(tmp, f"{D}/guest-invites.json")
print("retired", n, "unused Joe invite(s); new code saved")
