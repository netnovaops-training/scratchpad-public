#!/bin/sh
# watch_pond.sh - Garden Live (Jason 12-17: "send the progress as the videos get made"). Every 60 s: when a new raw
# clip has appeared, finish.sh blends + encodes it (H.264) into web/ivy-pond/, progress.json is rewritten, and web/
# is copied to the NUC: example.com/ai-art/garden-live/ (owner-only /ai-art block). Stops when run_pond.sh and
# the moments are done (file DONE) or after 4 h.
cd "$(dirname "$0")" || exit 1
DEST=/mnt/vault/media/ai-art/web/garden-live
EXPECT=13
last=""
for i in $(seq 1 240); do
  now=$(ls [A-C]-*-s*.mp4 2>/dev/null | grep -v -- -web | sort | tr '\n' ' ')
  if [ "$now" != "$last" ]; then
    sh finish.sh > finish.log 2>&1
    n=$(echo $now | wc -w)
    newest=$(ls -t [A-C]-*-s*.mp4 2>/dev/null | grep -v -- -web | head -1)
    py -3 progress.py > /dev/null
    tar cf - -C web . | ssh server@100.64.0.10 "mkdir -p $DEST && tar xf - -C $DEST" && echo "$(date +%H:%M) sent $n/$EXPECT" >> watch.log
    last=$now
  fi
  [ -f DONE ] && break
  sleep 60
done
