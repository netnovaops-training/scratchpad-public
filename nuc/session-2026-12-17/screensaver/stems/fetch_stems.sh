#!/bin/sh
# fetch_stems.sh - screensaver sound clips (Jason 12-17: "start part 1 with the sound clips").
# Runs inside the Pi's metube container in /tmp/stems. For each "name|query" line of stems.txt: YouTube search
# (8 results), first video 10 min - 3 h long, download its audio only, cut 6 min starting at minute 2, mono,
# loudness-matched (-28 LUFS, quiet on purpose), Opus 48k (~2 MB). Log: name|id|seconds|title. Skips names done.
cd /tmp/stems || exit 1
MAX=${1:-10800}   # pass 2: sh fetch_stems.sh 43200 (allow up to 12 h videos)
while IFS='|' read -r name query; do
  [ -z "$name" ] && continue
  [ -s "$name.opus" ] && continue
  pick=$(yt-dlp --flat-playlist --no-warnings --print '%(duration)s|%(id)s|%(title)s' "ytsearch8:$query" 2>/dev/null |
         awk -F'|' '$1 ~ /^[0-9]+$/ && $1 >= 600 && $1 <= max {print}' max="$MAX" |
         while IFS= read -r l; do grep -q "|$(echo "$l" | cut -d'|' -f2)|" stems.log 2>/dev/null || { echo "$l"; break; }; done)
  [ -z "$pick" ] && { echo "$name|NONE"; continue; }
  id=$(echo "$pick" | cut -d'|' -f2)
  yt-dlp -q --no-warnings -f '251/bestaudio' -o "src_$name.%(ext)s" "https://youtu.be/$id" || { echo "$name|DLFAIL|$id"; continue; }
  src=$(ls src_"$name".* | head -1)
  ffmpeg -nostdin -loglevel error -y -ss 120 -t 360 -i "$src" -ac 1 -af loudnorm=I=-28:TP=-3 -c:a libopus -b:a 48k "$name.opus"
  /bin/rm -f "$src"
  echo "$name|$pick|" | tee -a stems.log
done < stems.txt
echo FINISHED
