#!/bin/sh
# Part B voice test (2026-12-17): one workout coaching paragraph, three CPU voices on the NUC, timed.
# Out: ~/voice-test/<name>.wav. Piper web server (127.0.0.1:5000) takes JSON {text, voice}; voice-cpu takes
# the OpenAI-style /v1/audio/speech. No network, no keys.
OUT=/home/user/voice-test
mkdir -p "$OUT"
TEXT='Squats. Stand with your feet a little wider than your hips, toes turned out slightly. Brace your core, then sit back and down as if into a chair, keeping your chest up and your knees over your toes. Go as low as feels comfortable, pause, then drive through your heels to stand. Breathe in on the way down, out on the way up. Ten slow reps. Rest for thirty seconds when you are done.'
t() { s=$(date +%s.%N); "$@"; e=$(date +%s.%N); echo "$(echo "$e - $s" | bc | cut -c1-5)s"; }
for v in en_US-ryan-high en_US-lessac-high; do
  printf '%s ' "$v"
  t curl -s -o "$OUT/piper-$v.wav" -H 'Content-Type: application/json' \
    -d "{\"text\": \"$TEXT\", \"voice\": \"$v\"}" http://127.0.0.1:5000/
done
printf 'luxtts-Randy '
t curl -s -o "$OUT/luxtts-Randy.wav" -H 'Content-Type: application/json' \
  -d "{\"model\": \"tts-1\", \"voice\": \"Randy\", \"input\": \"$TEXT\", \"response_format\": \"wav\"}" \
  http://127.0.0.1:8091/v1/audio/speech
for f in "$OUT"/*.wav; do printf '%s %s bytes %s\n' "$(basename "$f")" "$(stat -c %s "$f")" "$(head -c 4 "$f")"; done
