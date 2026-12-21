# LIVE (2026-12-02, Jason: "Make one for Danilo"): fresh 14-day invite for an EXISTING person by label (argv[1]).
# Danilo's first invite (11-03) was never used and expires 12-03, and he has no passkeys-com entry, so this adds
# the same entry mint_media.py makes (copied from Joe's, no keys, no account end) and a new hashed invite.
# Code -> /o/code-<label> (mode 600, never printed). Backups .bak-reinvite-<label>.
import json, hashlib, secrets, time, copy, sys, os, shutil
D = "/d"; label = sys.argv[1]
def save(name, obj):
    tmp = f"{D}/.{name}.tmp"; json.dump(obj, open(tmp, "w"), indent=2)
    st = os.stat(f"{D}/{name}"); os.chmod(tmp, st.st_mode & 0o777); os.chown(tmp, st.st_uid, st.st_gid); os.replace(tmp, f"{D}/{name}")
for f in ("passkeys-com.json", "guest-invites.json"):
    shutil.copy2(f"{D}/{f}", f"{D}/{f}.bak-reinvite-{label}")
people = json.load(open(f"{D}/people.json")); plist = people if isinstance(people, list) else people["people"]
email = next(p["email"] for p in plist if p.get("name") == label)
joe = next(p for p in plist if p.get("name") == "Joe")
com = json.load(open(f"{D}/passkeys-com.json"))
if not any(u["email"] == email for u in com["users"]):
    u = copy.deepcopy(next(x for x in com["users"] if x["email"] == joe["email"]))
    u.update(email=email, label=label, keys=[], user_id="", account_expires=0); com["users"].append(u)
    save("passkeys-com.json", com)
code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(14))
inv = json.load(open(f"{D}/guest-invites.json"))
inv["invites"].append({"code_hash": hashlib.sha256(code.encode()).hexdigest(), "target_email": email, "label": label,
                       "days": 14, "created": int(time.time()), "redeemed": False, "redeemed_at": 0})
save("guest-invites.json", inv)
open(f"/o/code-{label}", "w").write(code); os.chmod(f"/o/code-{label}", 0o600); os.chown(f"/o/code-{label}", 1000, 1000)
open(f"/o/{label}-email", "w").write(f"{label} {email}")
print(label, "invite made")
