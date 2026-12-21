#!/bin/bash
# Resume of the music sort (2026-12-09). Run 2's pass 2 was killed at 03:01 12-09 when the NUC's Docker
# daemon restarted, inside list entry 307/521 (SynologyDrive/New Music Backup/Jason's Music); pass 3 never ran.
# 2a: that one entry again with duplicate_action skip (an overlay config), so the songs it already imported
#     are not added a second time. 2b: entries 308-521 with the normal config. 3: same as full_run.sh.
# COPY only, as before. pass2.log is appended to (beets -l appends), so pass 3 sees every pass-2 skip.
set -u
cd /home/user/music-sort
IMG=music-sort:2026-12-08
R="docker run --rm --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/config $IMG"
stop() { echo "$(date) STOPPED: $*"; echo "Music sort resume stopped: $* (NUC ~/music-sort)" > /home/user/music-sort.alert; exit 1; }
printf 'import:\n  duplicate_action: skip\n' > config-resume.yaml
sed -n '307p' pass2.list > pass2a.list
sed -n '308,$p' pass2.list > pass2b.list
echo "$(date) PASS2a start: $(cat pass2a.list)"
xargs -d '\n' -a pass2a.list $R -c /config/config-resume.yaml import -s --noincremental -l /config/pass2.log > pass2a.out 2>&1
echo "$(date) PASS2a rc=$?"; grep -q Traceback pass2a.out && stop "pass 2a crashed (see pass2a.out)"
echo "$(date) PASS2b start: $(wc -l < pass2b.list) paths"
xargs -d '\n' -a pass2b.list -n 50 $R import -s --noincremental -l /config/pass2.log > pass2b.out 2>&1
echo "$(date) PASS2b rc=$?"; grep -q Traceback pass2b.out && stop "pass 2b crashed (see pass2b.out)"
python3 -c '
import sys
seen=set()
for l in open("pass2.log", encoding="utf-8", errors="replace"):
    if l.startswith("skip "):
        for p in l[5:].rstrip("\n").split("; "):
            if p and p not in seen: seen.add(p); print(p)' > pass3.list
echo "$(date) PASS3 start: $(wc -l < pass3.list) unmatched"
docker run --rm --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/w --entrypoint python $IMG - <<'PY' > pass3.out 2>&1
import os, shutil
AUD={".mp3",".flac",".m4a",".ogg",".wav",".aac",".opus"}
n=0
for p in open("/w/pass3.list", encoding="utf-8"):
    p=p.rstrip("\n"); files=[]
    if os.path.isdir(p):
        files=[os.path.join(r,f) for r,ds,fs in os.walk(p) for f in fs if os.path.splitext(f)[1].lower() in AUD and "@eaDir" not in r]
    elif os.path.isfile(p): files=[p]
    for f in files:
        dst=os.path.join("/music/Library-needs-a-look",os.path.relpath(f,"/music"))
        if os.path.exists(dst): continue
        os.makedirs(os.path.dirname(dst),exist_ok=True); shutil.copy2(f,dst); n+=1
print("copied",n)
PY
echo "$(date) PASS3 done: $(tail -1 pass3.out)"
$R stats 2>&1 | grep -E "Tracks|Albums|size"
echo "Music sort finished on the NUC (resume): $(tail -1 pass3.out)" > /home/user/music-sort.alert
echo "RESUME-DONE"
