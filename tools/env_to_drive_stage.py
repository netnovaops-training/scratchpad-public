"""Stage every env/secret file (same list as env_to_pass.py) on the NUC for the ENCRYPTED Drive upload.

Jason 2026-12-13: env files go to Proton Pass AND Google Drive. Drive only ever gets them through rclone crypt
(backups-to-drive.sh -> gdcrypt:env-files). Staging: NUC ~/export-staging/env-files/<machine>/<path> (umask 077,
folder 700). Values are never printed. Run on the PC: py -3.14 -I D:/scratchpad/tools/env_to_drive_stage.py
"""
import subprocess
import sys

sys.path.insert(0, r"D:\scratchpad\tools")
from env_to_pass import FILES, NUC, fetch  # noqa: E402

ok = bad = 0
for machine, paths in FILES.items():
    for p in paths:
        try:
            data = fetch(machine, p)
        except OSError:
            bad += 1
            continue
        rel = p.replace("\\", "/").replace(":", "").lstrip("~/")
        dest = f"export-staging/env-files/{machine}/{rel}"
        r = subprocess.run(NUC + [f'umask 077; mkdir -p "$(dirname "$HOME/{dest}")" && cat > "$HOME/{dest}"'],
                           input=data, capture_output=True)
        ok += r.returncode == 0
        bad += r.returncode != 0
print(f"staged {ok}, not staged {bad}")
