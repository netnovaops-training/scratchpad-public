"""Create the SparkyFitness secrets in Proton Pass (vault NUC services), one login item each.
Values are generated here and piped to pass-cli on stdin; nothing is printed except item titles + exit codes."""
import json, secrets, subprocess
ITEMS = {
    "SparkyFitness DB password": secrets.token_urlsafe(32),
    "SparkyFitness app DB password": secrets.token_urlsafe(32),
    "SparkyFitness API encryption key": secrets.token_hex(32),  # app wants 64 hex chars
    "SparkyFitness auth secret": secrets.token_urlsafe(48),
}
for title, val in ITEMS.items():
    tpl = {"title": title, "username": "sparky", "email": None, "password": val,
           "totp_uri": None, "urls": ["https://fitness.example.com/"], "extra_fields": []}
    r = subprocess.run(["pass-cli", "item", "create", "login", "--vault-name", "NUC services", "--from-template", "-"],
                       input=json.dumps(tpl), text=True, capture_output=True)
    print(title, "rc", r.returncode, (r.stderr or "")[:120].replace(val, "<v>"))
