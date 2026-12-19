"""List env/secret-reference files under the given roots (paths only, NUL-separated). Stdlib only: PC, NUC, Pi.

Jason 2026-12-13: save every .env file to Proton Pass (attachment + key-name list) and to the encrypted Drive copy.
Usage: python3 env_files_list.py ROOT [ROOT...]
Matches .env, .env.<name>, <name>.env, *.refs, secrets.refs; skips examples/templates, backups and junk folders.
"""
import os
import re
import sys

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "site-packages", "target", "dist", "build",
        ".cache", "archive", "backups", "#recycle", "@eaDir", ".Trash-1000", "pi-backup", "export-staging",
        "snap", ".local", ".npm", ".cargo", ".rustup"}
NAME = re.compile(r"(?i)^(\.env(\.[\w.-]+)?|[\w.-]+\.env|[\w.-]+\.refs)$")
NOT = re.compile(r"(?i)(example|sample|template|\.bak|before-|\.orig|\.old|~$|\.dist$)")

out = sys.stdout.buffer
for root in sys.argv[1:]:
    for d, dirs, files in os.walk(os.path.expanduser(root)):
        dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(("export-", "project-base"))]
        for f in files:
            if NAME.match(f) and not NOT.search(f):
                out.write(os.fsencode(os.path.join(d, f)) + b"\0")
