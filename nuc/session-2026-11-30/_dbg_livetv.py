"""_dbg_livetv.py - one-off debug for test_livetv.py: why does a channel not play? Key always redacted."""
import re
import subprocess

import test_livetv as t

ch = [c for c in t.api("/LiveTv/Channels?Limit=40&SortBy=SortName&Type=TV")["Items"] if not c["Name"].startswith("iHeart")][0]
uid = t.api("/Users")[0]["Id"]
info = t.api(f"/Items/{ch['Id']}/PlaybackInfo?UserId={uid}&AutoOpenLiveStream=true",
             {"DeviceProfile": {"MaxStreamingBitrate": 20000000,
                                "DirectPlayProfiles": [{"Container": "ts,mp4,m3u8,hls", "Type": "Video"}]}})
s = (info.get("MediaSources") or [{}])[0]
print(ch["Name"], "err", info.get("ErrorCode"))
print("proto", s.get("Protocol"), "container", s.get("Container"), "live", bool(s.get("LiveStreamId")),
      "direct", s.get("SupportsDirectStream"), "tc", bool(s.get("TranscodingUrl")))
url = (f"http://127.0.0.1:8096/Videos/{ch['Id']}/stream?static=true&MediaSourceId={s.get('Id')}"
       f"&LiveStreamId={s.get('LiveStreamId')}&api_key={t.KEY}")
r = subprocess.run(["docker", "exec", "jellyfin", "/usr/lib/jellyfin-ffmpeg/ffprobe", "-v", "error", "-rw_timeout",
                    "20000000", "-show_entries", "stream=codec_type,codec_name", "-of", "csv=p=0", url],
                   capture_output=True, text=True, timeout=60)
print("rc", r.returncode, "out", r.stdout.strip()[:50], "err", re.sub(r"api_key=[^&\s]+", "api_key=<r>", r.stderr)[:300])

r2 = subprocess.run(["docker", "exec", "jellyfin", "/usr/lib/jellyfin-ffmpeg/ffprobe", "-v", "error", "-rw_timeout",
                     "20000000", "-show_entries", "stream=codec_type,codec_name", "-of", "csv=p=0", s.get("Path", "")],
                    capture_output=True, text=True, timeout=60)
print("source rc", r2.returncode, "out", r2.stdout.strip().replace(chr(10), " | ")[:120], "err", r2.stderr[:200])
