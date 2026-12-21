#!/bin/bash
# Resume 2 of the music sort (2026-12-09 17:00). Jason: "Use existing id, ignore those without an id".
# 96% of the files left already carry a MusicBrainz recording id (sample of 300: 287), so no online lookup:
#  1. classify every audio file under the pass-2 entries 307-521 (pass2a.list + pass2b.list):
#     has mb_trackid -> with-id.list, none -> no-id.list
#  2. import with-id files AS-IS (beet import -A -s): existing tags kept, nothing looked up online.
#     duplicate_action stays keep: the dedupe step afterwards keeps the best copy (FLAC/bitrate).
#  3. pass 3: copy no-id files and pass-1/2 skips to /music/Library-needs-a-look/<path> (not in the library).
#  4. print RESUME-DONE to resume.out, which starts the waiting dedupe_apply.sh.
# COPY only: originals are never moved or changed.
set -u
cd /home/user/music-sort
IMG=music-sort:2026-12-08
R="docker run --rm --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/config $IMG"
stop() { echo "$(date) STOPPED: $*" | tee -a resume.out; echo "Music sort resume2 stopped: $*" > /home/user/music-sort.alert; exit 1; }
echo "$(date) RESUME2 classify"
docker run --rm -i --user 0 -v nas_music_relay:/music:ro -v /home/user/music-sort:/w --entrypoint python $IMG - <<'PY' || stop "classify failed"
import os
from mediafile import MediaFile
A = {".mp3", ".flac", ".m4a", ".ogg", ".wav", ".aac", ".opus"}
ps = [l.rstrip("\n") for f in ("/w/pass2a.list", "/w/pass2b.list") for l in open(f, encoding="utf-8")]
files = []
for p in ps:
    if os.path.isfile(p):
        files.append(p)
    elif os.path.isdir(p):
        files += [os.path.join(r, x) for r, d, fs in os.walk(p) for x in fs
                  if os.path.splitext(x)[1].lower() in A and "@eaDir" not in r]
yes = open("/w/with-id.list", "w", encoding="utf-8"); no = open("/w/no-id.list", "w", encoding="utf-8")
ny = nn = 0
for f in files:
    try:
        has = bool(MediaFile(f).mb_trackid)
    except Exception:
        has = False
    (yes if has else no).write(f + "\n")
    ny += has; nn += not has
print("with id", ny, "no id", nn)
PY
echo "$(date) RESUME2 import as-is: $(wc -l < with-id.list) files"
xargs -d '\n' -a with-id.list -n 200 $R import -A -s --noincremental -l /config/pass2.log > pass2c.out 2>&1
rc=$?; echo "$(date) RESUME2 import rc=$rc"
grep -q Traceback pass2c.out && stop "as-is import crashed (see pass2c.out)"
[ $rc -ne 0 ] && stop "as-is import exit $rc (see pass2c.out)"
python3 -c '
import sys
seen=set()
for l in open("pass2.log", encoding="utf-8", errors="replace"):
    if l.startswith("skip "):
        for p in l[5:].rstrip("\n").split("; "):
            if p and p not in seen: seen.add(p); print(p)
for l in open("no-id.list", encoding="utf-8"):
    p=l.rstrip("\n")
    if p and p not in seen: seen.add(p); print(p)' > pass3.list
echo "$(date) PASS3 start: $(wc -l < pass3.list) paths"
docker run --rm -i --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/w --entrypoint python $IMG - <<'PY' > pass3.out 2>&1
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
echo "$(date) PASS3 done: $(tail -1 pass3.out)" | tee -a resume.out
$R stats 2>&1 | grep -E "Tracks|Albums|size"
echo "Music sort finished on the NUC (resume2): $(tail -1 pass3.out)" > /home/user/music-sort.alert
echo "RESUME-DONE" >> resume.out
echo "RESUME-DONE"
