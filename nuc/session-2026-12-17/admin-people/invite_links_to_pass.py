#!/usr/bin/env python3
"""Copy open guest invite links into one Pass note, "Open invite links" in the Notes vault (Jason 12-17: "copy into
Pass too"). Reads ~/nuc-homelab/auth-data/guest-invite-links.json (written by Admin > People) and guest-invites.json;
keeps only invites not redeemed and not expired, same rule as the Admin list. Rewrites the note only when the list
changed (sha in ~/.invite-links-pass.sha). Never prints a link. Cron: every 10 min.
An empty list deletes the note, so no stale link stays in Pass either."""
import hashlib, json, pathlib, subprocess, time
D = pathlib.Path.home() / "nuc-homelab/auth-data"
STATE = pathlib.Path.home() / ".invite-links-pass.sha"
PASS = str(pathlib.Path.home() / "bin/pass")
TITLE = "Open invite links"
def load(p, default):
    try: return json.loads((D / p).read_text())
    except Exception: return default
inv = {i["code_hash"]: i for i in load("guest-invites.json", {}).get("invites", [])}
now = time.time(); rows = []
for l in load("guest-invite-links.json", []):
    i = inv.get(l.get("code_hash"))
    if not i or i.get("redeemed"): continue
    ends = i.get("created", 0) + i.get("days", 0) * 86400
    if ends <= now: continue
    rows.append(f"{l['label']}\n{l['link']}\nworks once, until {time.strftime('%Y-%m-%d', time.localtime(ends))}\n")
text = "Open invite links (copied from Admin > People; used or expired ones drop off)\n\n" + "\n".join(rows)
sha = hashlib.sha256(text.encode()).hexdigest()
if STATE.exists() and STATE.read_text().strip() == sha:
    raise SystemExit(0)
def run(*a):
    return subprocess.run([PASS, *a], capture_output=True, text=True, timeout=120)
# delete the old note (ids with = so a leading "-" is not read as a flag)
r = run("item", "list", "--vault-name", "Notes", "--output", "json")
try:
    d = json.loads(r.stdout); items = d if isinstance(d, list) else d.get("items", [])
except Exception:
    items = []
for it in items:
    title = (it.get("content") or {}).get("title") or it.get("title")
    if title == TITLE:
        run("item", "delete", f"--share-id={it.get('share_id') or it.get('shareId')}", f"--item-id={it.get('id') or it.get('item_id')}")
if rows:
    r = run("item", "create", "note", "--vault-name", "Notes", "--title", TITLE, "--note", text)
    if r.returncode != 0:
        print(time.strftime("%F %T"), "create failed rc", r.returncode); raise SystemExit(1)
STATE.write_text(sha)
print(time.strftime("%F %T"), f"Pass note updated: {len(rows)} open link(s)")
