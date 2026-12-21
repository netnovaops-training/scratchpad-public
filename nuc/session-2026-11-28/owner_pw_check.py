"""Booleans only per person: name, has password hash, must_change, passkey_only, passkey count, owner flag. No emails or hashes printed."""
import json, subprocess
def run(*a): return subprocess.run(["docker", "exec", "auth-nuc", *a], capture_output=True, text=True).stdout
ppl = json.loads(run("cat", "/data/people.json"))
pk = {u.get("email", "").strip().lower(): u for u in json.loads(run("cat", "/data/passkeys.json")).get("users", [])}
owners = {e.strip().lower() for e in run("printenv", "AUTH_OWNER_EMAILS").split(",") if e.strip()}
for p in ppl:
    e = p.get("email", "").strip().lower(); u = pk.get(e, {})
    print(f"{p.get('name','?'):12} owner={e in owners} has_hash={bool(p.get('hash'))} must_change={bool(p.get('must_change'))} passkey_only={u.get('passkey_only', False)} passkeys={len(u.get('keys', []))}")
print("owner emails set:", len(owners), "| matched a person:", sum(1 for p in ppl if p.get('email','').strip().lower() in owners))
