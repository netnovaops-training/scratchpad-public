#!/usr/bin/env python3
"""test_livetv.py - T1134 (2026-11-30): nightly end-to-end check that Jellyfin Live TV works.

    ~/bin/pass run --env-file ~/nuc-homelab/livetv.refs -- python3 ~/learning-src/test_livetv.py

Checks, in order (stops at the first hard failure):
  1. API answers with the key (GET /System/Info = 200).
  2. A tuner and a guide are configured (/System/Configuration/livetv).
  3. Channels > 0 (/LiveTv/Channels).
  4. The guide has programs ending in the next 6 h (/LiveTv/Programs).
  5. One channel really plays: POST /Items/<id>/PlaybackInfo opens a live stream, ffprobe (inside the jellyfin
     container) reads a video stream from it, then the live stream is closed. Tries up to 5 channels, because
     single free channels go offline.
Result: one line on stdout; on failure also ~/alerts/livetv.alert, which nuc_alert_mail.py mails.
The key comes only from the JELLYFIN_API_KEY env var (Pass reference in livetv.refs) and is never printed: the
stream URL that carries it is passed to docker exec as an argument and never logged.
Variables: J (Jellyfin base URL), H (auth header), fails (list of failure texts).
OUTCOME: first run result recorded in D:/scratchpad/nuc/session-2026-11-30/README.md.
"""
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
import urllib.request

J = os.environ.get("JELLYFIN_URL", "http://192.168.1.86:8096")
KEY = os.environ.get("JELLYFIN_API_KEY", "").strip()
H = {"Authorization": f'MediaBrowser Token="{KEY}"', "Content-Type": "application/json"}
ALERT = pathlib.Path.home() / "alerts" / "livetv.alert"


def api(path, body=None, method=None):
    """Call Jellyfin; returns parsed JSON (or None for an empty body). Errors carry only the path, never the key."""
    req = urllib.request.Request(J + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers=H, method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"{path.split('?')[0]}: {type(e).__name__} {getattr(e, 'code', '')}") from None


def plays(ch_id):
    """True when Jellyfin opens a live stream for the channel AND ffprobe, run inside the jellyfin container, reads
    a video stream from that live stream's source.

    OUTCOME 2026-11-30: probing Jellyfin's own /Videos/<id>/stream?static=true returned no streams for these HLS
    (Xumo) sources even when the channel was fine, and the host LAN address times out from inside the container.
    Probing the opened source from inside the container proves the channel is alive and Jellyfin can reach it.
    """
    me = api("/Users")  # an admin user id is needed for PlaybackInfo
    uid = me[0]["Id"]
    info = api(f"/Items/{ch_id}/PlaybackInfo?UserId={uid}&AutoOpenLiveStream=true",
               {"DeviceProfile": {"MaxStreamingBitrate": 20000000,
                                  "DirectPlayProfiles": [{"Container": "ts,mp4,m3u8,hls", "Type": "Video"}]}})
    src = (info.get("MediaSources") or [{}])[0]
    live_id = src.get("LiveStreamId")
    try:
        if not live_id or not src.get("Path"):
            return False
        r = subprocess.run(["docker", "exec", "jellyfin", "/usr/lib/jellyfin-ffmpeg/ffprobe", "-v", "error",
                            "-rw_timeout", "20000000", "-show_entries", "stream=codec_type", "-of", "csv=p=0",
                            src["Path"]], capture_output=True, text=True, timeout=60)
        return r.returncode == 0 and "video" in r.stdout
    finally:
        if live_id:
            try:
                api(f"/LiveStreams/Close?liveStreamId={live_id}", {}, "POST")
            except RuntimeError:
                pass


def main() -> int:
    fails, note = [], ""
    if not KEY:
        fails.append("JELLYFIN_API_KEY not set (run through ~/bin/pass run)")
    else:
        try:
            api("/System/Info")
            cfg = api("/System/Configuration/livetv")
            if not cfg.get("TunerHosts"):
                fails.append("no tuner configured")
            if not cfg.get("ListingProviders"):
                fails.append("no guide configured")
            chans = api("/LiveTv/Channels?Limit=40&SortBy=SortName&Type=TV")
            n = chans.get("TotalRecordCount", 0)
            if n == 0:
                fails.append("0 channels")
            now = dt.datetime.now(dt.timezone.utc)
            progs = api("/LiveTv/Programs?Limit=0&MinEndDate=" + now.strftime("%Y-%m-%dT%H:%M:%SZ")
                        + "&MaxStartDate=" + (now + dt.timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ"))
            p = progs.get("TotalRecordCount", 0)
            if p == 0:
                fails.append("guide empty for the next 6 h")
            ok_name = None
            # iHeart* are radio (no video stream): skip them; try 5 real TV channels.
            tv = [c for c in chans.get("Items", []) if not c.get("Name", "").startswith("iHeart")]
            for c in tv[:5]:
                try:
                    if plays(c["Id"]):
                        ok_name = c.get("Name")
                        break
                except (RuntimeError, subprocess.TimeoutExpired):
                    continue
            if n and not ok_name:
                fails.append("none of 5 channels played")
            note = f"channels {n}, programs next 6h {p}, played: {ok_name}"
        except RuntimeError as e:
            fails.append(str(e))
    stamp = dt.datetime.now().strftime("%F %T")
    if fails:
        line = f"{stamp} livetv FAIL: {'; '.join(fails)} ({note})"
        ALERT.parent.mkdir(exist_ok=True)
        with ALERT.open("a") as f:
            f.write(line + "\n")
        print(line)
        return 1
    print(f"{stamp} livetv ok: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
