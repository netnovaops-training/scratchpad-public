#!/bin/bash
# 2026-12-13 P1-SEC-nas-move-nfs-shares-smb-3: move every NUC cifs volume from vers=3.0 to vers=3.1.1,seal
# and drop the last NFS volume (nas_photo_messagejay; its only user mj-nas-copy is retired since 11-04).
# Passwords were already Pass refs (${NAS_HOMELAB_PASSWORD}, ${NAS_ABYSS_TRIM_PASSWORD}) -- never printed here.
# External volumes (paperless x3, computer backup) are recreated from their own saved options, vers swapped.
# Undo: cp ~/backups/smb-20261213/docker-compose.yml.bak3 back, then re-run with the saved ext-*.o files (600).
set -u
B=~/backups/smb-20261213; umask 077; mkdir -p $B
cd ~/nuc-homelab || exit 1
SVCS="abyss download-scan jellyfin roomcam-nas-sync intake paperless-ngx find"
PROJ="nuc-homelab_nas_abyss_trimmed nuc-homelab_nas_downloads nuc-homelab_nas_jason_only nuc-homelab_nas_private nuc-homelab_nas_videos"
EXT="nas_paperless_media nas_paperless_consume nas_paperless_export nas_computer_backup"

pgrep -x kopia >/dev/null && { echo "kopia running, stop"; exit 1; }
cp -p docker-compose.yml $B/docker-compose.yml.bak3
for v in $EXT; do docker volume inspect -f '{{index .Options "o"}}' $v > $B/ext-$v.o; docker volume inspect -f '{{index .Options "device"}}' $v > $B/ext-$v.dev; done
for v in $PROJ nas_photo_messagejay; do docker volume inspect $v > $B/vol-$v.json; done

sed -i 's/vers=3\.0,/vers=3.1.1,seal,/' docker-compose.yml   # in place (same inode)
echo "compose 3.0 left: $(grep -c 'vers=3\.0' docker-compose.yml)  3.1.1+seal: $(grep -c 'vers=3.1.1,seal' docker-compose.yml)"
~/bin/dc config -q || { echo "config bad, restoring"; cp -p $B/docker-compose.yml.bak3 docker-compose.yml; exit 1; }

~/bin/dc stop $SVCS >/dev/null 2>&1; ~/bin/dc rm -f $SVCS >/dev/null 2>&1
for v in $PROJ $EXT nas_photo_messagejay; do docker volume rm $v >/dev/null && echo "rm $v" || echo "RM FAILED $v (in use by: $(docker ps -a --filter volume=$v --format '{{.Names}}'))"; done
for v in $EXT; do
  o=$(sed 's/vers=3\.0/vers=3.1.1,seal/' $B/ext-$v.o)
  docker volume create --driver local --opt type=cifs --opt device="$(cat $B/ext-$v.dev)" --opt o="$o" $v >/dev/null && echo "created $v"
done
~/bin/dc up -d $SVCS 2>&1 | grep -v -i 'warn' | tail -12
sleep 20
echo; echo "== mounts"; mount | grep 192.168.1.68 | grep -oE '^[^ ]+|vers=[^,]*|seal' | paste -d' ' - - - 2>/dev/null
echo "== containers"; docker ps -a --filter name=jellyfin --filter name=paperless --filter name=intake --filter name=find --filter name=abyss --filter name=download-scan --filter name=roomcam --format '{{.Names}} {{.Status}}'
echo "== backup repo"; docker run --rm -v nas_computer_backup:/repo:ro alpine:3 sh -c 'ls /repo | head -3; mount | grep /repo | grep -oE "vers=[^,]*|seal"'
