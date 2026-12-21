#!/bin/sh
# Part B: Piper CLI inside the wyoming-piper container (the running server is not touched), timed per voice.
OUT=/home/user/voice-test
TEXT='Squats. Stand with your feet a little wider than your hips, toes turned out slightly. Brace your core, then sit back and down as if into a chair, keeping your chest up and your knees over your toes. Go as low as feels comfortable, pause, then drive through your heels to stand. Breathe in on the way down, out on the way up. Ten slow reps. Rest for thirty seconds when you are done.'
C=nuc-homelab-wyoming-piper-1
for v in en_US-ryan-high en_US-lessac-high; do
  s=$(date +%s.%N)
  printf '%s' "$TEXT" | docker exec -i -w /usr/src $C .venv/bin/python3 -m piper -m /data/$v.onnx -f /tmp/$v.wav 2>/dev/null
  e=$(date +%s.%N)
  docker cp -q $C:/tmp/$v.wav "$OUT/piper-$v.wav"
  echo "$v $(echo "$e - $s" | bc | cut -c1-5)s $(stat -c %s "$OUT/piper-$v.wav") bytes"
done
