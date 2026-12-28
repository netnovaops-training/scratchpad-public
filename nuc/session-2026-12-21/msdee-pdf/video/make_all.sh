#!/bin/bash
# Record + MP4 + PDF for each person (12-21). Pad colour = that person's page background.
cd "$(dirname "$0")" || exit 1
PY=C:/Users/USER/.venvs/cardart/Scripts/python.exe
declare -A PAD=([mom]=0xFAF7FD [casey]=0xFFF7FA [jason]=0x121212)
declare -A Q=([mom]=va [casey]=nclex [jason]=resume)
[ $# -eq 0 ] && set -- mom casey jason
bad=0
for w in "$@"; do
  PYTHONIOENCODING=utf-8 $PY walkthrough.py $w ${Q[$w]} || { echo "FAIL record $w"; bad=1; continue; }
  ffmpeg -y -loglevel error -i out/$w-raw.webm -vf "scale=824:1800:flags=lanczos,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=${PAD[$w]},format=yuv420p" \
    -c:v libx264 -preset slow -crf 20 -movflags +faststart -an out/print-dammit-how-to-$w.mp4 && echo "mp4 $w ok"
  PYTHONIOENCODING=utf-8 $PY make_pdf.py $w
  ffprobe -v error -show_entries format=duration -of csv=p=0 out/print-dammit-how-to-$w.mp4
done
exit $bad   # a failed recording must stop the refresh, or the old video is copied out as new (12-22)
