#!/bin/bash
# 12-21 Jason: "update it as things change". After any Print Dammit feature change, ONE command rebuilds the how-to:
#   bash howto_refresh.sh [mom casey jason]
# record (normal pace) -> MP4 -> slowed x2 (ffmpeg, no re-encode) -> step times -> PDF + transcript + part list
# -> msdee /data/howto (each person's /howto page) + USB how-to/.  Emails are not re-sent.
cd "$(dirname "$0")" || exit 1
PY=C:/Users/USER/.venvs/cardart/Scripts/python.exe
[ $# -eq 0 ] && set -- mom casey jason
for w in "$@"; do
  rm -f out/$w-steps.json.timed
  bash make_all.sh "$w" || { echo "FAIL $w"; continue; }
  mkdir -p out/slow
  ffmpeg -y -loglevel error -itsscale 2 -i out/print-dammit-how-to-$w.mp4 -c copy -movflags +faststart out/slow/print-dammit-how-to-$w.mp4
  PYTHONIOENCODING=utf-8 $PY add_times.py "$w" && PYTHONIOENCODING=utf-8 $PY make_pdf.py "$w"
  scp -q out/slow/print-dammit-how-to-$w.mp4 pat:print-files/howto/$w.mp4
  scp -q out/print-dammit-how-to-$w.pdf pat:print-files/howto/$w.pdf
  scp -q out/$w-transcript.txt out/$w-parts.json pat:print-files/howto/
  scp -q out/slow/print-dammit-how-to-$w.mp4 out/print-dammit-how-to-$w.pdf out/$w-transcript.txt pat:/mnt/pat-usb/how-to/
  echo "refreshed $w"
done
