#!/usr/bin/env python3
"""nd_plugins_sync.py (Pi, 2026-12-08): keep Navidrome's plugin folder in step with ~/stack/navidrome-plugins.txt.
Jason asked for a plugin "library" he can add to and remove from. Navidrome has no plugin store, so:
  - each listed GitHub repo: newest release's .ndp, checked against GitHub's sha256 digest, written atomically
    into /data/plugins inside the navidrome container (tmp file + rename; Navidrome's AutoReload picks it up);
  - a plugin this script installed whose line is gone from the list is deleted;
  - plugin files Jason dropped in by hand are never touched (only names in the state file are managed).
State: ~/stack/navidrome-plugins.state.json. Log: ~/nd-plugins-sync.log. Our own replacement for depau/ndpm
(7 stars, one release; not run here). Cron: hourly. Exit 1 if anything failed."""
import hashlib, json, os, re, subprocess, sys, time, urllib.request

HOME = os.path.expanduser("~")
LIST = os.path.join(HOME, "stack", "navidrome-plugins.txt")
STATE = os.path.join(HOME, "stack", "navidrome-plugins.state.json")
LOG = os.path.join(HOME, "nd-plugins-sync.log")
C, DIR = "navidrome", "/data/plugins"
NO_WRITE = {"nd-lyrics", "mood-playlists", "audiomuseai"}  # plugin ids (file name without .ndp)
UA = {"User-Agent": "homelab-nd-plugins-sync", "Accept": "application/vnd.github+json"}


def log(msg):
    line = time.strftime("%F %T ") + msg
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()


def dexec(cmd, data=None):
    return subprocess.run(["docker", "exec", "-i", C, "sh", "-c", cmd], input=data, capture_output=True)


repos = []
for raw in open(LIST):
    line = raw.split("#", 1)[0].strip()
    if re.fullmatch(r"[\w.-]+/[\w.-]+", line):
        repos.append(line)
state = json.load(open(STATE)) if os.path.exists(STATE) else {}
bad = 0
changed = False
for repo in repos:
    try:
        rel = json.loads(get(f"https://api.github.com/repos/{repo}/releases/latest"))
        assets = [a for a in rel.get("assets", []) if a["name"].endswith(".ndp")]
        if len(assets) != 1:
            raise RuntimeError(f"{len(assets)} .ndp files in release {rel.get('tag_name')}")
        a = assets[0]
        have = state.get(repo, {})
        if have.get("tag") == rel["tag_name"] and have.get("file") == a["name"]:
            continue
        blob = get(a["browser_download_url"])
        want = (a.get("digest") or "").removeprefix("sha256:")
        got = hashlib.sha256(blob).hexdigest()
        if want and want != got:
            raise RuntimeError("sha256 does not match GitHub's digest")
        if blob[:2] != b"PK":
            raise RuntimeError("not a zip/.ndp file")
        name = a["name"]
        r = dexec(f"mkdir -p {DIR} && cat > {DIR}/{name}.tmp && mv {DIR}/{name}.tmp {DIR}/{name}", blob)
        if r.returncode:
            raise RuntimeError("write failed: " + r.stderr.decode()[-120:])
        if have.get("file") and have["file"] != name:
            dexec(f"rm -f {DIR}/{have['file']}")
        state[repo] = {"tag": rel["tag_name"], "file": name, "sha256": got}
        changed = True
        log(f"INSTALLED {repo} {rel['tag_name']} -> {name} (sha {got[:12]}, {'verified' if want else 'no digest'})")
    except Exception as e:
        bad += 1
        log(f"FAILED {repo}: {e}")
for repo in [r for r in state if r not in repos]:
    f = state.pop(repo)["file"]
    dexec(f"rm -f {DIR}/{f}")
    changed = True
    log(f"REMOVED {repo} ({f}): no longer in the list")
json.dump(state, open(STATE, "w"), indent=1)
# Navidrome's AutoReload watcher failed on this Pi ("Failed to start plugin file watcher" error="no space left on
# device" = the inotify instance limit, 128, is used up; raising it needs sudo). So after any change, ask Navidrome
# to re-discover the folder itself (same as the Rescan button). Verified 2026-12-08: 3 plugins discovered, all off.
if changed:
    r = dexec("/app/navidrome plugin rescan >/dev/null 2>&1 && /app/navidrome plugin list 2>/dev/null | tail -n +2")
    ids = [l.split()[0] for l in r.stdout.decode().splitlines() if l.strip()]
    log("RESCAN rc %d: %s" % (r.returncode, " | ".join(ids)))
    # Plugins that may reach any host never get write access to the music (Jason: full control over the library).
    for pid in [p for p in NO_WRITE if p in ids]:
        w = dexec(f"/app/navidrome plugin edit {pid} --no-write-access >/dev/null 2>&1")
        log(f"NO-WRITE {pid} rc {w.returncode}")
sys.exit(1 if bad else 0)
