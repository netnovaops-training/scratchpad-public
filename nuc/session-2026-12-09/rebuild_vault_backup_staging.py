"""Rebuild the Kuma-alert version of vault-backup on top of the CURRENT installed script (2026-12-10).
~/staging-vault-backup.new (12-04) is stale: the installed /usr/local/sbin/vault-backup gained the 30-day photo keep
and the MariaDB password-file fix on 12-09, so installing the old staging copy would undo both. This takes the four
Kuma pieces from the 12-04 staging copy and puts them into the installed text at the same anchors.
Writes ~/staging-vault-backup.20261210 (server-owned; Jason installs it with one sudo line). Changes nothing live."""
import pathlib, subprocess

H = pathlib.Path.home()
old = (H / "staging-vault-backup.new").read_text()
live = pathlib.Path("/usr/local/sbin/vault-backup").read_text()
NL = chr(10)


def between(s, start, end):
    i = s.index(start); j = s.index(end, i)
    return s[i:j]


kuma_block = between(old, "# --- report the result to Uptime Kuma", "# --- refuse to run if the drive is not there")
logstart = between(old, "# Where this run starts in backup.log", 'say "=== backup starting ==="')
tail_i = old.index("# Count this run's problem lines")
tail = old[tail_i:old.index("fi" + NL, old.index('kuma_push down "$problems', tail_i)) + 3]


def ins(s, anchor, text, before=True):
    assert s.count(anchor) == 1, anchor
    return s.replace(anchor, text + anchor if before else anchor + text)


new = live
new = ins(new, "# --- refuse to run if the drive is not there", kuma_block)
new = ins(new, '    logger -t vault-backup "vault not mounted; nightly backup skipped"' + NL,
          '    kuma_push down "vault not mounted"' + NL, before=False)
new = ins(new, 'say "=== backup starting ==="', logstart)
end = 'say "=== backup finished: $used ==="' + NL
assert new.endswith(end) or new.rstrip(NL).endswith(end.rstrip(NL)), "unexpected file end"
new = new.rstrip(NL) + NL + NL + tail
out = H / "staging-vault-backup.20261210"
out.write_text(new); out.chmod(0o755)
print("bash -n:", subprocess.run(["bash", "-n", str(out)]).returncode)
print("kuma_push calls:", new.count("kuma_push "), "| keeps PHOTO_KEEP_DAYS:", "PHOTO_KEEP_DAYS=30" in new,
      "| keeps password-file fix:", "MARIADB_ROOT_PASSWORD_FILE" in new)
