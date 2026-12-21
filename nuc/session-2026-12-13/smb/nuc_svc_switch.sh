#!/bin/bash
# 2026-12-13 P1-SEC-nas-move-nfs-shares-smb-3: per-service NAS users. Run via ~/bin/pass run --env-file /tmp/svc.refs.
# media-svc: Downloads, Jason-Only, videos, private. paperless-svc: Paperless x3. backup-svc: kopia repo.
# homelab stays only on the (uncreated) nas_pictures volume. Undo: .bak4 / env.bak2 + ext-*.o in ~/backups/smb-20261213.
set -u
B=~/backups/smb-20261213; umask 077; cd ~/nuc-homelab || exit 1
pgrep -x kopia >/dev/null && { echo "kopia running, stop"; exit 1; }
SVCS="abyss download-scan jellyfin roomcam-nas-sync intake paperless-ngx find"
PROJ="nuc-homelab_nas_downloads nuc-homelab_nas_jason_only nuc-homelab_nas_private nuc-homelab_nas_videos"
cp -p docker-compose.yml $B/docker-compose.yml.bak4; cp -p .env $B/env.bak2
grep -q '^NAS_MEDIA_PASSWORD=' .env || cat >> .env <<'R'
# 2026-12-13 per-service NAS users (P1-SEC-nas-move-nfs-shares-smb-3)
NAS_MEDIA_PASSWORD=pass://Local accounts/NAS media-svc/password
NAS_PAPERLESS_PASSWORD=pass://Local accounts/NAS paperless-svc/password
NAS_BACKUP_PASSWORD=pass://Local accounts/NAS backup-svc/password
R
awk '/device: "\/\/192\.168\.86\.68\/(Downloads|videos|private)/{m=1} /^ *#? *o: "username=homelab/{ if(m){sub(/username=homelab,password=\$\{NAS_HOMELAB_PASSWORD\}/,"username=media-svc,password=${NAS_MEDIA_PASSWORD}")} m=0 } {print}' $B/docker-compose.yml.bak4 > /tmp/dc.new
cat /tmp/dc.new > docker-compose.yml; rm /tmp/dc.new   # same inode
echo "media-svc lines: $(grep -c 'username=media-svc' docker-compose.yml)  homelab left: $(grep -c 'username=homelab' docker-compose.yml)"
~/bin/dc config -q </dev/null || { cat $B/docker-compose.yml.bak4 > docker-compose.yml; echo "config bad, restored"; exit 1; }
~/bin/dc stop $SVCS </dev/null >/dev/null 2>&1; ~/bin/dc rm -f $SVCS </dev/null >/dev/null 2>&1
mk(){ v=$1; u=$2; pw=$3
  rest=$(sed -E 's/(^|,)(username|password)=[^,]*//g; s/^,//' $B/ext-$v.o | sed 's/vers=3\.0/vers=3.1.1,seal/')
  docker volume rm $v >/dev/null && docker volume create --driver local --opt type=cifs --opt device="$(cat $B/ext-$v.dev)" --opt o="username=$u,password=$pw,$rest" $v >/dev/null && echo "recreated $v as $u"; }
for v in $PROJ; do docker volume rm $v >/dev/null && echo "rm $v"; done
mk nas_paperless_media paperless-svc "$PAPERLESS_SVC"; mk nas_paperless_consume paperless-svc "$PAPERLESS_SVC"
mk nas_paperless_export paperless-svc "$PAPERLESS_SVC"; mk nas_computer_backup backup-svc "$BACKUP_SVC"
~/bin/dc up -d $SVCS </dev/null 2>&1 | grep -E 'Started|Error|error' | tail -8
sleep 25
for v in $PROJ nas_paperless_media nas_paperless_consume nas_paperless_export nas_computer_backup; do
  echo "$v $(docker volume inspect -f '{{index .Options "o"}}' $v | grep -oE 'username=[^,]*|vers=[^,]*|seal' | paste -sd' ')"; done
docker ps --filter name=jellyfin --filter name=paperless-ngx --filter name=intake --filter name=find --filter name=abyss-1 --filter name=download-scan --filter name=roomcam-nas --format '{{.Names}} {{.Status}}'
docker run --rm -v nas_computer_backup:/repo:ro alpine:3 ls /repo | head -2
