#!/bin/bash
# 12-12 naming fix step 2: YouTube Music -> Library (copy; MusicBrainz strong matches, rest as-is with rule-cleaned tags).
# srclog plugin writes source->destination to srclog.tsv for step 4.
cd /home/user/music-sort
echo "$(date) start" > import2.out
docker run --rm --user 0 -v nas_music_relay:/music -v /home/user/music-sort:/config music-sort:2026-12-08 \
  -c /config/config-import2.yaml import -l /config/import2.log "/music/YouTube Music" >> import2.out 2>&1
echo "$(date) rc=$?" >> import2.out
