"""e2e_invite_nuc.py (2026-12-20): set up / clean up a throwaway person + invite for the invite-passkey end-to-end test.

setup:   adds "Invite Test" <invite-e2e-1220@invite.local> to people.json with NO password and must_change (Robin Lee's
         12-20 situation), mints a 1-day invite for it, writes the code to /tmp/e2e-invite-code (0600, never printed).
cleanup: removes that person from people.json and passkeys-com.json, its invites from guest-invites.json and the
         code file. Writes go through `docker exec auth-nuc` (the files belong to the container user), in place.
Prints counts only. Run on the NUC: python3 e2e_invite_nuc.py setup|cleanup|check
"""
import hashlib, json, os, secrets, subprocess, sys, time

EMAIL, LABEL = "invite-e2e-1220@invite.local", "Invite Test"
CODE_FILE = "/tmp/e2e-invite-code"


def rd(f):
    return json.loads(subprocess.run(["docker", "exec", "auth-nuc", "cat", f"/data/{f}"], capture_output=True,
                                     check=True).stdout)


def wr(f, data):
    subprocess.run(["docker", "exec", "-i", "auth-nuc", "sh", "-c", f"cat > /data/{f}"],
                   input=json.dumps(data, indent=2).encode(), check=True)


mode = sys.argv[1]
if mode == "setup":
    people = rd("people.json")
    assert not any(p["email"] == EMAIL for p in people)
    people.append({"email": EMAIL, "name": LABEL, "hash": "", "must_change": True, "added": int(time.time()),
                   "apps": ["home"], "apps_unrestricted": False})
    wr("people.json", people)
    pk = rd("passkeys-com.json")   # as the admin page does: a guest record that ends with the invite (1 day)
    pk["users"].append({"email": EMAIL, "label": LABEL, "guest": True, "account_expires": int(time.time()) + 86400,
                        "keys": []})
    wr("passkeys-com.json", pk)
    A = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    code = "".join(secrets.choice(A) for _ in range(14))
    inv = rd("guest-invites.json")
    inv["invites"].append({"code_hash": hashlib.sha256(code.upper().encode()).hexdigest(), "target_email": EMAIL,
                           "label": LABEL, "days": 1, "created": int(time.time()), "redeemed": False,
                           "redeemed_at": 0})
    wr("guest-invites.json", inv)
    fd = os.open(CODE_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, code.encode()); os.close(fd)
    print("setup: person added, invite minted, code length", len(code))
elif mode == "check":
    p = [p for p in rd("people.json") if p["email"] == EMAIL]
    pk = [u for u in rd("passkeys-com.json")["users"] if u["email"] == EMAIL]
    print("person:", bool(p), "has password:", bool(p and p[0]["hash"].strip()), "must_change:",
          p and p[0].get("must_change"), "| passkeys:", len(pk[0]["keys"]) if pk else 0,
          "| guest:", pk and pk[0].get("guest"), "account ends:", pk and pk[0].get("account_expires"),
          "passkey ends:", [k.get("expires") for k in pk[0]["keys"]] if pk else None)
elif mode == "cleanup":
    people = rd("people.json"); n = len(people)
    wr("people.json", [p for p in people if p["email"] != EMAIL])
    pk = rd("passkeys-com.json"); m = len(pk["users"])
    pk["users"] = [u for u in pk["users"] if u["email"] != EMAIL]; wr("passkeys-com.json", pk)
    inv = rd("guest-invites.json"); k = len(inv["invites"])
    inv["invites"] = [i for i in inv["invites"] if i.get("target_email") != EMAIL]; wr("guest-invites.json", inv)
    if os.path.exists(CODE_FILE):
        os.remove(CODE_FILE)
    print(f"cleanup: people {n}->{n - 1}, passkey users {m}->{len(pk['users'])}, invites {k}->{len(inv['invites'])}")
