#!/bin/bash
# abyss-trim-move.sh (2026-11-24) - run as root by DSM Task Scheduler ("Abyss trimmed clips to Photos", every 5 min).
# Moves finished Abyss "Save to library" clips from the write-only drop share into Jason's Synology Photos space:
#   /volume1/AbyssTrimmed/Trimmed/YYYY/MM/<name>  ->  /volume1/homes/jay/Photos/Trimmed/YYYY/MM/<name>
# Why a drop share: the NUC's NAS login (abyss-trim) can write ONLY to AbyssTrimmed and has no access to homes,
# so a stolen NUC credential can never read or change Jason's library. Root (this task) does the last hop.
# Skips: names starting with "." or containing ".part" (upload in progress), empty files (the save route's
# O_EXCL name reservation is empty until the upload lands), files modified in the last 60 s, anything not
# under YYYY/MM/. Never overwrites: a clash becomes <stem>-2.<ext>, -3, ...
# Copy then delete (the two shares are separate btrfs subvolumes; cp --reflink=auto shares the blocks), so the
# new file inherits the Photos folder ACL like every other library file; then owner jay:users, mtime kept.
# Log: counts only, one line per run that moved something or hit an error (no file names).
SRC=/volume1/AbyssTrimmed/Trimmed
DST=/volume1/homes/jay/Photos/Trimmed
LOG=/volume1/homes/jay/photos_syno/abyss-trim-move.log
ACLTOOL=/usr/syno/bin/synoacltool

exec 9>/tmp/abyss-trim-move.lock
flock -n 9 || exit 0
[ -d "$SRC" ] || exit 0

moved=0; skipped=0; errors=0
now=$(date +%s)
while IFS= read -r -d '' f; do
    rel=${f#"$SRC"/}
    ym=${rel%/*}
    name=${rel##*/}
    case "$ym" in [0-9][0-9][0-9][0-9]/[0-9][0-9]) ;; *) skipped=$((skipped+1)); continue ;; esac
    case "$name" in .*|*.part*) skipped=$((skipped+1)); continue ;; esac
    if [ ! -s "$f" ]; then skipped=$((skipped+1)); continue; fi
    m=$(stat -c %Y "$f") || { errors=$((errors+1)); continue; }
    if [ $((now - m)) -lt 60 ]; then skipped=$((skipped+1)); continue; fi

    d="$DST/$ym"
    if [ ! -d "$d" ]; then
        mkdir -p "$d" && chown jay:users "$DST" "$DST/${ym%/*}" "$d" || { errors=$((errors+1)); continue; }
    fi
    case "$name" in
        ?*.*) stem=${name%.*}; ext=".${name##*.}" ;;
        *) stem=$name; ext="" ;;
    esac
    t="$d/$name"; n=2
    while [ -e "$t" ]; do t="$d/$stem-$n$ext"; n=$((n+1)); done

    tmp="$d/.abyss-trim-$$.tmp"
    if cp --reflink=auto "$f" "$tmp" && [ "$(stat -c %s "$tmp")" = "$(stat -c %s "$f")" ] \
        && chown jay:users "$tmp" && touch -r "$f" "$tmp" && [ ! -e "$t" ] && mv -n "$tmp" "$t" \
        && [ ! -e "$tmp" ]; then
        [ -x "$ACLTOOL" ] && "$ACLTOOL" -enforce-inherit "$t" >/dev/null 2>&1
        rm -f "$f" && moved=$((moved+1)) || errors=$((errors+1))
    else
        rm -f "$tmp"
        errors=$((errors+1))
    fi
done < <(find "$SRC" -mindepth 3 -maxdepth 3 -type f -print0)

if [ "$moved" -gt 0 ] || [ "$errors" -gt 0 ]; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') moved=$moved skipped=$skipped errors=$errors" >> "$LOG"
fi
exit 0
