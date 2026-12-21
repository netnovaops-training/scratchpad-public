#!/bin/sh
# 12-18 Jason: remaster the 35 mono screensaver sounds as stereo with FFmpeg (originals untouched, out to st/).
# Background beds: Haas effect (right side 12 ms later, no phase flip) = wide, not in the middle.
# Things that pass by (train, mower, trimmer, horns, gulls): Haas + apulsator, a slow left-right sweep (~25-40 s).
for f in mono/*.opus; do
  n=$(basename "$f" .opus)
  case "$n" in
    train_distant|mower_distant|whacker_distant|horns_distant|seagulls) hz=0.03; [ "$n" = seagulls ] && hz=0.04
      af="aformat=channel_layouts=stereo,haas=left_delay=0:right_delay=12:right_phase=0,apulsator=mode=sine:hz=$hz:amount=0.6" ;;
    *) af="aformat=channel_layouts=stereo,haas=left_delay=0:right_delay=12:right_phase=0" ;;
  esac
  ffmpeg -v error -y -i "$f" -af "$af" -c:a libopus -b:a 96k "st/$n.opus" || echo "FAIL $n"
done
