#!/usr/bin/env python3
"""keyring_patch.py - Novashare keyring for Abyss albums (2026-11-24), for ~/sandbox/horizon/SWAP-PATCH.sh.

    python3 keyring_patch.py INTAKE_COPY_DIR

Copies abyss_keyring.py and abyss_keyring_js.py (from this file's folder) into the copy and adds the keyring router to the END of
its app.py. Needs the Step 1 device registry (devices.py) already there. Nothing else in app.py changes. Running it
twice changes nothing the second time.
"""
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
FILES = ("abyss_keyring.py", "abyss_keyring_js.py")
MARK = "# Abyss albums keyring (2026-11-24)"
BLOCK = f"""

{MARK}: /keyring, the page Abyss /album/ asks to wrap/unwrap album keys (abyss_keyring.py). New routes only.
from abyss_keyring import router as keyring_router  # noqa: E402

app.include_router(keyring_router)
"""


def main(dst: pathlib.Path) -> None:
    app = dst / "app.py"
    text = app.read_text(encoding="utf-8")
    if "include_router(devices_router)" not in text:
        raise SystemExit("app.py has no devices router (Novashare E2E step 1): not patched")
    for f in FILES:
        shutil.copyfile(HERE / f, dst / f)
    if MARK not in text:
        app.write_text(text.rstrip("\n") + BLOCK, encoding="utf-8", newline="\n")
    print("patched:", ", ".join(FILES), "+ app.py router")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
