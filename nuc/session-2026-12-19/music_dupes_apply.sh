#!/bin/sh
# music_dupes_apply.sh (2026-12-19): apply dupes-plan.tsv through beets (Library is beets-owned: never mv by hand).
# Each extra copy: `beet move -d /music/Originals-archive/dupes-2026-12-19` (archive has .ndignore, never #recycle),
# then `beet remove -f` (library row only; -d is never used, so no file is deleted). Batches of 50 ids.
# Undo: files sit in Originals-archive/dupes-2026-12-19/<same Library path>; beets DB backup
# ~/music-sort/library.db.before-dupes-move-20261219. Log: ~/music-fix-1219/dupes-apply.log
cd /home/user/music-fix-1219 || exit 1
B="docker run --rm -v nas_music_relay:/music -v /home/user/music-sort:/config music-sort:2026-12-08"
cut -f2 dupes-plan.tsv | sort -un > drop-ids
split -l 50 drop-ids batch.
n=0
for f in batch.*; do
  q=$(sed 's/^/id:/' "$f" | paste -sd, - | sed 's/,/ , /g')
  # shellcheck disable=SC2086
  $B move -d /music/Originals-archive/dupes-2026-12-19 $q > /dev/null 2>>dupes-apply.err &&
  $B remove -f $q > /dev/null 2>>dupes-apply.err &&
  n=$((n + $(wc -l < "$f"))) && echo "$(date +%T) done $n" >> dupes-apply.log || echo "$(date +%T) FAILED $f" >> dupes-apply.log
  rm -f "$f"
done
echo "$(date +%T) FINISHED $n" >> dupes-apply.log
