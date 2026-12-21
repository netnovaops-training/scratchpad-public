#!/bin/sh
# Signed-out status per URL (no cookies). Usage: sh gate.sh > before.txt ; diff before.txt after.txt
for u in https://gallery.example.com/ https://gallery.example.com/screen/ https://gallery.example.com/screen/index.html \
  https://gallery.example.com/screen/media/index.json https://gallery.example.com/screen/media/video/beach_any_day_storm_1.mp4 \
  https://gallery.example.com/screen/living.html https://example.com/home/ \
  https://relax.example.com/ https://relax.example.com/media/index.json https://relax.example.com/media/sounds/bees.opus \
  https://relax.example.com/media/video/beach_any_day_storm_1.mp4 https://relax.example.com/media/art/x.webp \
  https://relax.example.com/media/stations.json https://relax.example.com/preview/index.html https://relax.example.com/index.html.before-tv-1218 \
  https://relax.example.com/living/manifest.json https://relax.example.com/living/ivy-pond/base-v5.webp https://relax.example.com/living.html \
  https://relax.example.com/living/living.js.before-trees-1218 https://relax.example.com/../index.json https://relax.example.com/media/../video/ ; do
  printf '%s %s\n' "$(curl -s -o /dev/null -w '%{http_code}' --path-as-is "$u?gate=$(date +%s)")" "$u"; done
