#!/usr/bin/env python3
"""nuc_compose_envfile_to_env.py - step 2 of the NUC one-.env merge (2026-12-07, after nuc_env_merge.py apply).

    python3 nuc_compose_envfile_to_env.py          dry run: prints what changes (names only)
    python3 nuc_compose_envfile_to_env.py --apply  rewrites ~/nuc-homelab/docker-compose.yml (backup in archive)

Compose `env_file:` copies lines into a container as text, so a pass:// reference there would reach the app
unresolved. Each env_file service instead lists its variables under `environment:` as `- NAME=${MERGED}`;
compose fills ${MERGED} from ~/nuc-homelab/.env, whose references `~/bin/dc` resolves in memory.
Names come from ~/archive/2026-12-07/env-merge/mapping.json ("<file>:<NAME>" -> merged name). A variable the
service already sets itself under environment: is skipped (environment beat env_file before, so nothing changes).
Retired services (duckdns, noip-duc) and the empty stirling.env just lose the env_file line.
roomcam: the ./auth.nuc.env file mount becomes SMTP_* + MAIL_FROM variables (roomcam.py reads env first).
messagejay-setupbot (retired): its auth.nuc.env file mount is removed.
Proof is nuc_env_merge.py snapshot after + compare before after: resolved env per service must not change
(except roomcam gaining the 5 SMTP variables and losing the file mount).
"""
import json
import pathlib
import re
import shutil
import sys

H = pathlib.Path.home()
C = H / "nuc-homelab/docker-compose.yml"
MAP = json.loads((H / "archive/2026-12-07/env-merge/mapping.json").read_text())
APPLY = "--apply" in sys.argv
JOBS = [  # service, env_file path as written in compose, mapping file key ("" = drop line only)
    ("auth-nuc", "./auth.nuc.env", "auth.nuc.env"),
    ("admin-nuc", "./admin.nuc.env", "admin.nuc.env"),
    ("paperless-ngx", "./paperless.env", "paperless.env"),
    ("diun", "./diun.env", "diun.env"),
    ("motion-alert", "./motion-alert.env", "motion-alert.env"),
    ("caddy-nuc", "./web/caddy.nuc.env", "web/caddy.nuc.env"),
    ("stirling-pdf", "./stirling.env", ""),
    ("duckdns", "./duckdns.env", ""),
    ("noip-duc", "./noip-duc.env", ""),
]
NOTE = "      # 2026-12-07: was env_file {f}; now from ~/nuc-homelab/.env (secrets = pass:// refs, ~/bin/dc resolves)"

lines = C.read_text().split("\n")


def block(svc):
    """(start, end) line indexes of a top-level service block (2-space key)."""
    s = next(i for i, l in enumerate(lines) if re.match(rf"^  {re.escape(svc)}:(\s|$)", l))
    e = next((i for i in range(s + 1, len(lines)) if re.match(r"^  [A-Za-z0-9_-]+:", l := lines[i])
              or re.match(r"^[A-Za-z]", lines[i])), len(lines))
    return s, e


for svc, path, key in JOBS:
    s, e = block(svc)
    i = next((j for j in range(s, e) if lines[j] == "    env_file:"), None)
    if i is None or lines[i + 1].strip() != f"- {path}":
        sys.exit(f"{svc}: env_file block not as expected; stopping, nothing written")
    del lines[i:i + 2]
    e -= 2
    if not key:
        print(f"{svc}: env_file {path} removed (retired or empty)")
        continue
    names = [(k.split(":", 1)[1], v) for k, v in MAP.items() if k.split(":", 1)[0] == key]
    env_i = next((j for j in range(s, e) if lines[j] == "    environment:"), None)
    have = set()
    if env_i is not None:
        for j in range(env_i + 1, e):
            if re.match(r"^    \S", lines[j]):
                break
            m = re.match(r"^      - ([A-Za-z_][A-Za-z0-9_]*)(=|$)", lines[j])
            if m:
                have.add(m.group(1))
    new = [NOTE.format(f=path)] + [f"      - {n}=${{{m}}}" for n, m in names if n not in have]
    skipped = [n for n, _ in names if n in have]
    if env_i is None:
        lines[i:i] = ["    environment:"] + new
    else:
        lines[env_i + 1:env_i + 1] = new
    print(f"{svc}: {len(new) - 1} variable(s) from {path}; already set by the service, skipped: {skipped or 'none'}")

# roomcam: file mount -> variables
s, e = block("roomcam")
m = [j for j in range(s, e) if lines[j].strip() == "- ./auth.nuc.env:/secrets/auth.env:ro"]
env_i = next((j for j in range(s, e) if lines[j] == "    environment:"), None)
if len(m) != 1 or env_i is None:
    sys.exit("roomcam: mount or environment not as expected; stopping, nothing written")
del lines[m[0]]
lines[env_i + 1:env_i + 1] = [
    "      # 2026-12-07: SMTP settings as variables (was the ./auth.nuc.env file mounted at /secrets/auth.env)"] + \
    [f"      - {n}=${{{MAP['auth.nuc.env:' + n]}}}" for n in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD",
                                                         "MAIL_FROM")]
print("roomcam: auth.nuc.env mount -> 5 SMTP variables")

s, e = block("messagejay-setupbot")
m = [j for j in range(s, e) if lines[j].strip() == "- /home/user/nuc-homelab/auth.nuc.env:/data/mail.env:ro"]
if len(m) != 1:
    sys.exit("messagejay-setupbot: mount not found; stopping, nothing written")
lines[m[0]] = "      # 2026-12-07: auth.nuc.env mount removed (file merged into .env; this service is retired)"
print("messagejay-setupbot: auth.nuc.env mount removed (retired)")

if APPLY:
    bak = H / "archive/2026-12-07/env-merge/docker-compose.yml.before"
    shutil.copy2(C, bak)
    C.write_text("\n".join(lines))
    print(f"written; backup {bak}")
else:
    print("dry run: nothing written")
