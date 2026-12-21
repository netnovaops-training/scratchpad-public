# LIVE (2026-12-02, Jason approved): give the existing Joe guest account a fresh invite on the .com.
# 1. Joe's guest entry (made 15:47 by admin into the old passkeys.json) is copied into passkeys-com.json,
#    the file auth reads since T1081, with account_expires reset to now + 7 days (same length as before).
# 2. The dead 15:47 Joe invite is marked used; one new code is added. Atomic writes; backups made first.
# Prints no secrets; the new code goes to /o/joe-code (mode 600).
import json, hashlib, secrets, time, os, shutil
D = "/d"
stamp = "bak-joe-20261202"
for f in ("passkeys-com.json", "guest-invites.json"):
    shutil.copy2(f"{D}/{f}", f"{D}/{f}.{stamp}")
def save(name, obj):
    tmp = f"{D}/.{name}.tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=2)
    shutil.copymode(f"{D}/{name}", tmp)
    os.replace(tmp, f"{D}/{name}")
people = json.load(open(f"{D}/people.json"))
plist = people if isinstance(people, list) else people["people"]
joe = [p for p in plist if p.get("name") == "Joe"]
assert len(joe) == 1
email = joe[0]["email"]
old = [u for u in json.load(open(f"{D}/passkeys.json"))["users"] if u["email"] == email]
com = json.load(open(f"{D}/passkeys-com.json"))
assert len(old) == 1 and not any(u["email"] == email for u in com["users"])
now = int(time.time())
u = dict(old[0]); u["account_expires"] = now + 7 * 86400
com["users"].append(u)
inv = json.load(open(f"{D}/guest-invites.json"))
for i in inv["invites"]:
    if i["label"] == "Joe" and not i["redeemed"]:
        i["redeemed"] = True; i["redeemed_at"] = now   # dead zapto link, retired
A = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
code = "".join(secrets.choice(A) for _ in range(14))
inv["invites"].append({"code_hash": hashlib.sha256(code.encode()).hexdigest(), "target_email": email, "label": "Joe",
                       "days": 7, "created": now, "redeemed": False, "redeemed_at": 0})
save("passkeys-com.json", com); save("guest-invites.json", inv)
with open("/o/joe-code", "w") as fh:
    fh.write(code)
os.chmod("/o/joe-code", 0o600)
print("joe entry added to passkeys-com.json; old invite retired; new code saved; apps:", joe[0].get("apps"))
