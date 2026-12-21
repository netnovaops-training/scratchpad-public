"""files-backup.sh: drop the stale LUKS wording (2026-12-08, P1-BAK-vault-unmounted-after-reboot-20261203).
The vault has been plain ext4 since Jason's 10-31 / 12-01 choice; the NOT-MOUNTED message still said
`cryptsetup open`, which fails on that disk. Text only: the mount check and ALLOW_UNENCRYPTED logic are unchanged.
Writes nothing unless every anchor is found exactly once."""
import sys

p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
EDITS = [
    ("# Back everyone's files up to the encrypted external SSD on the NUC.\n",
     "# Back everyone's files up to the external SSD on the NUC (/mnt/vault, plain ext4 since 2026-12-01).\n"),
    ("# /mnt/vault is a LUKS-encrypted partition on the external drive, and it is\n"
     "# NOT in /etc/crypttab or /etc/fstab -- checked, there is nothing there. So\n"
     "# after any reboot it is locked, and /mnt/vault is just an empty directory\n"
     "# on the NUC's own root disk.\n",
     "# /mnt/vault is the external USB drive, mounted from /etc/fstab with nofail. If the\n"
     "# drive is late or missing at boot (2026-12-03: it attached 23 min late), the mount\n"
     "# is skipped and /mnt/vault is just an empty directory on the NUC's own root disk.\n"
     "# (It was LUKS-encrypted until Jason chose a plain drive; see ALLOW_UNENCRYPTED.)\n"),
    ("# So: findmnt confirms /mnt/vault is a real mount point, and the device\n"
     "# behind it is a dm-crypt mapping. Both, before a single byte moves. If\n",
     "# So: findmnt confirms /mnt/vault is a real mount point (and, unless\n"
     "# ALLOW_UNENCRYPTED=1, a dm-crypt mapping) before a single byte moves. If\n"),
    ('# --- 1. Is the encrypted drive actually there? ------------------------------\n'
     'say "checking the vault is mounted and encrypted..."\n',
     '# --- 1. Is the drive actually mounted? --------------------------------------\n'
     'say "checking the vault is mounted..."\n'),
    ('    NOT-MOUNTED) fail "$VAULT is not mounted on the NUC. The drive is locked -- unlock it first:\n'
     '    ssh $NUC\n'
     '    sudo cryptsetup open /dev/sda1 vault && sudo mount /dev/mapper/vault $VAULT\n'
     '  Nothing was copied. Writing to a locked vault would have put everything on\n'
     '  the NUC\'s unencrypted internal disk and reported success." ;;\n',
     '    NOT-MOUNTED) fail "$VAULT is not mounted on the NUC (drive late or missing at boot). Mount it first:\n'
     '    ssh $NUC\n'
     '    sudo mount $VAULT && findmnt $VAULT\n'
     '  Nothing was copied. Writing to an unmounted vault would have put everything on\n'
     '  the NUC\'s internal disk and reported success." ;;\n'),
    ('say "vault verified: encrypted and mounted"\n', 'say "vault verified: mounted"\n'),
    ('write_manifest true "Backed up to the encrypted external drive."\n',
     'write_manifest true "Backed up to the external drive on the NUC."\n'),
]
for old, new in EDITS:
    assert s.count(old) == 1, old[:60]
for old, new in EDITS:
    s = s.replace(old, new)
open(p, "w", encoding="utf-8", newline="").write(s)
print("patched", len(EDITS))
