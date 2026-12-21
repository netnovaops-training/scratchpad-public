#!/bin/bash
# Full music sort, run 2 (2026-12-08). COPY only into /music/Library. Snapshots: GMT-05-2026.12.08-14.09.21, -15.58.05.
# Run 1 crashed in pass 1 (no ffprobe) and its log could not be reset (root-owned); it is set aside in run1-20261208/
# and its Library output in /music/to-delete-2027-01-07/Library-broken-run-20261208.
# Pass 1 albums -> pass 2 singletons for pass-1 skips -> pass 3 copies the rest to /music/Library-needs-a-look/<path>.
# Each pass logs to its own file (beet import -l); a Traceback in a pass stops the run instead of carrying on.
set -u
cd /home/user/music-sort
R="docker run --rm --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/config music-sort:2026-12-08"
SRC=("/music/Jason's Music" "/music/Jasons Personal Selection" "/music/Jasons Personal Selection_1" "/music/Mom's Music"
     "/music/mom" "/music/music backup" "/music/SynologyDrive" "/music/Cosmic Threads.wav")
stop() { echo "$(date) STOPPED: $*"; echo "Music sort stopped: $* (NUC ~/music-sort)" > /home/user/music-sort.alert; exit 1; }
skips() { python3 -c '
import sys
seen=set()
for l in open(sys.argv[1], encoding="utf-8", errors="replace"):
    if l.startswith("skip "):
        for p in l[5:].rstrip("\n").split("; "):
            if p and p not in seen: seen.add(p); print(p)' "$1"; }
echo "$(date) PASS1 start"
$R import -l /config/pass1.log "${SRC[@]}" > pass1.out 2>&1; echo "$(date) PASS1 rc=$?"
grep -q Traceback pass1.out && stop "pass 1 crashed (see pass1.out)"
skips pass1.log > pass2.list
echo "$(date) PASS2 start: $(wc -l < pass2.list) skipped paths"
xargs -d '\n' -a pass2.list -n 50 $R import -s --noincremental -l /config/pass2.log > pass2.out 2>&1; echo "$(date) PASS2 rc=$?"
grep -q Traceback pass2.out && stop "pass 2 crashed (see pass2.out)"
skips pass2.log > pass3.list
echo "$(date) PASS3 start: $(wc -l < pass3.list) unmatched"
docker run --rm --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/w --entrypoint python music-sort:2026-12-08 - <<'PY' > pass3.out 2>&1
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
echo "Music sort finished on the NUC: $(grep -E 'PASS3 done' full_run.out | tail -1)" > /home/user/music-sort.alert
echo "FULL-RUN-DONE"
