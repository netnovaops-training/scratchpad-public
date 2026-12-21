#!/bin/sh
# normalize_audio.sh - 12-17 Jason "the volume will need normalized": every recording to the same loudness
# (EBU R128 loudnorm, -20 LUFS integrated, -1.5 dBTP peak), originals kept untouched in audio/orig/.
# Length is unchanged (cuts.json hotspot times stay valid). Outcome: see audio/normalize.log.
cd "$(dirname "$0")/audio" || exit 1
for f in *.mp3; do
  [ -f "orig/$f" ] || cp "$f" "orig/$f"
  ffmpeg -nostdin -y -loglevel error -i "orig/$f" -af loudnorm=I=-20:TP=-1.5:LRA=11 -ar 44100 -c:a libmp3lame -q:a 3 "tmp-$f" \
    && mv "tmp-$f" "$f" && echo "ok $f" || echo "FAIL $f"
done
echo "normalize done"
