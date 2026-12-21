"""Rotate the Pi stack's N8N_ENCRYPTION_KEY and FIREFOX_PASSWORD in Pass (2026-12-09).
Both were still live in ~/stack/.env.bak-20261123-wgkey (+ identical copy). Values made in-process,
written with pass-cli item update, read back and compared in-process. Prints names only."""
import os, secrets, string, subprocess, sys
os.environ["PROTON_PASS_KEY_PROVIDER"] = "fs"
NEW = {
    "Pi stack N8N_ENCRYPTION_KEY (2026-11-24)": secrets.token_hex(32),
    "Pi stack FIREFOX_PASSWORD (2026-11-24)": "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(24)),
}
for title, val in NEW.items():
    r = subprocess.run(["pass-cli", "item", "update", "--vault-name", "NUC services", "--item-title", title,
                        "--field", "password=" + val], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"update failed: {title} rc {r.returncode}")
    back = subprocess.run(["pass-cli", "item", "view", "--vault-name", "NUC services", "--item-title", title,
                           "--field", "password"], capture_output=True, text=True).stdout.strip()
    print(("ok: " if back == val else "MISMATCH: ") + title)
