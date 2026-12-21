# LIVE (2026-12-02, Jason): guest accounts for Jellyfin only (Matt, Mikey, and a throwaway Test-Media).
# Same writes as admin's invite_guest (person + guest passkey entry + hashed invite), built from Joe's records,
# but apps=[] (no website pages; Jellyfin is gated by the SSO plugin's Roles, not by apps) and no account end.
# argv: label invite_days. Writes the code to /o/code-<label> (mode 600) and prints the placeholder email.
import json, hashlib, secrets, time, copy, sys, os, shutil
D = "/d"; label = sys.argv[1]; days = int(sys.argv[2])
def save(name, obj):
    tmp = f"{D}/.{name}.tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=2)
    st = os.stat(f"{D}/{name}"); os.chmod(tmp, st.st_mode & 0o777); os.chown(tmp, st.st_uid, st.st_gid)
    os.replace(tmp, f"{D}/{name}")
for f in ("people.json", "passkeys-com.json", "guest-invites.json"):
    shutil.copy2(f"{D}/{f}", f"{D}/{f}.bak-media-{label}")
people = json.load(open(f"{D}/people.json")); plist = people if isinstance(people, list) else people["people"]
assert not any(p.get("name") == label for p in plist), f"{label} exists"
joe = [p for p in plist if p.get("name") == "Joe"][0]
com = json.load(open(f"{D}/passkeys-com.json"))
jpk = [u for u in com["users"] if u["email"] == joe["email"]][0]
slug = label.lower().replace(" ", "-")
email = f"guest-{slug}-{secrets.token_hex(4)}@invite.local"
p = copy.deepcopy(joe); p.update(email=email, name=label, apps=[]); plist.append(p)
u = copy.deepcopy(jpk); u.update(email=email, label=label, keys=[], user_id="", account_expires=0); com["users"].append(u)
code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(14))
inv = json.load(open(f"{D}/guest-invites.json"))
inv["invites"].append({"code_hash": hashlib.sha256(code.encode()).hexdigest(), "target_email": email, "label": label,
                       "days": days, "created": int(time.time()), "redeemed": False, "redeemed_at": 0})
save("people.json", people); save("passkeys-com.json", com); save("guest-invites.json", inv)
with open(f"/o/code-{label}", "w") as fh:
    fh.write(code)
os.chmod(f"/o/code-{label}", 0o600); os.chown(f"/o/code-{label}", 1000, 1000)
print(label, email)
