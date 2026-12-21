#!/usr/bin/env python3
"""edit_nuc_config.py - move every OIDC client secret on the NUC out of plain files (2026-11-24).

After rotate_oidc_pass.py has put the new secrets in Pass and their pass:// refs in
secrets.refs, this rewrites the NUC config so no file holds a value:

- docker-compose.yml auth-nuc: OIDC_CLIENTS is built here from ${OIDC_SECRET_*:-}, which
  ~/bin/dc fills from Pass at start. `environment:` overrides the env_file, and the
  OIDC_CLIENTS line in auth.nuc.env is replaced by a comment. No auth code change needed:
  oidc.rs reads the same JSON as before. immich, wikijs, jasonwiki are dropped.
- homebox: HBOX_OIDC_CLIENT_SECRET from ${OIDC_SECRET_HOMEBOX:-}; line removed from .env.
- stirling-pdf: SECURITY_OAUTH2_CLIENTSECRET from ${OIDC_SECRET_STIRLING:-}; value removed
  from stirling.env.
- actual: ACTUAL_OPENID_CLIENT_SECRET from ${OIDC_SECRET_ACTUAL:-} instead of the secret
  file; Actual re-writes its DB openid row from env on every start (app run(): bootstrap
  forced), so the DB follows.

`:-` (empty when unset), not `:?`, matches the other refs and keeps plain `docker compose ps`
working; the cost is that a plain `docker compose up` gives empty secrets (auth logs
"ignored: no secret"). Always use ~/bin/dc.

Reads the client list (ids, redirect_uris, flags) from the archived env; never prints a value.
Run on the NUC after backups: python3 edit_nuc_config.py
"""
import json
import pathlib
import re
import sys

H = pathlib.Path.home()
NH = H / "nuc-homelab"
ARCH = H / "archive" / "2026-11-24" / "oidc-rotate" / "auth.nuc.env"
DROP = {"wikijs", "jasonwiki"}
VARS = {"stirling-pdf": "OIDC_SECRET_STIRLING", "tandoor": "OIDC_SECRET_TANDOOR",
        "kavita": "OIDC_SECRET_KAVITA", "homebox": "OIDC_SECRET_HOMEBOX",
        "jellyfin": "OIDC_SECRET_JELLYFIN", "audiobookshelf": "OIDC_SECRET_ABS",
        "synology-dsm": "OIDC_SECRET_DSM", "actual": "OIDC_SECRET_ACTUAL"}


def env_lines(p):
    return {l.split("=", 1)[0]: l.split("=", 1)[1] for l in p.read_text().splitlines()
            if "=" in l and not l.lstrip().startswith("#")}


def clients_block():
    old = json.loads(env_lines(ARCH)["OIDC_CLIENTS"])
    rows = []
    for c in old:
        cid = c["id"]
        if cid in DROP or cid.startswith("immich"):
            continue
        n = {"id": cid}
        if c.get("public"):
            n["public"] = True
        else:
            n["secret"] = "@@" + VARS[cid] + "@@"
        n["redirect_uris"] = c["redirect_uris"]
        for k in ("username",):
            if k in c:
                n[k] = c[k]
        rows.append(json.dumps(n, separators=(",", ":")).replace(
            '"@@' + VARS.get(cid, "x") + '@@"', '"${' + VARS.get(cid, "x") + ':-}"'))
    body = ",\n        ".join(rows)
    return ("      # OIDC clients (2026-11-24 rotation): the secrets come from Proton Pass through ~/bin/dc\n"
            "      # (secrets.refs OIDC_SECRET_*), never from a file. This overrides auth.nuc.env. Removed\n"
            "      # 2026-11-24: immich (not running), wikijs + jasonwiki (wikis retired). Plain `docker compose`\n"
            "      # leaves the secrets empty and the auth service then skips those clients: use ~/bin/dc.\n"
            "      - >-\n"
            "        OIDC_CLIENTS=[\n        " + body + "]\n"), len(rows)


def block_range(lines, name):
    s = lines.index(f"  {name}:")
    e = next(i for i in range(s + 1, len(lines)) if re.match(r"^  \S", lines[i]) or re.match(r"^\S", lines[i]))
    return s, e


def main():
    dc = NH / "docker-compose.yml"
    L = dc.read_text().split("\n")
    if any("OIDC_SECRET_" in l for l in L):
        sys.exit("compose already edited; nothing done")
    # auth-nuc: insert before its volumes:
    s, e = block_range(L, "auth-nuc")
    v = next(i for i in range(s, e) if L[i] == "    volumes:")
    blk, n = clients_block()
    L[v:v] = blk.rstrip("\n").split("\n")
    # homebox
    s, e = block_range(L, "homebox")
    i = next(i for i in range(s, e) if L[i].startswith("      - HBOX_OIDC_CLIENT_SECRET="))
    L[i] = "      - HBOX_OIDC_CLIENT_SECRET=${OIDC_SECRET_HOMEBOX:-}  # from Pass via ~/bin/dc (2026-11-24)"
    # stirling-pdf
    s, e = block_range(L, "stirling-pdf")
    i = next(i for i in range(s, e) if L[i].startswith("      - SECURITY_OAUTH2_CLIENTID="))
    L.insert(i + 1, "      - SECURITY_OAUTH2_CLIENTSECRET=${OIDC_SECRET_STIRLING:-}  # from Pass via ~/bin/dc (2026-11-24)")
    # actual
    s, e = block_range(L, "actual")
    i = next(i for i in range(s, e) if L[i].startswith("      - ACTUAL_OPENID_CLIENT_SECRET_FILE="))
    L[i] = "      - ACTUAL_OPENID_CLIENT_SECRET=${OIDC_SECRET_ACTUAL:-}  # from Pass via ~/bin/dc (2026-11-24); was a file"
    dc.write_text("\n".join(L))
    print(f"compose: auth-nuc OIDC_CLIENTS built from refs ({n} clients), homebox, stirling-pdf, actual repointed")

    # auth.nuc.env: drop the plain OIDC_CLIENTS line
    p = NH / "auth.nuc.env"
    out = [("# OIDC_CLIENTS moved 2026-11-24: built in docker-compose.yml (auth-nuc) from Pass refs. No secrets here."
            if l.startswith("OIDC_CLIENTS=") else l) for l in p.read_text().split("\n")]
    p.write_text("\n".join(out))
    # .env: drop HBOX_OIDC_CLIENT_SECRET
    p = NH / ".env"
    out = [("# HBOX_OIDC_CLIENT_SECRET moved 2026-11-24 to Pass (secrets.refs OIDC_SECRET_HOMEBOX)"
            if l.startswith("HBOX_OIDC_CLIENT_SECRET=") else l) for l in p.read_text().split("\n")]
    p.write_text("\n".join(out))
    # stirling.env: drop the value
    p = NH / "stirling.env"
    out = [("# SECURITY_OAUTH2_CLIENTSECRET moved 2026-11-24 to Pass (secrets.refs OIDC_SECRET_STIRLING),\n"
            "# set in docker-compose.yml. Rotate in Pass, then restart auth-nuc and stirling-pdf via ~/bin/dc."
            if l.startswith("SECURITY_OAUTH2_CLIENTSECRET=") else l) for l in p.read_text().split("\n")]
    p.write_text("\n".join(out))
    print("auth.nuc.env, .env, stirling.env: plain values replaced by comments")


if __name__ == "__main__":
    main()
