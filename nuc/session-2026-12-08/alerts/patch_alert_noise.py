"""12-08 Jason: "fix egress and miner, I get too many emails". Run on the NUC: python3 patch_alert_noise.py

miner_watch.py (17-19 alerts a day on 12-07/08, each a mail): every one was a short-lived one-off container with a
random Docker name (gitleaks/trivy/zap/semgrep scans, `caddy validate`, alpine helpers, music-sort runs), mailed
once as NEW and again as "cleared".
  - An unknown container must be seen on 2 runs in a row (10 min) before it mails. A miner keeps running, so it
    is still caught 5 minutes later. "cleared" mails only for a container whose NEW was mailed.
  - The known list accepts `image:<prefix>` lines: containers from those images never alert (our own tools).
  - CPU over 80 % is unchanged: it is already a 15-minute average and mails at once.
egress_watch.py (1-2 alert pairs on most days): mostly single 5-minute bursts (NAS copies, scp). The upload rule
now needs 2 runs in a row over the limit (10 min) before it mails. The Caddy one-client rule is unchanged."""
from pathlib import Path

H = Path.home() / "hwmon"


def sub(p, old, new):
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (p.name, old[:60])
    p.write_text(s.replace(old, new, 1), encoding="utf-8")


m = H / "miner_watch.py"
sub(m, '''OUTCOME 2026-12-02: written by autopilot; --dry and the first real run are in the ticket's Review line.
''', '''OUTCOME 2026-12-02: written by autopilot; --dry and the first real run are in the ticket's Review line.
2026-12-08 (Jason: too many mails; 17-19 alerts a day, all one-off tool containers with random names):
  an unknown container mails only when seen on 2 runs in a row (10 min); "cleared" only if its NEW was mailed;
  `image:<prefix>` lines in the known list skip our own tool images. CPU rule unchanged.
''')
sub(m, '''    return {ln.strip() for ln in KNOWN.read_text().splitlines() if ln.strip() and not ln.startswith("#")}
''', '''    return {ln.strip() for ln in KNOWN.read_text().splitlines() if ln.strip() and not ln.startswith("#")}


def trusted_image(image: str, known: set) -> bool:
    """True if the image starts with an `image:<prefix>` line of the known list (our own scan/tool images)."""
    return any(image.startswith(k[6:]) for k in known if k.startswith("image:") and len(k) > 6)
''')
sub(m, '''    for name in sorted(set(cur) - known_names(cur)):
        conds[f"ctr|{name}"] = f"unknown container on the NUC: {name} (image {cur[name]})"
    try:
        old = json.loads(STATE.read_text()).get("conds", {})
    except (OSError, ValueError):
        old = {}
    lines = [f"NEW: {conds[k]}" for k in sorted(set(conds) - set(old))]
    lines += [f"cleared: {old[k]}" for k in sorted(set(old) - set(conds))]
''', '''    known = known_names(cur)
    for name in sorted(set(cur) - known):
        if not trusted_image(cur[name], known):
            conds[f"ctr|{name}"] = f"unknown container on the NUC: {name} (image {cur[name]})"
    try:
        st = json.loads(STATE.read_text())
    except (OSError, ValueError):
        st = {}
    seen = st.get("conds", {})                       # what the last run saw
    old = st.get("mailed", seen)                     # what was mailed (old state files: same as seen)
    # CPU mails at once; a container only once it was there last run too (one-off tool runs end before that)
    mailed = {k: v for k, v in conds.items() if k.startswith("cpu|") or k in seen or k in old}
    lines = [f"NEW: {mailed[k]}" for k in sorted(set(mailed) - set(old))]
    lines += [f"cleared: {old[k]}" for k in sorted(set(old) - set(conds))]
''')
sub(m, '''    tmp.write_text(json.dumps({"conds": conds, "at": int(time.time())}))''',
    '''    tmp.write_text(json.dumps({"conds": conds, "mailed": mailed, "at": int(time.time())}))''')

e = H / "egress_watch.py"
sub(e, '''OUTCOME 2026-11-24: written; first --dry run in the commit message.
''', '''OUTCOME 2026-11-24: written; first --dry run in the commit message.
2026-12-08 (Jason: too many mails): the upload rule mails only after 2 runs in a row over the limit (10 min);
single 5-minute bursts (NAS copies, scp) were most of the mail pairs. State key "over" = last run was over.
''')
sub(e, '''        if rate > UP_LIMIT:
            new_active.add("upload")
            if "upload" not in active:''', '''        if rate > UP_LIMIT and (st.get("over") or "upload" in active):
            new_active.add("upload")
            if "upload" not in active:''')
sub(e, '''    tmp.write_text(json.dumps({"tx": {"ts": now, "bytes": tx}, "active": sorted(new_active), "notes": notes,''',
    '''    over = rate is not None and rate > UP_LIMIT and not (SKIP_LOCAL[0] < hm <= SKIP_LOCAL[1])
    tmp.write_text(json.dumps({"tx": {"ts": now, "bytes": tx}, "active": sorted(new_active), "notes": notes,
                               "over": over,''')

k = H / "miner-known-containers.txt"
s = k.read_text(encoding="utf-8")
if "image:" not in s:
    k.write_text(s + "# 12-08: one-off tool containers (random names) from these images never alert\n"
                 "image:zricethezav/gitleaks\nimage:aquasec/trivy\nimage:zaproxy/zap-stable\n"
                 "image:semgrep/semgrep\nimage:music-sort:\n", encoding="utf-8")
print("patched")
