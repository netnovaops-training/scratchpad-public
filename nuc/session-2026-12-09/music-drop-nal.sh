#!/bin/bash
# Music sort step 5 (2026-12-09, Jason: "remove needs a look"). Waits for step 4 to finish, saves a list of
# what was in /music/Library-needs-a-look (copies only; originals stay in their source folders), then deletes it.
set -u
cd /home/user/music-sort
until grep -q -E "STEP4 done|NOT run|STOPPED|nothing to tag" tag-noid.out 2>/dev/null; do sleep 120; done
docker run --rm --user 0 -v nas_music_relay:/music alpine sh -c "cd /music && [ -d Library-needs-a-look ] && find Library-needs-a-look -type f > /tmp/l; cat /tmp/l 2>/dev/null" > needs-a-look-list.txt
echo "$(date) NAL list: $(wc -l < needs-a-look-list.txt) files"
docker run --rm --user 0 -v nas_music_relay:/music alpine rm -rf /music/Library-needs-a-look
echo "$(date) NAL-REMOVED"
