# os_update: OS patch + tidy for the NUC and the Pi

Ticket: `P1-SEC-patch-cve-watch-every-machine-container`, part 5/9 (autopilot 2026-12-07).

`os_update.sh` installs pending apt upgrades (never removes a package), cleans the apt cache, vacuums the
journal to 30 days / 500 MB, prunes dangling Docker images older than 30 days (tagged `:before-*` rollback
images are never touched), and reboots only when `/var/run/reboot-required` exists and `--reboot` is given.
`/mnt/vault` is logged, never waited on. Default is `--dry-run` (changes nothing, no root needed).

## Tested (2026-12-07 08:13-08:14 ET, dry runs)

| Machine | apt | kept back | apt cache | journal | dangling images | reboot |
|---|---|---|---|---|---|---|
| NUC | 0 to upgrade | 0 | 15M | 4G (vacuum target 500M) | 17 | not needed |
| Pi | 0 to upgrade | 18 (libcamera 0.7->0.8 + pipewire, needs full-upgrade, not security) | 742M | 58.4M | 14 | not needed |

Also checked: `--apply` as a normal user exits 2 "needs root"; `sudo ... --dry-run` after a user dry run works
(first version failed here on `/tmp/os-update.lock`, fixed: root locks in `/run/lock`).
Not yet run with `--apply` anywhere.

## Install (needs root: Jason on the NUC; on the Pi `sudo` works without a password)

Schedule (Jason 2026-12-06): Mon/Wed/Sat; NUC 03:00 ET, Pi 15:00 ET (12 h apart).

```bash
sudo install -m 755 os_update.sh /usr/local/sbin/os_update.sh
sudo tee /etc/systemd/system/os-update.service >/dev/null <<'EOF'
[Unit]
Description=OS updates + tidy (os_update.sh)
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
# NUC: --reboot --pre-reboot "sudo -u server python3 /home/user/learning-src/maint_notice.py announce 1 os-updates"
# Pi:  --reboot
ExecStart=/usr/local/sbin/os_update.sh --apply --reboot
EOF
sudo tee /etc/systemd/system/os-update.timer >/dev/null <<'EOF'
[Unit]
Description=OS updates Mon/Wed/Sat

[Timer]
# NUC: 03:00   Pi: 15:00   (both machines run America/New_York)
OnCalendar=Mon,Wed,Sat 03:00
Persistent=false

[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now os-update.timer
systemctl list-timers os-update.timer
```

Undo: `sudo systemctl disable --now os-update.timer`. Log: `/var/log/os-update.log`.

The NUC already runs Ubuntu's `unattended-upgrades` daily (security pocket). This adds the rest of the
updates, the tidy-up and the reboot decision; it does not replace it.

## Backups wait for nothing, apt waits for backups (2026-12-12, P2-BAK-nightly-os-upgrade-restarted-docker-middle)

12-12 03:00 an apt upgrade (containerd.io, docker-ce-cli) restarted Docker in the middle of kopia-vault (02:15,
now ~45 min long); the SSD Kopia copy failed. Fix: step 0 of os_update.sh waits up to 120 min
(`OS_UPDATE_HOLD_WAIT_MIN`) while any `/run/reboot-hold` file younger than 24 h exists, then patches anyway.
The NUC crontab runs kopia-nuc and kopia-vault under `~/bin/hold-reboot` so they make those files.
Tested 12-12 as a dry run with a temp hold dir: no hold, stale 25 h hold (ignored), hold present (dry logs only),
hold cleared mid-wait, hold never cleared (cap hit, patches anyway): all as intended.
Install on the NUC (root): `sudo install -m 755 -o root -g root /tmp/os_update.new.sh /usr/local/sbin/os_update.sh`
(the live copy before this change is `~/archive/2026-12-12/os_update.sh.live-before-P2-BAK-nightly-os-upgrade`).
