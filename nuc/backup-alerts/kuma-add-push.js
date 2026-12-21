// kuma-add-push.js - add one Uptime Kuma push monitor per backup job (P2-BAK-alert-backup-skipped-fails).
//
// Runs inside a ONE-OFF container of the same Kuma image, with Kuma itself STOPPED (the db is in WAL
// mode; writing while Kuma runs risks a lost write). Run from /app so @louislam/sqlite3 resolves:
//   docker run --rm -w /app -v nuc-homelab_uptime_kuma_data:/app/data -v ~/.kuma-push:/push:ro \
//     -v <this file>:/add.js:ro --entrypoint node <kuma image id> /add.js
// Why a db insert and not the UI/API: Kuma 1.23 has no REST API for monitors (only the signed-in
// socket.io UI), and the autopilot never signs in. The row is cloned from monitor 12 ("Power: Pi 5"),
// a push monitor Jason made in the UI on 2026-09-13, so every column has a value Kuma itself wrote.
// Tokens come from /push/<name> (made on the host with mode 600) and are never printed.
// Idempotent: a monitor whose name already exists is skipped. Each new monitor gets notification 1
// ("Telegram (Jason)", the only one, also the default).
// Undo: stop Kuma, restore ~/archive/<date>/kuma.db* from the backup taken just before, start Kuma.
const fs = require("fs");
const D = require("@louislam/sqlite3");
const db = new D.Database("/app/data/kuma.db");
const DAY26 = 26 * 3600, H3 = 3 * 3600;
const jobs = [
  ["kopia-nuc", DAY26, "nightly 01:30 NUC home snapshot to the NAS Kopia repo"],
  ["kopia-vault", DAY26, "nightly 02:15 vault SSD snapshot (exit 1 when /mnt/vault is not mounted)"],
  ["vault-mirror", DAY26, "nightly 03:00 vault mirror (exit 1 when /mnt/vault is not mounted)"],
  ["pi-backup-pull", DAY26, "nightly 01:00 Pi 5 backup pull"],
  ["sqlite-dump", DAY26, "nightly 23:40 sqlite dumps + integrity check"],
  ["drive-sync", H3, "hourly Google Drive copy (rclone)"],
  // Added 2026-12-04 13:30 autopilot: the PC's "ai-stack household backup" task (02:30 local). The PC cannot
  // reach Kuma (loopback-only on the NUC, status. subdomain is behind sign-in), so run-backup.cmd ssh's in and
  // calls ~/bin/jobrun.sh household-backup sh -c 'exit N' with files-backup.sh's exit code. No new port, no Caddy change.
  ["household-backup", DAY26, "nightly 02:30 PC household backup to /mnt/vault (run-backup.cmd, exit 1 when the vault is not mounted)"],
  // Added 2026-12-04 17:30 autopilot: root's nightly /usr/local/sbin/vault-backup. It pushes by itself (kuma_push in
  // the script, reads /home/user/.kuma-push/vault-backup) once Jason sudo-installs vault-backup.new; until then this
  // monitor gets no push and goes down after 26 h, which is true: no vault backup runs while /mnt/vault is unmounted.
  ["vault-backup", DAY26, "nightly root vault-backup (docker dumps to /mnt/vault, photos to NAS); down on any ERROR/WARNING/SKIPPING line"],
];
const run = (sql, p) => new Promise((ok, no) => db.run(sql, p, function (e) { e ? no(e) : ok(this); }));
const get = (sql, p) => new Promise((ok, no) => db.get(sql, p, (e, r) => (e ? no(e) : ok(r))));
(async () => {
  for (const [name, interval, what] of jobs) {
    const title = "Backup: " + name;
    if (await get("select id from monitor where name=?", [title])) { console.log("exists: " + title); continue; }
    const tok = fs.readFileSync("/push/" + name, "utf8").trim();
    if (!/^[A-Za-z0-9]{16,64}$/.test(tok)) throw new Error("bad token file for " + name);
    const r = await run(
      `insert into monitor (name, active, user_id, interval, type, weight, maxretries, ignore_tls, upside_down,
         maxredirects, accepted_statuscodes_json, retry_interval, push_token, method, expiry_notification,
         resend_interval, packet_size, description, invert_keyword, timeout, gamedig_given_port_only,
         kafka_producer_ssl, kafka_producer_allow_auto_topic_creation, grpc_enable_tls)
       select ?, 1, user_id, ?, 'push', weight, maxretries, ignore_tls, upside_down, maxredirects,
         accepted_statuscodes_json, retry_interval, ?, method, expiry_notification, resend_interval,
         packet_size, ?, invert_keyword, timeout, gamedig_given_port_only, kafka_producer_ssl,
         kafka_producer_allow_auto_topic_creation, grpc_enable_tls
       from monitor where id = 12`,
      [title, interval, tok, what + " - pushed by ~/bin/jobrun.sh (P2-BAK-alert-backup-skipped-fails)"]);
    await run("insert into monitor_notification (monitor_id, notification_id) values (?, 1)", [r.lastID]);
    console.log("added: " + title + " id " + r.lastID + " interval " + interval);
  }
  db.close();
})().catch((e) => { console.error("FAILED: " + e.message); process.exit(1); });
