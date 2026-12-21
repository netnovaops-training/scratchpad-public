# Sandbox only (2026-12-02): copy Joe's guest records to a throwaway "Test-Joe" account and mint one invite
# for it, the same writes admin's invite_guest makes. Touches only /d, the sandbox copy of auth-data.
# Prints no record fields except apps/days; the test code goes to /o/test-code.
import json, hashlib, secrets, time, copy, sys
D = "/d"
label = sys.argv[1] if len(sys.argv) > 1 else "Test-Joe"
people = json.load(open(f"{D}/people.json"))
plist = people if isinstance(people, list) else people["people"]
joe = [p for p in plist if p.get("name") == "Joe"]
assert len(joe) == 1, f"joe records: {len(joe)}"
pk_old = json.load(open(f"{D}/passkeys.json"))
pk_com = json.load(open(f"{D}/passkeys-com.json"))
jpk = [u for u in pk_old["users"] if u["email"] == joe[0]["email"]]
assert len(jpk) == 1, "joe passkey entry"
slug = label.lower().replace(" ", "-")
email = f"guest-{slug}-{secrets.token_hex(4)}@invite.local"
p = copy.deepcopy(joe[0]); p["email"] = email; p["name"] = label; plist.append(p)
u = copy.deepcopy(jpk[0]); u.update(email=email, label=label, keys=[], user_id=""); pk_com["users"].append(u)
A = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
code = "".join(secrets.choice(A) for _ in range(14))
inv = json.load(open(f"{D}/guest-invites.json"))
src = [i for i in inv["invites"] if i["label"] == "Joe"][0]
inv["invites"].append({"code_hash": hashlib.sha256(code.encode()).hexdigest(), "target_email": email, "label": label,
                       "days": src["days"], "created": int(time.time()), "redeemed": False, "redeemed_at": 0})
for name, obj in (("people.json", people), ("passkeys-com.json", pk_com), ("guest-invites.json", inv)):
    json.dump(obj, open(f"{D}/{name}", "w"), indent=2)
print("apps:", p.get("apps"), "days:", src["days"], "expires set:", bool(u.get("account_expires")))
open("/o/test-code", "w").write(code)
print("code saved")
