"""Save every env / secret file into Proton Pass: one Note item per file (key NAMES only) + the file as an attachment.

Jason 2026-12-13: "Save the files for the .env in proton ... replace [old versions] ... as attachments ... list the
files in the env rather than describe so I have a uniform list that is not outdated."
Vault "Env files". Item title: "env-file <machine> <path>" (no date: re-runs replace the item). Note body: date,
machine, path, then one KEY name per line (values only in the attachment). Plus item "env-files INDEX" listing every
file. Re-run: an existing item is moved to the Pass trash (recoverable 30 days) and created fresh, so the newest
attachment is the only one. Values are never printed; output is counts only.
Run on the PC: py -3.14 -I D:/scratchpad/tools/env_to_pass.py [--dry-run]
"""
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile

VAULT = "Env files"
NUC = ["ssh", "server@100.64.0.10"]
PI = ["ssh", "-J", "server@100.64.0.10", "-p", "850", "jason@100.64.0.11"]
FILES = {
    "pc": [
        r"C:\Jasons New Site\www\ai-stack\.env", r"C:\Jasons New Site\www\ai-stack\authentik\secrets.env",
        r"C:\Jasons New Site\www\ai-stack\pi\.env", r"C:\Jasons New Site\www\site-shell\mcp-gateway.env",
        r"C:\Users\USER\Projects\site-export\gitea-token.env",
        r"C:\Users\USER\Projects\site-export\wt\sprout-pals\signing.env",
        r"D:\scratchpad\nuc\session-2026-11-30\t1156\gw-master.refs", r"D:\scratchpad\nuc\session-2026-11-30\team\keys.refs",
        r"D:\scratchpad\nuc\session-2026-12-03\print-dammit\tools\gw-master.refs",
        r"D:\scratchpad\nuc\session-2026-12-09\loops\crawl.refs", r"D:\scratchpad\nuc\session-2026-12-09\p1-rotate\nas.refs",
    ],
    "nuc": [
        "~/nuc-homelab/.env", "~/nuc-homelab/photo-bridge/.env", "~/nuc-homelab/ci/runner.env",
        "~/nuc-homelab/logging/.env", "~/nuc-homelab/home-cards/home.refs", "~/.config/garden-drop/garden-drop.env",
        "~/litellm-gw-tools/studio.refs", "~/litellm-gw-tools/hermes.refs", "~/litellm-gw-tools/helpers.refs",
        "~/litellm-gw-tools/master.refs",
        "~/weather-validation-src/weather-validation/secrets/ref_client.env",
        "~/weather-validation-src/weather-validation/secrets/fc_client.env",
        "~/weather-validation-src/weather-validation/secrets/nightly_client.env",
        "~/.secrets/messagejay/env-20261001-005604.key", "~/.secrets/actual/api-session",
        "~/.secrets/simplefin/access_url",
    ],
    "pi": [
        "~/Jasons-Site/pi/secrets.refs", "~/Jasons-Site/pi/.env", "~/.secrets/secrets-page/web.refs.env",
        "~/.secrets/secrets-page/web.env",
    ],
}
KEY = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", re.M)
ENV = dict(os.environ, PROTON_PASS_KEY_PROVIDER="fs")


def pc(*a, **kw):
    return subprocess.run(["pass-cli", *a], capture_output=True, env=ENV, **kw)


def fetch(machine, path):
    if machine == "pc":
        return open(path, "rb").read()
    cmd = (NUC if machine == "nuc" else PI) + [f"cat {path}"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:   # root-owned container secrets (weather-validation): passwordless sudo read
        r = subprocess.run(cmd[:-1] + [f"sudo -n cat {path}"], capture_output=True)
    if r.returncode:
        raise OSError(f"cannot read {machine}:{path}")
    return r.stdout


def titles():
    r = pc("item", "list", VAULT, "--output", "json")
    if r.returncode:
        return set()
    d = json.loads(r.stdout or b"[]")
    items = d if isinstance(d, list) else d.get("items", [])
    return {(i.get("title") or i.get("content", {}).get("title") or ""): i.get("id") for i in items
            if i.get("state") != "Trashed"}   # title -> id (trash by title fails for titles with paths, 12-13)


def main():
    dry = "--dry-run" in sys.argv
    today = datetime.date.today().isoformat()
    if not dry and pc("vault", "list").stdout.decode().find(f": {VAULT}") < 0:
        if pc("vault", "create", "--name", VAULT).returncode:
            sys.exit("could not create vault")
    have = {} if dry else titles()
    index, ok, bad = [], 0, 0
    with tempfile.TemporaryDirectory(prefix="envsync-") as tmp:
        for machine, paths in FILES.items():
            for p in paths:
                title = f"env-file {machine} {p}"
                try:
                    data = fetch(machine, p)
                except OSError as e:
                    print("MISSING", e)
                    bad += 1
                    continue
                keys = sorted(set(KEY.findall(data.decode("utf-8", "replace"))))
                index.append(f"{machine}\t{p}\t{len(keys)} keys\t{len(data)} bytes")
                if dry:
                    ok += 1
                    continue
                note = (f"Updated {today} by env_to_pass.py. Machine: {machine}. Path: {p}\n"
                        f"The file itself is the attachment. Keys ({len(keys)}):\n" +
                        ("\n".join(keys) if keys else "(single secret value, no KEY= lines)"))
                if title in have:
                    pc("item", "trash", "--vault-name", VAULT, f"--item-id={have[title]}")
                r = pc("item", "create", "note", "--vault-name", VAULT, "--title", title, "--note", note)
                f = os.path.join(tmp, os.path.basename(p.replace("\\", "/")) or "env")
                with open(f, "wb") as fh:
                    fh.write(data)
                u = pc("item", "attachment", "upload", "--vault-name", VAULT, "--item-title", title, "--file", f)
                os.remove(f)
                if r.returncode or u.returncode:
                    print("FAIL", machine, p, "create" if r.returncode else "attach")
                    bad += 1
                else:
                    ok += 1
    body = f"Updated {today} by env_to_pass.py. machine, path, key count, size:\n" + "\n".join(index)
    if not dry:
        if "env-files INDEX" in have:
            pc("item", "trash", "--vault-name", VAULT, f"--item-id={have['env-files INDEX']}")
        pc("item", "create", "note", "--vault-name", VAULT, "--title", "env-files INDEX", "--note", body)
    print(body if dry else f"saved {ok}, failed {bad}")


if __name__ == "__main__":
    main()
