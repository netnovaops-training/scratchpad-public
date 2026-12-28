#!/bin/sh
# videos.sh (2026-12-22): the 2 music videos in "Jason's Music/Music Vids/OutKast" -> NAS videos share
# "Music Videos/<artist>/" (Jellyfin General library). Copy, SHA-256 must match, then remove the source. Jason: yes.
set -eu
S="/music/Jason's Music/Music Vids/OutKast"
D="/videos/Music Videos"
mv1() {  # $1 source name, $2 artist folder, $3 new name
  src="$S/$1"; dst="$D/$2/$3"
  [ -f "$src" ] || { echo "missing: $1"; return; }
  mkdir -p "$D/$2"
  [ -e "$dst" ] && { echo "exists, skipped: $dst"; return; }
  cp -p "$src" "$dst"
  a=$(sha256sum "$src" | cut -c1-64); b=$(sha256sum "$dst" | cut -c1-64)
  if [ "$a" = "$b" ]; then rm -f "$src"; echo "moved (sha ok): $2/$3"; else rm -f "$dst"; echo "SHA MISMATCH, kept source: $1"; fi
}
mv1 "Outkast  - Roses Official Video.mp4" "OutKast" "OutKast - Roses (Official Video).mp4"
mv1 "Macy Gray -  I Try Live .mp4" "Macy Gray" "Macy Gray - I Try (Live).mp4"
ls -la "$D"/*/
