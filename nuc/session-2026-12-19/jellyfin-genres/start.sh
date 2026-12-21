#!/bin/sh
# 12-19 (Jason: genre menu buttons in the Jellyfin app). Jellyfin's web files are read-only in the image, so on
# every container start: copy them to /cache/web-genres, add ONE script tag (genre-bar.js), point Jellyfin there.
# Built from this image's own files each start, so an image update can never leave a stale index.html.
# Any failure -> start Jellyfin exactly as the image would (no buttons, nothing broken).
# Undo: remove the jellyfin `entrypoint:` line and the /genres mount in docker-compose.yml.
SRC=/jellyfin/jellyfin-web
if rm -rf /cache/web-genres.new \
   && cp -a "$SRC" /cache/web-genres.new \
   && cp /genres/genre-bar.js /cache/web-genres.new/genre-bar.js \
   && { cp /livetv/groups.json /cache/web-genres.new/genre-groups.json || echo "[]" > /cache/web-genres.new/genre-groups.json; } \
   && V=$(md5sum /genres/genre-bar.js | cut -c1-10) \
   && sed -i "s#</body>#<script defer src=\"genre-bar.js?v=$V\"></script></body>#" /cache/web-genres.new/index.html \
   && grep -q 'genre-bar.js' /cache/web-genres.new/index.html \
   && rm -rf /cache/web-genres.old \
   && { [ ! -e /cache/web-genres ] || mv /cache/web-genres /cache/web-genres.old; } \
   && mv /cache/web-genres.new /cache/web-genres; then
  echo "genre-bar: web copy ready"
  export JELLYFIN_WEB_DIR=/cache/web-genres
  # Real copies, not symlinks: Jellyfin sends a symlink's own length (20 bytes) as Content-Length (found 12-19).
  # groups.json changes nightly (merge_livetv.py), so refresh the copy every 10 min (temp file + rename).
  ( while sleep 600; do
      cp /livetv/groups.json /cache/web-genres/.genre-groups.tmp 2>/dev/null \
        && mv /cache/web-genres/.genre-groups.tmp /cache/web-genres/genre-groups.json
    done ) &
else
  echo "genre-bar: setup failed, starting with the stock web files"
  export JELLYFIN_WEB_DIR="$SRC"
fi
exec /jellyfin/jellyfin "$@"
