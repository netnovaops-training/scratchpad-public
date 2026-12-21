"""vault-guard.sh `up`: identify the vault by filesystem UUID, not by photos/ + immich/ folders
(2026-12-08, P1-BAK-vault-unmounted-after-reboot-20261203). Immich is retired (P3-SEC-api-keys-apps-gone-immich-
jellyfin); cleaning its folder off the disk would have made `up` refuse forever. The UUID is the one in /etc/fstab.
Writes nothing unless the anchor is found exactly once."""
import sys

p = sys.argv[1]
s = open(p).read()
old = '''    if [ ! -d "$MOUNT/photos" ] || [ ! -d "$MOUNT/immich" ]; then
        echo "  REFUSING TO START: $MOUNT is mounted but does not look like"
        echo "  the vault -- no photos/ or immich/ directory. Check what is"
        echo "  mounted there before going further."
        exit 1
    fi
'''
new = '''    # 2026-12-08: was "photos/ + immich/ exist"; Immich is retired, so check the filesystem UUID (/etc/fstab line).
    if [ "$(findmnt -n -o UUID "$MOUNT")" != "$VAULT_UUID" ]; then
        echo "  REFUSING TO START: $MOUNT is mounted but its UUID is not the"
        echo "  vault's ($VAULT_UUID). Check what is mounted there before going further."
        exit 1
    fi
'''
anchor = 'MOUNT="${VAULT_MOUNT:-/mnt/vault}"\n'
assert s.count(old) == 1 and s.count(anchor) == 1
s = s.replace(old, new).replace(anchor, anchor + 'VAULT_UUID="${VAULT_UUID:-45b66553-e976-4f9c-8bc9-8a1ea0d6f691}"\n')
with open(p, "r+") as f:
    f.seek(0); f.write(s); f.truncate()
print("patched")
