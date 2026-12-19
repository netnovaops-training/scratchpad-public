#!/usr/bin/env python3
"""nuc_env_merge.py - fold every NUC env/refs file into ONE ~/nuc-homelab/.env with no secrets in it (2026-12-07).

Jason 12-07: "Remove the extras and keep the main .env file. No more secrets there." After this, .env holds
plain settings plus `NAME=pass://<vault>/<item>/<field>` references only; `~/bin/dc` (pass run --env-file .env)
turns the references into values in memory at start. Runs ON the NUC (copy at D:\\scratchpad\\tools\\).

    python3 nuc_env_merge.py snapshot before     per-service env fingerprints from `dc config` + tickets/reviews
    python3 nuc_env_merge.py plan                names only: where each line goes, collisions, what becomes a ref
    python3 nuc_env_merge.py apply               1) whole-file rollback copy of every source into a Pass note
                                                 2) each plain secret -> its own Pass login item (read back, fp)
                                                 3) writes .env.new (mode 600) and mapping.json; changes nothing else
    python3 nuc_env_merge.py compare before after

Never prints a value: names, lengths, 8-char sha256 fingerprints only (pass-cli-safety). Values pass to Pass on
stdin only. Fingerprint files live in ~/archive/2026-12-07/env-merge/ (mode 600) and are deleted at the end.
Name rule: a NAME keeps its name unless the merged file already holds that NAME with a different value; then it
becomes <PREFIX>_<NAME> (PREFIX per source below) and the consumer maps it back (compose `- NAME=${PREFIX_NAME}`).
"""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

H = pathlib.Path.home()
D = H / "nuc-homelab"
OUT = H / "archive/2026-12-07/env-merge"
PASS = str(H / "bin/pass")
VAULT = "NUC services"
DATE = "2026-12-07"
# (path, prefix used only on a name clash, consumer)
SOURCES = [
    (D / ".env", "", "compose interpolation (dc)"),
    (D / "secrets.refs", "", "compose interpolation (dc)"),
    (D / "auth.nuc.env", "AUTH", "auth-nuc env_file; roomcam reads SMTP_* + MAIL_FROM"),
    (D / "admin.nuc.env", "ADMIN", "admin-nuc env_file"),
    (D / "paperless.env", "PAPERLESS", "paperless-ngx env_file"),
    (D / "diun.env", "DIUN", "diun env_file"),
    (D / "motion-alert.env", "MOTION", "motion-alert env_file (retired profile)"),
    (D / "web/caddy.nuc.env", "CADDY", "caddy-nuc env_file"),
    (D / "db.env", "GARDENDB", "no live reader (rotate_garden_dbadmin.py)"),
    (D / "tickets.refs", "TICKETS", "tickets container (deploy-nuc.sh)"),
    (D / "tickets.env", "TICKETS", "tickets container (deploy-nuc.sh)"),
    (D / "reviews.env", "REVIEWS", "reviews container (Projects/reviews/deploy-nuc.sh)"),
    (D / "livetv.refs", "LIVETV", "crons: test_livetv.py, refresh_guide.py"),
    (D / "bin/pr_queue.refs", "PRQ", "cron: pr_queue.py"),
]
DROPPED = [D / "duckdns.env", D / "noip-duc.env", D / "stirling.env"]  # retired / empty: rollback note only
SKIP = {("tickets.env", "GITEA_TOKEN")}  # burned 12-06; the live one is tickets.refs (-e wins over --env-file)
SECRET = {
    "MEILI_MASTER_KEY", "LOCAL_LLM_KEY", "HBOX_AUTH_API_KEY_PEPPER", "LITELLM_KEY", "SERVICE_KEY", "GEMINI_API_KEY",
    "MESSAGEJAY_DB_PASSWORD", "YT_API_KEY", "SPOTIFY_CLIENT_ID", "SHLINK_API_KEY", "INTAKE_KEY", "INTAKE_TOKEN",
    "PORTAINER_AGENT_SECRET", "AUTH_SECRET", "SMTP_PASSWORD", "LITELLM_MASTER_KEY", "ZEE_ACTION_TOKEN",
    "ADMIN_PASSWORD_HASH", "MYSQL_PASSWORD", "DB_PASS", "TELEGRAM_BOT_TOKEN", "PAPERLESS_SECRET_KEY", "GITHUB_TOKEN",
    "GITEA_TOKEN", "GOOGLE_CLIENT_SECRET", "APPS_SCRIPT_SECRET", "BACKLOG_KEY", "NOTES_KEY", "SECRETS_KEY",
    "DROP_KEY", "MOM_LINK", "TOKEN", "NOIP_PASSWORD",
}
LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$")


def fp(v) -> str:
    """8-char sha256 prefix; None stays 'None' so unset and empty differ."""
    return "None" if v is None else hashlib.sha256(str(v).encode()).hexdigest()[:8]


def unq(v: str) -> str:
    v = v.strip().replace("\r", "")
    return v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v


def parse(path: pathlib.Path):
    """[(name, value)] in file order; comments and blanks skipped."""
    if not path.exists():
        return []
    return [(m.group(1), unq(m.group(2))) for m in map(LINE.match, path.read_text().splitlines()) if m]


def pas(*args, inp=None):
    return subprocess.run([PASS, *args], input=inp, capture_output=True, text=True)


def resolve_fps(path: pathlib.Path) -> dict:
    """{NAME: fp} for every line of an env/refs file, refs resolved by `pass run` (values stay in the child)."""
    code = ("import os,sys,json,hashlib;n=json.loads(sys.argv[1]);"
            "print(json.dumps({k:(hashlib.sha256(os.environ[k].encode()).hexdigest()[:8] if k in os.environ "
            "else 'None') for k in n}))")
    names = [n for n, _ in parse(path)]
    r = subprocess.run([PASS, "run", "--env-file", str(path), "--", "python3", "-c", code, json.dumps(names)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"pass run failed on {path.name} (rc {r.returncode}): {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def snapshot(tag: str):
    OUT.mkdir(parents=True, exist_ok=True)
    os.chmod(OUT, 0o700)
    # --no-masking: pass run otherwise swaps every secret in the child's output for "<concealed by Proton Pass>"
    # (26 chars, fp d4db347d), which made every secret look changed. The output is hashed here, never shown.
    # snapshot TAG [COMPOSE_FILE REFS_FILE DOTENV] rebuilds an older layout (used for the "before" proof).
    compose, refs, dotenv = (sys.argv[3:6] if len(sys.argv) >= 6 else
                             (str(D / "docker-compose.yml"), str(D / ".env"), str(D / ".env")))
    cfg = subprocess.run([PASS, "run", "--no-masking", "--env-file", refs, "--", "docker", "compose",
                          "--project-directory", str(D), "-f", compose, "--env-file", dotenv,
                          "--profile", "*", "config", "--format", "json"], capture_output=True, text=True)
    if cfg.returncode != 0:
        sys.exit(f"dc config failed: {cfg.stderr.strip()[:300]}")
    snap = {"compose": {}, "containers": {}}
    for svc, spec in json.loads(cfg.stdout)["services"].items():
        env = spec.get("environment") or {}
        snap["compose"][svc] = {k: fp(v) for k, v in sorted(env.items())}
        vols = [v.get("source", "") for v in spec.get("volumes") or [] if isinstance(v, dict)]
        snap["compose"][svc]["__env_mounts__"] = fp(sorted(v for v in vols if v.endswith((".env", ".refs"))))
    for c in ("tickets", "reviews"):
        r = subprocess.run(["docker", "inspect", c, "--format", "{{json .Config.Env}}"], capture_output=True,
                           text=True)
        if r.returncode == 0:
            env = {}
            for kv in json.loads(r.stdout):
                k, _, v = kv.partition("=")
                env[k] = v  # later entries win, as in the container
            snap["containers"][c] = {k: fp(v) for k, v in sorted(env.items())}
    p = OUT / f"{tag}.json"
    p.write_text(json.dumps(snap, indent=1))
    os.chmod(p, 0o600)
    print(f"{p}: {len(snap['compose'])} services, containers {list(snap['containers'])}")


def compare(a: str, b: str):
    A, B = (json.loads((OUT / f"{t}.json").read_text()) for t in (a, b))
    diffs = 0
    for sect in ("compose", "containers"):
        for svc in sorted(set(A[sect]) | set(B[sect])):
            x, y = A[sect].get(svc, {}), B[sect].get(svc, {})
            for k in sorted(set(x) | set(y)):
                if x.get(k) != y.get(k):
                    diffs += 1
                    print(f"DIFF {sect}/{svc}: {k}  {x.get(k, 'absent')} -> {y.get(k, 'absent')}")
    print(f"{diffs} difference(s)")


def build(apply: bool):
    merged = {}   # name -> (value_or_ref, fp_of_resolved, source)
    mapping = {}  # "file:NAME" -> merged name
    order = []
    resolved = {}
    for path, prefix, consumer in SOURCES:
        rel = str(path.relative_to(D))
        rows = parse(path)
        if not rows:
            print(f"-- {rel}: missing or empty")
            continue
        fps = resolve_fps(path) if any(v.startswith("pass://") for _, v in rows) else {}
        print(f"-- {rel} ({consumer}): {len(rows)} lines")
        for name, v in rows:
            if (path.name, name) in SKIP:
                print(f"   {name}: skipped (dead value, see SKIP)")
                continue
            f = fps.get(name) if v.startswith("pass://") else fp(v)
            target = name
            if name in merged and merged[name][1] != f:
                target = f"{prefix}_{name}"
                print(f"   {name}: CLASH (fp {merged[name][1]} vs {f}) -> {target}")
            if target in merged:
                if merged[target][1] == f:
                    mapping[f"{rel}:{name}"] = target
                    continue
                sys.exit(f"second clash on {target}; add a rule")
            kind = "ref" if v.startswith("pass://") else ("SECRET" if name in SECRET else "setting")
            merged[target] = (v, f, rel, kind)
            mapping[f"{rel}:{name}"] = target
            order.append(target)
            resolved[target] = v
    print()
    secrets = [n for n in order if merged[n][3] == "SECRET"]
    print(f"merged: {len(order)} names; refs {sum(merged[n][3] == 'ref' for n in order)}, plain secrets to move "
          f"{len(secrets)}, settings {sum(merged[n][3] == 'setting' for n in order)}")
    for n in secrets:
        print(f"   to Pass: {n} (len {len(merged[n][0])}, fp {merged[n][1]}, from {merged[n][2]})")
    odd = [n for n in order if merged[n][3] == "setting" and ("$" in merged[n][0] or "#" in merged[n][0]
                                                                or " " in merged[n][0])]
    for n in odd:
        print(f"   note: setting {n} holds $, # or a space: written single-quoted")
    if not apply:
        return
    # 1) rollback notes, whole files, before anything changes
    for path in [p for p, _, _ in SOURCES] + DROPPED:
        if not path.exists():
            continue
        raw = path.read_text()
        title = f"env-backup {DATE} nuc {path.relative_to(D)}"
        if pas("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "note").returncode != 0:
            r = pas("item", "create", "note", "--vault-name", VAULT, "--from-template", "-",
                    inp=json.dumps({"title": title, "note": raw}))
            if r.returncode != 0:
                sys.exit(f"backup note for {title} FAILED (rc {r.returncode}): {r.stderr.strip()[:200]}; nothing changed")
        back = pas("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "note").stdout
        if fp(back.replace("\r", "").rstrip("\n")) != fp(raw.replace("\r", "").rstrip("\n")):
            sys.exit(f"backup note {title} read-back differs (len {len(back)} vs {len(raw)}); stopping")
        print(f"rollback note ok: {title}")
    # 2) plain secrets -> Pass items (same value -> same item)
    by_fp = {}
    for n in secrets:
        v, f = merged[n][0], merged[n][1]
        if f in by_fp:
            resolved[n] = by_fp[f]
            print(f"{n}: same value as an item made above, reusing its reference")
            continue
        title = f"NUC env {n} ({DATE})"
        if pas("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "username").returncode != 0:
            tpl = {"title": title, "username": n, "email": None, "password": v, "totp_uri": None, "urls": [],
                   "extra_fields": []}
            r = pas("item", "create", "login", "--vault-name", VAULT, "--from-template", "-", inp=json.dumps(tpl))
            if r.returncode != 0:
                sys.exit(f"{n}: Pass create failed (rc {r.returncode}); .env.new not written")
        back = pas("item", "view", "--vault-name", VAULT, "--item-title", title, "--field", "password").stdout.strip()
        if fp(back) != f:
            sys.exit(f"{n}: read-back differs (len {len(back)} vs {len(v)}); .env.new not written")
        ref = f"pass://{VAULT}/{title}/password"
        by_fp[f] = ref
        resolved[n] = ref
        print(f"{n}: in Pass (len {len(v)}, fp {f})")
    # 3) write .env.new grouped by source
    out = [f"# ~/nuc-homelab/.env - the ONE env file for the NUC ({DATE}, nuc_env_merge.py).",
           "# No secret values here: secrets are pass:// references, resolved in memory by `~/bin/dc`",
           "# (pass run --env-file .env). Never run plain `docker compose` here: references would reach containers",
           "# as text. Rollback copies of the old files: Pass notes \"env-backup 2026-12-07 nuc <file>\" (NUC services).",
           ""]
    last = None
    for n in order:
        src = merged[n][2]
        if src != last:
            out += ["", f"# --- from {src} ---"]
            last = src
        v = resolved[n]
        if not v.startswith("pass://") and re.search(r"[$#\s'\"]", v):
            if "'" in v:
                sys.exit(f"{n}: setting holds a single quote; handle by hand")
            v = f"'{v}'"
        out.append(f"{n}={v}")
    new = D / ".env.new"
    new.write_text("\n".join(out) + "\n")
    os.chmod(new, 0o600)
    (OUT / "mapping.json").write_text(json.dumps(mapping, indent=1))
    os.chmod(OUT / "mapping.json", 0o600)
    # 4) proof: every merged name resolves to the same fingerprint as its source line
    got = resolve_fps(new)
    bad = [n for n in order if got.get(n) != merged[n][1]]
    print(f".env.new written ({len(order)} names); resolved-fingerprint check: "
          f"{'all match' if not bad else 'MISMATCH ' + ', '.join(bad)}")
    plain = [n for n in order if n in SECRET and not resolved[n].startswith("pass://")]
    print(f"plain secrets left in .env.new: {plain or 'none'}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if cmd == "snapshot":
        snapshot(sys.argv[2])
    elif cmd == "compare":
        compare(sys.argv[2], sys.argv[3])
    else:
        build(cmd == "apply")
