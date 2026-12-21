set -u
B=~/backups/smb-20261213; umask 077; cd ~/stack
cp -p compose-download.yml $B/compose-download.yml.bak2; cp -p secrets.refs $B/secrets.refs.bak2
grep -q '^NAS_MEDIA_SVC_PASSWORD=' secrets.refs || echo 'NAS_MEDIA_SVC_PASSWORD=pass://Local accounts/NAS media-svc/password' >> secrets.refs
sed -i 's/username=homelab,password=\${NAS_HOMELAB_PASSWORD[^}]*}/username=media-svc,password=${NAS_MEDIA_SVC_PASSWORD:?run via pass run}/' compose-download.yml
echo "media-svc: $(grep -c 'username=media-svc' compose-download.yml) homelab: $(grep -c 'username=homelab' compose-download.yml)"
~/bin/dc-stack config -q </dev/null || { cp -p $B/compose-download.yml.bak2 compose-download.yml; echo restored; exit 1; }
~/bin/dc-stack stop firefox qbittorrent metube </dev/null >/dev/null 2>&1; ~/bin/dc-stack rm -f firefox qbittorrent metube </dev/null >/dev/null 2>&1
docker volume rm alex_nas_downloads >/dev/null && ~/bin/dc-stack up -d firefox qbittorrent metube </dev/null 2>&1 | grep -E 'Started|rror'
sleep 10
docker volume inspect -f '{{index .Options "o"}}' alex_nas_downloads | grep -oE 'username=[^,]*|vers=[^,]*|seal' | paste -sd' '
docker ps --filter name=firefox --filter name=qbittorrent --filter name=metube --format '{{.Names}} {{.Status}}'
docker exec qbittorrent sh -c 'ls / >/dev/null' ; docker run --rm -v alex_nas_downloads:/m alpine:3 sh -c 'touch /m/.svc-write-test && rm /m/.svc-write-test' && echo "write OK"
