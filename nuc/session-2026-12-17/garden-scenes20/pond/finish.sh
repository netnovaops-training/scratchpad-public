#!/bin/sh
# finish.sh - Garden Live 3/7 (12-17): raw VACE clips -> patch blended into the still (composite.py, CPU, feathered
# edge) -> H.264 MP4 (h264_nvenc, faststart, yuv420p: plays on every browser, Jason's pick) in web/ivy-pond/.
# Weather clips keep their name (<tile>-<variant>-s<seed>.mp4, the builder groups them); other clips become
# moment-<name>.mp4 (e.g. C-lilyturn-s7 -> moment-ivy.mp4 via the MOMENT map below). Usage: sh finish.sh
cd "$(dirname "$0")" || exit 1
place() { case $1 in A) echo 384:192;; B) echo 896:192;; C) echo 1024:320;; esac; }
for f in [A-C]-*-s*.mp4; do
  case $f in *-web.mp4) continue;; esac
  t=${f%%-*}; rest=${f#*-}; v=${rest%%-s*}; m=""
  [ -f "mask$t-$v.png" ] && m=":/work/mask$t-$v.png"
  st=ivy-pond-summer.png      # frog / turtle clips start from the painted picture: blend their edges into that one
  case $v in frogs*|turtle*) st=paint-${v%%[0-9]*}.png;; esac
  case $v in calm|breeze|sparkle|clouds|rain|wind) out=$f;; lilyturn) out=moment-ivy.mp4;; *) out=moment-$v.mp4;; esac
  [ -f "web/ivy-pond/$out" ] && [ "web/ivy-pond/$out" -nt "$f" ] && continue
  MSYS_NO_PATHCONV=1 docker run --rm -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond:/work" -w /work \
    ai-stack/animate-pilot python composite.py "$st" "prev-${f%.mp4}.mp4" 16 "$f:$(place $t)$m" >/dev/null 2>&1
  ffmpeg -hide_banner -loglevel error -y -i "${f%.mp4}-web.mp4" -c:v h264_nvenc -preset p6 -rc vbr -cq 23 -b:v 0 \
    -profile:v high -pix_fmt yuv420p -movflags +faststart -an "web/ivy-pond/$out" &&
    echo "$f -> $out $(($(stat -c %s "web/ivy-pond/$out")/1024)) KB"
done
py -3 web/garden_live_index.py web
