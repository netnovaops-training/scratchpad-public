set -u
B=~/backups/smb-20261213; umask 077
cd ~/stack
echo "3.0 left: $(grep -c 'vers=3\.0' compose-download.yml)"
~/bin/dc-stack config -q </dev/null || { cp -p $B/compose-download.yml.bak compose-download.yml; echo restored; exit 1; }
~/bin/dc-stack stop firefox qbittorrent metube </dev/null >/dev/null 2>&1
~/bin/dc-stack rm -f firefox qbittorrent metube </dev/null >/dev/null 2>&1
docker volume rm alex_nas_downloads && ~/bin/dc-stack up -d firefox qbittorrent metube </dev/null 2>&1 | grep -iv warn | tail -4
sleep 10
mount | grep alex_nas_downloads | grep -oE 'vers=[^,]*|seal' | paste -sd' '
docker ps --filter name=firefox --filter name=qbittorrent --filter name=metube --format '{{.Names}} {{.Status}}'
sudo cp -p /etc/fstab $B/fstab.pi.bak
sudo sed -i '12s|^192.168.1.68:/volume1/videos|# 2026-12-13 NFS off (P1-SEC-nas-move-nfs-shares-smb-3), unused: 192.168.1.68:/volume1/videos|' /etc/fstab
grep -nE 'nfs' /etc/fstab
