#!/bin/bash
# step 4 proof part 2 (read-only): the 4 folders part 1 missed (apostrophe names were squashed into one arg)
cd /home/user/music-sort
docker run --rm --user 0 -v nas_music_relay:/music:ro -v /home/user/music-sort:/config --entrypoint python music-sort:2026-12-08 \
  /config/music_retire_plan.py "Jason's Music" "Mom's Music" "Jasons Personal Selection" "Jasons Personal Selection_1" > retire_plan2.out 2>&1
echo "rc=$?" >> retire_plan2.out
