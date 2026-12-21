"""apply_pc_abs.py - new Audiobookshelf OIDC secret into its own DB on the PC (2026-11-24).

ABS keeps OpenID settings in /config/absdatabase.sqlite (settings table, key
'server-settings', field authOpenIDClientSecret); it has no env setting for it.
Run under pass-cli so the new value is in env:
  pass-cli run --env-file "C:\\Jasons New Site\\www\\ai-stack\\.env" -- python -I apply_pc_abs.py
Steps: stop ABS (so it cannot write the old value back from memory), back the DB up to
D:\\archive\\2026-11-24\\oidc-rotate\\, swap old for new with edit_volume_secret.py in a
throwaway container (values passed by env NAME only), start ABS. Prints counts only.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = Path(r"D:\archive\2026-11-24\oidc-rotate")


def main():
    new = os.environ.get("OIDC_SECRET_ABS", "")
    if len(new) < 32:
        sys.exit("OIDC_SECRET_ABS not injected; run under pass-cli run")
    raw = subprocess.run(["ssh", "server@100.64.0.10", "cat",
                          "/home/user/archive/2026-11-24/oidc-rotate/auth.nuc.env"],
                         capture_output=True, text=True, check=True).stdout
    env = dict(l.split("=", 1) for l in raw.splitlines() if "=" in l and not l.lstrip().startswith("#"))
    old = [c["secret"] for c in json.loads(env["OIDC_CLIENTS"]) if c["id"] == "audiobookshelf"][0]
    vol = subprocess.run(["docker", "inspect", "audiobookshelf", "--format",
                          "{{range .Mounts}}{{if eq .Destination \"/config\"}}{{.Name}}{{end}}{{end}}"],
                         capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["docker", "stop", "audiobookshelf"], check=True, capture_output=True)
    subprocess.run(["docker", "cp", "audiobookshelf:/config/absdatabase.sqlite",
                    str(ARCH / "abs-absdatabase.sqlite")], check=True)
    r = subprocess.run(["docker", "run", "--rm", "-e", "NEW", "-e", "OLD", "-v", f"{vol}:/v",
                        "-v", f"{HERE / 'edit_volume_secret.py'}:/e.py:ro", "python:3.12-slim",
                        "python", "-I", "/e.py", "audiobookshelf", "sqlite", "/v/absdatabase.sqlite",
                        "settings", "key", "server-settings", "value"],
                       env={**os.environ, "NEW": new, "OLD": old}, capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip()[-300:])
    subprocess.run(["docker", "start", "audiobookshelf"], check=True, capture_output=True)
    print("audiobookshelf started; volume", vol, "rc", r.returncode)


if __name__ == "__main__":
    main()
