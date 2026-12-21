"""Compare the WireGuard config in the Pass note with the live key field (2026-12-09). Prints facts only."""
import os, re, subprocess
os.environ["PROTON_PASS_KEY_PROVIDER"] = "fs"
def field(f):
    return subprocess.run(["pass-cli", "item", "view", "--vault-name", "Rotated", "--item-title",
                           "NUC Tor WireGuard key", "--field", f], capture_output=True, text=True).stdout.strip()
pw, note = field("password"), field("note")
print("password field length", len(pw), "| note length", len(note))
print("note has [Interface]:", "[Interface]" in note, "| [Peer]:", "[Peer]" in note)
keys = re.findall(r"PrivateKey\s*=\s*(\S+)", note)
print("PrivateKeys in note:", len(keys), "| any equals live key:", any(k == pw for k in keys))
for k in ("Endpoint", "Address", "DNS", "PublicKey"):
    print(k, "present:", bool(re.search(rf"^{k}\s*=", note, re.M)))
for line in note.splitlines():
    if line.strip().startswith("#") or re.match(r"\s*(Endpoint|Address)\s*=", line):
        print("  ", line.strip()[:90])
