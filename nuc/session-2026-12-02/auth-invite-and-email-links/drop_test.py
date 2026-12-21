# LIVE (2026-12-02, Jason: "Delete"): remove throwaway guest accounts by label from people.json,
# passkeys-com.json and guest-invites.json. Backups first (.bak-drop-<label>). Labels from argv.
import json, os, shutil, sys
D = "/d"
labels = set(sys.argv[1:])
def save(name, obj):
    tmp = f"{D}/.{name}.tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=2)
    shutil.copymode(f"{D}/{name}", tmp); st = os.stat(f"{D}/{name}"); os.chown(tmp, st.st_uid, st.st_gid)
    os.replace(tmp, f"{D}/{name}")
people = json.load(open(f"{D}/people.json"))
plist = people if isinstance(people, list) else people["people"]
emails = {p["email"] for p in plist if p.get("name") in labels}
assert emails and all(e.startswith("guest-test-") for e in emails), "only guest-test-* accounts"
for f in ("people.json", "passkeys-com.json", "guest-invites.json"):
    shutil.copy2(f"{D}/{f}", f"{D}/{f}.bak-drop-test")
plist[:] = [p for p in plist if p["email"] not in emails]
pk = json.load(open(f"{D}/passkeys-com.json")); pk["users"] = [u for u in pk["users"] if u["email"] not in emails]
inv = json.load(open(f"{D}/guest-invites.json")); inv["invites"] = [i for i in inv["invites"] if i["target_email"] not in emails]
save("people.json", people); save("passkeys-com.json", pk); save("guest-invites.json", inv)
print("removed", len(emails), "account(s):", sorted(labels))
