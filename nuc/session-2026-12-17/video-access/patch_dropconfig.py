"""2026-12-17 video access: PRIVATE_OK = drop.toml private people  UNION  emails jellyfin_sync.py lists in
/srv/jfsync/private.json (people with "LGBT videos" ticked in admin/people). Refreshed in place every 60 s, so every
module holding the same set object sees changes without a restart. A missing/garbled file adds nobody (fails closed)."""
import pathlib
p = pathlib.Path("dropconfig.py"); s = p.read_text()
assert "JFSYNC_PRIVATE" not in s
s += '''

# ---- 2026-12-17: private access also from admin/people "LGBT videos" (jellyfin_sync.py writes the list) ----------
import json as _json, os as _os, threading as _th, time as _time
JFSYNC_PRIVATE = pathlib.Path(_os.environ.get("JFSYNC_PRIVATE", "/srv/jfsync/private.json"))
_BASE_PRIVATE = frozenset(PRIVATE_OK)


def _extra_private() -> set:
    try:
        d = _json.loads(JFSYNC_PRIVATE.read_text())
        return {e.strip().lower() for e in d.get("emails", []) if isinstance(e, str) and "@" in e}
    except (OSError, ValueError, AttributeError):
        return set()


def refresh_private() -> None:
    """Rebuild PRIVATE_OK in place: drop.toml's list plus the synced list. Same set object, so imports stay valid."""
    want = set(_BASE_PRIVATE) | _extra_private()
    if want != PRIVATE_OK:
        PRIVATE_OK.clear(); PRIVATE_OK.update(want)
        log.info("dropconfig: private access list now %d people", len(want))


def _loop() -> None:
    while True:
        _time.sleep(60)
        try:
            refresh_private()
        except Exception:  # noqa: BLE001  a bad file never stops the loop
            pass


refresh_private()
_th.Thread(target=_loop, name="private-refresh", daemon=True).start()
'''
p.write_text(s); print("ok")
