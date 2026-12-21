#!/usr/bin/env bash
# sudo-batch-2026-11-23.sh - every root step from the 11-23 session, in one run (Jason: "one script, run once").
#
#   sudo bash ~/nuc-homelab/sudo/sudo-batch-2026-11-23.sh
#
# Each section checks before it acts, prints one result line, and a failure in one does not stop the others.
# Re-running is safe: every step is idempotent. Summary at the end. Nothing here prints a secret.
#   1  CrowdSec firewall bouncer (install-bouncer.sh, written 08-28), then a test ban on a TEST-NET address.
#   2  USB SSD clean-up (approved 11-23): literal paths, no variables in rm.
#   3  Novashare review #8: Gotenberg-web (network "webprint") may not reach private addresses; a boot unit + a
#      10-minute timer keep the rule in place (the bridge name changes if the network is recreated).
#   4  T0033: SSH keys only (no passwords). A drop-in file that sorts before cloud-init's, checked with sshd -t,
#      then a reload. Running sessions stay open; keys are what the PC, Pi and Claude already use.
#   5  T0034: lock the root password (sudo is unaffected; nobody logs in as root). Stronger than changing it.
# Undo lines are printed per section.
# Variables: RES (result lines), BR (webprint bridge), SUB (its subnet).
set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo: sudo bash $0"; exit 1; }
RES=()
ok() { RES+=("OK   $1"); echo "  -> OK: $1"; }
bad() { RES+=("FAIL $1"); echo "  -> FAIL: $1"; }

echo "== 1/7 CrowdSec firewall bouncer"
if systemctl is-active -q crowdsec-firewall-bouncer; then
    ok "bouncer already active"
elif [ ! -r /home/user/nuc-homelab/bouncer.key ]; then
    docker exec nuc-homelab-crowdsec-1 cscli bouncers add nuc-firewall -o raw > /home/user/nuc-homelab/bouncer.key \
        && chown server:server /home/user/nuc-homelab/bouncer.key && chmod 600 /home/user/nuc-homelab/bouncer.key
    bash /home/user/nuc-homelab/install-bouncer.sh >/tmp/bouncer-install.log 2>&1 && ok "bouncer installed" || bad "bouncer install (see /tmp/bouncer-install.log)"
else
    bash /home/user/nuc-homelab/install-bouncer.sh >/tmp/bouncer-install.log 2>&1 && ok "bouncer installed" || bad "bouncer install (see /tmp/bouncer-install.log)"
fi
if systemctl is-active -q crowdsec-firewall-bouncer; then
    docker exec nuc-homelab-crowdsec-1 cscli decisions add --ip 192.0.2.77 --duration 2m --reason "sudo-batch test" >/dev/null 2>&1
    sleep 12
    if nft list ruleset 2>/dev/null | grep -q "192.0.2.77"; then ok "test ban reached nftables"; else bad "test ban not in nftables after 12 s"; fi
    docker exec nuc-homelab-crowdsec-1 cscli decisions delete --ip 192.0.2.77 >/dev/null 2>&1
fi
echo "   undo: systemctl disable --now crowdsec-firewall-bouncer"

echo "== 2/7 USB SSD clean-up"
[ -e /mnt/vault/backups/docker/2026-11-14 ] && /bin/rm -rf -- /mnt/vault/backups/docker/2026-11-14
[ -e /mnt/vault/restore-20261115 ] && /bin/rm -rf -- /mnt/vault/restore-20261115
[ -d /mnt/vault/undelete-m ] && rmdir /mnt/vault/undelete-m 2>/dev/null
if [ ! -e /mnt/vault/backups/docker/2026-11-14 ] && [ ! -e /mnt/vault/restore-20261115 ]; then
    ok "old docker copy and restore folder removed; free on vault: $(df -h --output=avail /mnt/vault | tail -1 | tr -d ' ')"
else bad "SSD clean-up"; fi
[ -e /mnt/vault/undelete-m ] && bad "/mnt/vault/undelete-m not empty, left alone"

echo "== 3/7 webprint egress block (review #8)"
cat > /usr/local/sbin/webprint-egress.sh <<'EOS'
#!/usr/bin/env bash
# webprint-egress.sh (2026-11-23, Novashare review #8): Gotenberg-web prints any public page, and Chromium follows
# iframes; a public DNS name pointing at a LAN address got past the URL deny list. This blocks the "webprint"
# docker network from reaching private, CGNAT (Tailscale) and link-local addresses at the firewall. Traffic inside
# the network itself (intake <-> gotenberg-web) and replies stay allowed. Idempotent: rebuilds its own chain.
set -euo pipefail
id=$(docker network inspect -f '{{.Id}}' webprint 2>/dev/null) || exit 0
BR="br-${id:0:12}"
SUB=$(docker network inspect -f '{{range .IPAM.Config}}{{.Subnet}}{{end}}' webprint)
iptables -N WEBPRINT-EGRESS 2>/dev/null || iptables -F WEBPRINT-EGRESS
iptables -A WEBPRINT-EGRESS -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN
iptables -A WEBPRINT-EGRESS -d "$SUB" -j RETURN
for net in 10.0.0.0/8 172.16.0.0/12 192.168.1.0/16 100.64.0.0/10 169.254.0.0/16; do
    iptables -A WEBPRINT-EGRESS -d "$net" -j DROP
done
iptables -C DOCKER-USER -i "$BR" -j WEBPRINT-EGRESS 2>/dev/null || iptables -I DOCKER-USER 1 -i "$BR" -j WEBPRINT-EGRESS
EOS
chmod 755 /usr/local/sbin/webprint-egress.sh
cat > /etc/systemd/system/webprint-egress.service <<'EOS'
[Unit]
Description=Block the webprint docker network from private addresses (Novashare review #8)
After=docker.service
Requires=docker.service
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/webprint-egress.sh
EOS
cat > /etc/systemd/system/webprint-egress.timer <<'EOS'
[Unit]
Description=Re-apply the webprint egress block (network recreated -> new bridge name)
[Timer]
OnBootSec=2min
OnUnitActiveSec=10min
[Install]
WantedBy=timers.target
EOS
systemctl daemon-reload
# probe: any HTTP answer (even 403) = the address was REACHED; no answer within 5 s = blocked
probe() { docker run --rm --network webprint alpine:3.20 sh -c "wget -S -T 5 -O /dev/null $1 2>&1 | grep -q 'HTTP/' && echo reached || echo blocked" 2>/dev/null; }
before=$(probe http://192.168.1.86:8100/healthz)
systemctl enable --now webprint-egress.timer >/dev/null 2>&1
if systemctl start webprint-egress.service; then
    lan=$(probe http://192.168.1.86:8100/healthz)
    pub=$(probe https://example.com/)
    [ "$lan" = blocked ] && [ "$pub" = reached ] && ok "webprint: LAN $before before -> blocked now; internet reached" \
        || bad "webprint check: LAN before=$before now=$lan, internet=$pub"
else bad "webprint-egress.service failed"; fi
echo "   undo: systemctl disable --now webprint-egress.timer; iptables -D DOCKER-USER -i br-<id> -j WEBPRINT-EGRESS"

echo "== 4/7 SSH keys only (T0033)"
cat > /etc/ssh/sshd_config.d/10-keys-only.conf <<'EOS'
# 2026-11-23 (T0033): keys only. Sorts before 50-cloud-init.conf, and sshd keeps the FIRST value it reads.
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
EOS
if sshd -t; then
    systemctl reload ssh 2>/dev/null || systemctl reload sshd
    [ "$(sshd -T 2>/dev/null | awk '/^passwordauthentication/{print $2}')" = no ] && ok "SSH passwords off (keys only)" || bad "sshd -T still says passwords on"
else
    rm -f /etc/ssh/sshd_config.d/10-keys-only.conf; bad "sshd -t refused the drop-in (removed, nothing changed)"
fi
echo "   undo: rm /etc/ssh/sshd_config.d/10-keys-only.conf && systemctl reload ssh"

echo "== 5/7 lock the root password (T0034)"
passwd -l root >/dev/null 2>&1 && [ "$(passwd -S root | awk '{print $2}')" = L ] && ok "root password locked (sudo unaffected)" || bad "root lock"
echo "   undo: passwd -u root"

echo "== 6/7 NUC clock to New York time + matching crontab (T0169)"
# Jason 11-23: "NUC clock to New York". CRON_TZ in the crontab was ignored, so jobs ran on UTC. The crontab from
# sudo/crontab-newyork.txt converts the five lines that were written in UTC on purpose (GitHub pull/merge/stable,
# Tuesday update mail) and drops a finished one-off; every other line was already meant as New York time.
# The CURRENT crontab is converted at run time (crontab_to_newyork.py), so lines added since 11-23 are kept.
crontab -u server -l > /home/user/archive/crontab.before-tz-switch 2>/dev/null; chown server:server /home/user/archive/crontab.before-tz-switch
if python3 /home/user/nuc-homelab/sudo/crontab_to_newyork.py < /home/user/archive/crontab.before-tz-switch > /tmp/crontab.ny; then
    timedatectl set-timezone America/New_York && crontab -u server /tmp/crontab.ny && systemctl restart cron \
        && ok "clock is $(timedatectl show -p Timezone --value); crontab converted ($(crontab -u server -l | grep -c .) lines)" \
        || bad "timezone or crontab switch"
else bad "crontab conversion refused: clock NOT changed"; fi
echo "   undo: timedatectl set-timezone Etc/UTC && crontab -u server /home/user/archive/crontab.before-tz-switch"

echo "== 7/7 file permissions: auth data (T0206), frigate key (T0351); docker log caps (T0179)"
# auth-data: files owned by the auth container (uid 999) with group server; "other" could read the password hashes.
# 660 keeps the container (owner) and Jason's admin tools (group) working; people.json was owned by server -> 999.
AD=/home/user/nuc-homelab/auth-data
chown 999:1000 "$AD/people.json" 2>/dev/null
find "$AD" -maxdepth 1 -type f -name '*.json' -perm /004 -exec chmod 660 {} +
if [ -z "$(find "$AD" -maxdepth 1 -type f -perm /004)" ] && docker exec auth-nuc sh -c 'wget -qO- "http://127.0.0.1:${APP_PORT}/healthz" >/dev/null 2>&1'; then
    docker restart auth-nuc >/dev/null; sleep 8
    docker exec auth-nuc sh -c 'wget -qO- "http://127.0.0.1:${APP_PORT}/healthz" >/dev/null 2>&1' \
        && ok "auth-data not world-readable; auth healthy after restart" || bad "auth unhealthy after chmod: undo below"
else bad "auth-data still has world-readable files"; fi
echo "   undo: chmod 644 $AD/*.json && docker restart auth-nuc"
[ -f /home/user/nuc-homelab/frigate/config/notifications.pem ] && chmod 600 /home/user/nuc-homelab/frigate/config/notifications.pem \
    && ok "frigate notifications.pem is 600"
bash /home/user/learning-src/nuc-log-caps.sh >/tmp/log-caps.out 2>&1 && ok "docker log caps set ($(tail -1 /tmp/log-caps.out | cut -c1-60))" \
    || bad "nuc-log-caps.sh (see /tmp/log-caps.out)"

[ -f /mnt/vault/backups/master/.w ] && [ ! -s /mnt/vault/backups/master/.w ] && /bin/rm -f /mnt/vault/backups/master/.w && ok "T0493 empty test file removed"

echo
echo "================ summary ================"
printf '%s\n' "${RES[@]}"
