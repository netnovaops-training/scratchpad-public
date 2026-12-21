#!/bin/bash
# make_sb_volumes.sh (2026-11-24, abyssfind-sb SANDBOX): READ-ONLY (at the mount: "ro" + 0444/0555) CIFS volumes of
# the NAS shares Find reads, so the sandbox proves the live design (read-only at the mount AND in the container).
# The NAS login comes from Proton Pass ("NUC services" / "NAS homelab SMB password") through ~/bin/pass run: it is
# only in that process's environment and in the volume's options (like every NAS volume here); never printed.
# Undo: docker volume rm abyssfind-sb-videos-ro abyssfind-sb-private-ro abyssfind-sb-paperless-ro abyssfind-sb-downloads-ro
set -euo pipefail
REFS=$(mktemp)
trap 'trash-put "$REFS" 2>/dev/null || true' EXIT
cat > "$REFS" <<'EOF'
NAS_HOMELAB_USER=pass://NUC services/NAS homelab SMB password/username
NAS_HOMELAB_PASS=pass://NUC services/NAS homelab SMB password/password
EOF
~/bin/pass run --env-file "$REFS" -- bash -c '
for pair in videos-ro=videos private-ro=private paperless-ro=Paperless/media/documents/originals downloads-ro=Downloads; do
  name=abyssfind-sb-${pair%%=*}; share=${pair#*=}
  docker volume inspect "$name" >/dev/null 2>&1 && { echo "$name exists"; continue; }
  docker volume create --driver local --opt type=cifs --opt device="//192.168.1.68/$share" \
    --opt o="username=$NAS_HOMELAB_USER,password=$NAS_HOMELAB_PASS,vers=3.0,uid=1000,gid=1000,ro,file_mode=0444,dir_mode=0555,noserverino,soft" \
    "$name" >/dev/null && echo "$name created (read-only)"
done'
