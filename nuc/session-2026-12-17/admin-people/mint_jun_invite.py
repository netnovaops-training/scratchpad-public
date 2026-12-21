"""One-off 12-17: a fresh 14-day invite for the existing "Robin Lee" guest account, same code rules as
common::guest_invite (14 chars, no O/0/I/1, sha256 of the upper-case code), link saved for Admin's open list.
Cancels the two unused older Robin invites. Never prints the code. Backups next to the files (*.before-robin-1217)."""
import hashlib, json, pathlib, secrets, shutil, time
D = pathlib.Path.home() / "nuc-homelab/auth-data"
INV, LNK = D / "guest-invites.json", D / "guest-invite-links.json"
TARGET, LABEL = "guest-robin-lee-0fb6bb3b@invite.local", "Robin Lee"
A = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
code = "".join(secrets.choice(A) for _ in range(14))
h = hashlib.sha256(code.upper().encode()).hexdigest()
shutil.copy2(INV, INV.with_suffix(".json.before-robin-1217"))
store = json.loads(INV.read_text())
before = len(store["invites"])
store["invites"] = [i for i in store["invites"] if i.get("redeemed") or "robin" not in i.get("label", "").lower()]
store["invites"].append({"code_hash": h, "target_email": TARGET, "label": LABEL, "days": 14,
                         "created": int(time.time()), "redeemed": False, "redeemed_at": 0})
tmp = INV.with_suffix(".json.tmp"); tmp.write_text(json.dumps(store, indent=2)); tmp.replace(INV)
links = json.loads(LNK.read_text()) if LNK.exists() else []
links.append({"code_hash": h, "label": LABEL, "link": f"https://example.com/auth/invite?c={code}"})
tmp = LNK.with_suffix(".json.tmp"); tmp.write_text(json.dumps(links, indent=2)); tmp.replace(LNK)
print(f"invites {before} -> {len(store['invites'])} (removed {before + 1 - len(store['invites'])} unused Robin), link saved, code len {len(code)}")
