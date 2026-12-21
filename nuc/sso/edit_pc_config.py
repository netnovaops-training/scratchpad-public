"""edit_pc_config.py - PC side of the 2026-11-24 OIDC rotation (ai-stack).

- .env: adds OIDC_SECRET_* = pass://NUC services/OIDC client <name> (2026-11-24)/password
  (references only), and comments out OIDC_CLIENTS (it pointed at the Pass item
  "ai-stack OIDC_CLIENTS", which holds the OLD leaked secrets).
- docker-compose.web.yml auth: OIDC_CLIENTS built from the same ${OIDC_SECRET_*:-} refs,
  identical client list to the NUC (immich, wikijs, jasonwiki dropped).
- docker-compose.web.yml tandoor: the plain secret in SOCIALACCOUNT_PROVIDERS becomes
  ${OIDC_SECRET_TANDOOR:-}.
ai-compose.cmd (pass-cli run) fills them at start. Never reads or prints a secret value:
the tandoor value is located by its JSON position, not by content.
Run on the PC after backing up both files: python -I edit_pc_config.py
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(r"C:\Jasons New Site\www\ai-stack")
VARS = {"stirling-pdf": "OIDC_SECRET_STIRLING", "tandoor": "OIDC_SECRET_TANDOOR",
        "kavita": "OIDC_SECRET_KAVITA", "homebox": "OIDC_SECRET_HOMEBOX",
        "jellyfin": "OIDC_SECRET_JELLYFIN", "audiobookshelf": "OIDC_SECRET_ABS",
        "synology-dsm": "OIDC_SECRET_DSM", "actual": "OIDC_SECRET_ACTUAL"}


def nuc_block():
    """Copy the NUC compose's OIDC_CLIENTS block (refs only, no values) and re-indent for the PC file."""
    y = subprocess.run(["ssh", "server@100.64.0.10", "cat", "/home/user/nuc-homelab/docker-compose.yml"],
                       capture_output=True, text=True, check=True).stdout.split("\n")
    s = next(i for i, l in enumerate(y) if l.strip() == "OIDC_CLIENTS=[")
    e = next(i for i in range(s + 1, len(y)) if y[i].rstrip().endswith("}]"))
    body = y[s:e + 1]
    assert all("secret\":\"" not in l or "${OIDC_SECRET_" in l for l in body), "unexpected literal secret"
    return body


def main():
    env = ROOT / ".env"
    t = env.read_text(encoding="utf-8")
    if "OIDC_SECRET_" not in t:
        lines = t.split("\n")
        lines = [("# " + l + "   # retired 2026-11-24: that Pass item holds the old leaked secrets; see OIDC_SECRET_* below"
                  if l.startswith("OIDC_CLIENTS=") else l) for l in lines]
        add = ["# OIDC client secrets (2026-11-24 rotation). The auth service's OIDC_CLIENTS and Tandoor read these.",
               *[f"{v}=pass://NUC services/OIDC client {c} (2026-11-24)/password" for c, v in VARS.items()]]
        env.write_text("\n".join(lines).rstrip("\n") + "\n" + "\n".join(add) + "\n", encoding="utf-8", newline="\n")
        print(".env: OIDC_CLIENTS commented out, 8 references added")

    dc = ROOT / "docker-compose.web.yml"
    L = dc.read_text(encoding="utf-8").split("\n")
    i = next(i for i, l in enumerate(L) if l.strip() == "- 'OIDC_CLIENTS=${OIDC_CLIENTS:-}'")
    ind = L[i][:len(L[i]) - len(L[i].lstrip())]
    body = nuc_block()
    new = [ind + "# 2026-11-24: built from Pass refs (OIDC_SECRET_* in .env) like the NUC; immich, wikijs, jasonwiki removed.",
           ind + "- >-"] + [ind + "  " + l.strip() for l in body]
    L[i:i + 1] = new
    # tandoor: replace the value of "secret" inside SOCIALACCOUNT_PROVIDERS, located structurally
    j = next(j for j, l in enumerate(L) if l.strip().startswith("- SOCIALACCOUNT_PROVIDERS="))
    pre, val = L[j].split("=", 1)
    js = json.loads(val)
    app = js["openid_connect"]["APPS"][0]
    assert app["client_id"] == "tandoor"
    app["secret"] = "@@T@@"
    L[j] = pre + "=" + json.dumps(js, separators=(",", ":")).replace("@@T@@", "${OIDC_SECRET_TANDOOR:-}")
    dc.write_text("\n".join(L), encoding="utf-8", newline="\n")
    print(f"docker-compose.web.yml: auth OIDC_CLIENTS from refs ({len(body)} lines), tandoor secret from ref")


if __name__ == "__main__":
    main()
