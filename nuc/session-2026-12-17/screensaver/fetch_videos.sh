#!/bin/sh
# fetch_videos.sh - part 2 raw video for screensaver loops (Jason 12-17, 360p). Inside the Pi's metube container.
# For each "name|id|..." line of videos.txt: 360p video only (no sound; the sound mixer does audio), minutes 1-16.
# The PC then finds the loop point and cuts one cycle. Skips names already downloaded.
mkdir -p /tmp/vids && cd /tmp/vids || exit 1
while IFS='|' read -r name id rest; do
  [ -z "$name" ] && continue
  ls "$name".* >/dev/null 2>&1 && continue   # done or another worker has it
  if yt-dlp -q --no-warnings -f 'bv*[height<=360][ext=mp4]/bv*[height<=360]' --download-sections '*60-960' \
       -o "$name.%(ext)s" "https://youtu.be/$id" </dev/null; then echo "$name ok"; else echo "$name FAIL $id"; fi
done < "${1:-/tmp/videos.txt}"
echo FINISHED
