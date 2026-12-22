#!/bin/sh
# 12-19 (Jason: genre menu buttons in the Jellyfin app). Jellyfin's web files are read-only in the image, so on
# every container start: copy them to /config/web-genres, add ONE script tag (genre-bar.js), point Jellyfin there.
# Built from this image's own files each start, so an image update can never leave a stale index.html.
# Any failure -> start Jellyfin exactly as the image would (no buttons, nothing broken).
# 12-21 FIX: the copy lived in /cache with cp -a (Oct 26 file dates); Jellyfin's daily "Clean Cache Directory" task
# deleted 2,289 of 2,292 files as old cache (03:09) -> web client 404s, black screen in the app, SSO stuck on
# "Logging in...". Now: /config/web-genres (never cleaned) and plain cp -r (fresh dates).
# Undo: remove the jellyfin `entrypoint:` line and the /genres mount in docker-compose.yml.
SRC=/jellyfin/jellyfin-web
if rm -rf /config/web-genres.new \
   && cp -r "$SRC" /config/web-genres.new \
   && cp /genres/genre-bar.js /config/web-genres.new/genre-bar.js \
   && { cp /livetv/groups.json /config/web-genres.new/genre-groups.json || echo "[]" > /config/web-genres.new/genre-groups.json; } \
   && V=$(md5sum /genres/genre-bar.js | cut -c1-10) \
   && sed -i "s#</body>#<script defer src=\"genre-bar.js?v=$V\"></script></body>#" /config/web-genres.new/index.html \
   && grep -q 'genre-bar.js' /config/web-genres.new/index.html \
   && rm -rf /config/web-genres.old \
   && { [ ! -e /config/web-genres ] || mv /config/web-genres /config/web-genres.old; } \
   && mv /config/web-genres.new /config/web-genres; then
  echo "genre-bar: web copy ready"
  export JELLYFIN_WEB_DIR=/config/web-genres
  # Real copies, not symlinks: Jellyfin sends a symlink's own length (20 bytes) as Content-Length (found 12-19).
  # groups.json changes nightly (merge_livetv.py), so refresh the copy every 10 min (temp file + rename).
  ( while sleep 600; do
      cp /livetv/groups.json /config/web-genres/.genre-groups.tmp 2>/dev/null \
        && mv /config/web-genres/.genre-groups.tmp /config/web-genres/genre-groups.json
    done ) &
else
  echo "genre-bar: setup failed, starting with the stock web files"
  export JELLYFIN_WEB_DIR="$SRC"
fi
exec /jellyfin/jellyfin "$@"
