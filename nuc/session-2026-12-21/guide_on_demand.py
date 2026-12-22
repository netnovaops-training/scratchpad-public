#!/usr/bin/env python3
"""Refresh the Jellyfin Live TV guide only when someone uses Jellyfin. NUC: ~/nuc-homelab/livetv/guide_on_demand.py.

2026-12-21, ticket P2-OPS-jellyfin-metadata-54g-nuc-disk-move. Jason: "Do both ... No one's really using tv, so no need
to waste space and resources if nobody watches it": refresh daily only if someone used Jellyfin in the last 24 h, and
a sign-in starts a refresh. Both become one rule, checked every 15 min by guide_on_demand.sh (cron):
    guide older than 20 h  AND  a real session or playback in the last 24 h  ->  merge + refresh + prune.
Real = Jellyfin activity log SessionStarted / VideoPlayback whose client is not "nuc" (the NUC's own scripts sign in
as client "nuc"; the nightly test uses the API key and leaves no entry, checked 12-21).
No webhook: the Webhook plugin is free, but it must POST to a listener on the NUC = a new open port (house rule).
Polling the activity log does the same within 15 min.
WAS: cron 08:30 merge + refresh every day, plus Jellyfin's own RefreshGuide task every 24 h (trigger removed 12-21;
the old trigger list is saved in ~/archive/2026-12-21/jellyfin-refreshguide-triggers.json).
State file ~/.local/state/livetv-guide.json: {"refreshed": iso, "decision": "refreshed"|"idle", "checked": iso}.
"""
import datetime as dt, json, os, pathlib, re, subprocess, sys, urllib.request

K = os.environ["JELLYFIN_API_KEY"].strip(); J = "http://127.0.0.1:8096"
HERE = pathlib.Path(__file__).resolve().parent
STATE = pathlib.Path.home() / ".local/state/livetv-guide.json"
FRESH_H, ACTIVE_H = 20, 24


def api(p):
    r = urllib.request.urlopen(urllib.request.Request(J + p, headers={"Authorization": f'MediaBrowser Token="{K}"'}), timeout=60)
    t = r.read(); return json.loads(t) if t else None


def last_refresh():
    t = next(x for x in (api("/ScheduledTasks") or []) if x.get("Key") == "RefreshGuide")
    end = (t.get("LastExecutionResult") or {}).get("EndTimeUtc")
    return dt.datetime.fromisoformat(end[:19]).replace(tzinfo=dt.timezone.utc) if end else None


def real_activity(since):
    e = (api("/System/ActivityLog/Entries?limit=500&minDate=" + since.strftime("%Y-%m-%dT%H:%M:%SZ")) or {}).get("Items", [])
    n = 0
    for x in e:
        if x["Type"] not in ("SessionStarted", "VideoPlayback"):
            continue
        m = re.search(r" (?:from|on) (.+)$", x.get("Name", ""))
        if m and m.group(1).strip().lower() == "nuc":
            continue
        n += 1
    return n


def save(**kw):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    old.update(kw, checked=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    STATE.write_text(json.dumps(old))


def main():
    now = dt.datetime.now(dt.timezone.utc)
    last = last_refresh()
    if last and now - last < dt.timedelta(hours=FRESH_H):
        save(refreshed=last.isoformat(timespec="seconds"))
        return 0
    n = real_activity(now - dt.timedelta(hours=ACTIVE_H))
    if not n:
        was = json.loads(STATE.read_text()).get("decision") if STATE.exists() else None
        if was != "idle":  # log the change to idle once, not every 15 min
            print(f"{now:%F %T}Z idle: nobody used Jellyfin in {ACTIVE_H} h; guide not refreshed (last {last})")
        save(decision="idle")
        return 0
    print(f"{now:%F %T}Z {n} real session(s)/playback(s) in {ACTIVE_H} h, guide {last}: merge + refresh", flush=True)
    rc = subprocess.run([sys.executable, str(HERE / "merge_livetv.py")]).returncode
    if rc == 0:
        rc = subprocess.run([sys.executable, str(HERE / "refresh_guide.py")]).returncode
    subprocess.run(["bash", str(HERE / "prune_guide_images.sh")])
    save(decision="refreshed" if rc == 0 else f"failed rc={rc}", refreshed=now.isoformat(timespec="seconds"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
