#!/bin/sh
# check_stems.sh - per clip: length, mean/peak volume, seconds of silence (flags dead or clipped clips). In /tmp/stems.
cd /tmp/stems
for f in *.opus; do
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f" | cut -d. -f1)
  v=$(ffmpeg -nostdin -i "$f" -af volumedetect -f null - 2>&1 | awk '/mean_volume/{m=$5} /max_volume/{x=$5} END{print m" / "x}')
  s=$(ffmpeg -nostdin -i "$f" -af silencedetect=n=-55dB:d=3 -f null - 2>&1 | awk '/silence_duration/{t+=$NF} END{printf "%d", t}')
  echo "$f ${d}s mean/peak ${v} dB silence ${s}s $(du -k "$f" | cut -f1)KB"
done
