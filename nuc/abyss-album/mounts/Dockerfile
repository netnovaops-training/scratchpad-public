# abyss-mounts (2026-11-24, Abyss step 3 "Find"): keeps the PC's SMB shares and the Pi's download folder mounted
# READ-ONLY on the host (/mnt/vault/abyss-mounts, bind rshared) so Abyss can index them (bind rslave + ro).
# Same pinned Alpine as the Abyss Dockerfile's novnc stage. cifs-utils = the kernel SMB mount (PC); rclone + fuse3 =
# the SFTP mount (Pi). Why a sidecar and not docker CIFS volumes: a docker volume that cannot mount (PC asleep)
# stops the whole container from starting; here a sleeping PC is just "not mounted" = "offline" in Find.
FROM alpine:3.22@sha256:49340b346798875b5592e5d420241f2f9cfba5f47e62ebb1446a1b34734e898f
RUN apk add --no-cache cifs-utils rclone fuse3 tini
COPY mounts.sh /usr/local/bin/mounts.sh
RUN chmod 0755 /usr/local/bin/mounts.sh
HEALTHCHECK --interval=60s --timeout=10s --start-period=30s --retries=3 CMD test -f /tmp/alive && find /tmp/alive -mmin -3 | grep -q .
ENTRYPOINT ["/sbin/tini", "--", "/usr/local/bin/mounts.sh"]
