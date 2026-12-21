#!/bin/sh
# apply_nuc_apps.sh - put the new Kavita and Jellyfin OIDC secrets into their own stores (2026-11-24).
# Run on the NUC AFTER rotate_oidc_pass.py:  ~/bin/pass run --env-file ~/nuc-homelab/secrets.refs -- sh apply_nuc_apps.sh
# The values arrive as env vars from pass run; each helper container gets them by NAME (-e NEW), never in argv.
# Kavita and Jellyfin are stopped first (so they cannot write the old value back) and stay stopped:
# they are started after the one auth-nuc restart. Backups of every touched file go to the archive first.
set -eu
A=/home/user/archive/2026-11-24/oidc-rotate
H=/home/user/scratchpad/oidc
umask 077
for v in OIDC_SECRET_KAVITA OIDC_SECRET_JELLYFIN; do
  eval "x=\${$v:-}"; [ ${#x} -ge 32 ] || { echo "$v not injected; run under pass run"; exit 1; }
done
docker stop kavita jellyfin >/dev/null
docker cp kavita:/kavita/config/appsettings.json $A/kavita-appsettings.json
docker cp kavita:/kavita/config/kavita.db $A/kavita.db
docker cp jellyfin:/config/plugins/configurations/SSO-Auth.xml $A/jellyfin-SSO-Auth.xml
chmod 600 $A/kavita-appsettings.json $A/kavita.db $A/jellyfin-SSO-Auth.xml

run() {  # run <volume> <new-var> args...
  vol=$1; var=$2; shift 2
  eval "NEW=\$$var"; export NEW
  docker run --rm -e NEW -v "$vol":/v \
    -v $A/auth.nuc.env:/old.env:ro -v $H/edit_volume_secret.py:/e.py:ro \
    python:3.12-slim python -I /e.py "$@"
  unset NEW
}
run nuc-homelab_kavita_config OIDC_SECRET_KAVITA kavita text /v/appsettings.json
run nuc-homelab_kavita_config OIDC_SECRET_KAVITA kavita sqlite /v/kavita.db ServerSetting Key 40 Value
run nuc-homelab_jellyfin_config OIDC_SECRET_JELLYFIN jellyfin text /v/plugins/configurations/SSO-Auth.xml
echo "kavita + jellyfin edited; both still stopped"
