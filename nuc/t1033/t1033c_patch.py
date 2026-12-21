#!/usr/bin/env python3
"""t1033c_patch.py (T1033 part B5, 2026-11-27 autopilot): Abyss uploads tell a dropped client from a full disk.

Usage: python3 t1033c_patch.py <abyss folder>   (patches app.py, album.py, test_abyss.py, test_album.py there;
idempotent; refuses and writes nothing when an anchor is missing)
Before: both upload loops (app.py create -> POST /api/items, album.py item upload -> POST /api/album/<id>/items)
caught every Exception as 400 "The upload stopped part way" and logged nothing. A full disk (ENOSPC/EDQUOT) or a
disk I/O error looked exactly like the phone dropping off, so nobody would ever learn the NUC disk was full.
After: one helper app.upload_failed(e, where):
  - starlette ClientDisconnect -> 400 (same words as before; no log line, it is normal on phones)
  - OSError ENOSPC / EDQUOT   -> 507 "out of space" + log line + one alert line (the /home card / healthz see it)
  - any other OSError          -> 503 + Retry-After 60 + log line
  - anything else              -> 400 as before, but now with a log line naming the exception type
Log lines name only the route kind and the exception type/errno: never file names, ids beyond 6 chars, or bodies.
OUTCOME: see the T1033 Review line in TODO-ALL.md for the sandbox run result.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

HELPER = '''def err(code: int, msg: str, **extra) -> JSONResponse:
    return JSONResponse({"error": msg, **extra}, status_code=code)


# T1033 B5 (2026-11-27 autopilot): before, both upload loops answered EVERY failure with 400 "stopped part way" and
# logged nothing, so a full NUC disk looked like a phone dropping off. Now a disconnect stays a quiet 400, a full
# disk is a logged 507 + alert line, any other disk error a logged 503 (retry later). Checked by the T1033 B5 checks
# in test_abyss.py (ENOSPC on the write -> 507 and the half-written item is dropped) and test_album.py.
UPLOAD_NO_SPACE = (errno.ENOSPC, errno.EDQUOT)


def upload_failed(e: BaseException, where: str) -> JSONResponse:
    """The answer for an upload body that could not be saved. `where` is "item" or "album" (log text only).

    The caller has already removed its partial file. Logs the exception type and errno only, never paths or bodies."""
    if isinstance(e, ClientDisconnect):
        return err(400, "The upload stopped part way. Try again.")
    if isinstance(e, OSError):
        print("abyss upload %s disk error: %s errno=%s" % (where, type(e).__name__, e.errno), flush=True)
        if e.errno in UPLOAD_NO_SPACE:
            write_alert("abyss upload refused (%s): the disk is full\\n" % where)
            return err(507, "Abyss is out of space right now. Try again later.")
        r = err(503, "Abyss could not save the upload. Try again in a minute.")
        r.headers["Retry-After"] = "60"
        return r
    print("abyss upload %s failed: %s" % (where, type(e).__name__), flush=True)
    return err(400, "The upload stopped part way. Try again.")
'''

STEPS = [
    ("app.py", "import contextlib\n", "import contextlib\nimport errno\n", "import errno\n"),
    ("app.py",
     "from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse\n",
     "from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse\n"
     "from starlette.requests import ClientDisconnect\n",
     "from starlette.requests import ClientDisconnect\n"),
    ("app.py",
     'def err(code: int, msg: str, **extra) -> JSONResponse:\n'
     '    return JSONResponse({"error": msg, **extra}, status_code=code)\n',
     HELPER, "def upload_failed("),
    ("app.py",
     '''    except Exception:
        drop_item(oid)
        return err(400, "The upload stopped part way. Try again.")
''',
     '''    except Exception as e:                                  # T1033 B5: disconnect 400, disk full 507, disk 503
        drop_item(oid)
        return upload_failed(e, "item")
''', 'return upload_failed(e, "item")'),
    ("album.py",
     '''    except Exception:
        with contextlib.suppress(OSError):
            os.remove(part)
        return _err(400, "The upload stopped part way. Try again.")
''',
     '''    except Exception as e:                            # T1033 B5: disconnect 400, disk full 507, disk 503
        with contextlib.suppress(OSError):
            os.remove(part)
        return core.upload_failed(e, "album")
''', 'core.upload_failed(e, "album")'),
    ("test_abyss.py",
     "    # --- T1033 B6 (2026-11-27 autopilot): the sweep takes _lock per item and re-reads the meta inside it.\n",
     '''    # --- T1033 B5 (2026-11-27 autopilot): a full disk is 507 + log, not the "stopped part way" 400.
    # Same check on the OLD app.py: 400 (FAIL). The fake writer raises ENOSPC on the first write.
    import errno as _errno
    _real_fdopen = os.fdopen

    class _FullDisk:
        def __init__(self, f):
            self.f = f

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.f.close()

        def write(self, b):
            raise OSError(_errno.ENOSPC, "No space left on device")
    _before = set(os.listdir(DATA))
    os.fdopen = lambda fd, *a, **k: _FullDisk(_real_fdopen(fd, *a, **k))
    try:
        _rb5 = create(c, encrypt()[1])
    finally:
        os.fdopen = _real_fdopen
    check("T1033 B5: disk full on upload -> 507", _rb5.status_code == 507, "%s %s" % (_rb5.status_code, _rb5.text))
    check("T1033 B5: the half-written item is dropped", set(os.listdir(DATA)) == _before)
    from starlette.requests import ClientDisconnect as _CD
    check("T1033 B5: client disconnect -> 400 (unchanged words)",
          abyss.upload_failed(_CD(), "item").status_code == 400)
    _r503 = abyss.upload_failed(OSError(_errno.EIO, "I/O error"), "item")
    check("T1033 B5: other disk error -> 503 + Retry-After",
          _r503.status_code == 503 and _r503.headers.get("retry-after") == "60")
    check("T1033 B5: anything else -> 400", abyss.upload_failed(ValueError("x"), "item").status_code == 400)

    # --- T1033 B6 (2026-11-27 autopilot): the sweep takes _lock per item and re-reads the meta inside it.
''', "T1033 B5: disk full on upload -> 507"),
    ("test_album.py",
     "    r0, aid0, _, _ = new_album(c)\n",
     '''    r0, aid0, _, _ = new_album(c)
    # T1033 B5 (2026-11-27 autopilot): ENOSPC while saving an album item -> 507 and no .part file left behind.
    import errno as _errno
    _real_fdopen = os.fdopen

    class _FullDisk:
        def __init__(self, f):
            self.f = f

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.f.close()

        def write(self, b):
            raise OSError(_errno.ENOSPC, "No space left on device")
    _k0 = r0.json() if r0.status_code == 200 else {}
    os.fdopen = lambda fd, *a, **k: _FullDisk(_real_fdopen(fd, *a, **k))
    try:
        _rf, _ = add_item(c, aid0, os.urandom(32), b"full-disk-test", b"image/png", "image")
    finally:
        os.fdopen = _real_fdopen
    check("T1033 B5: album item upload on a full disk -> 507", _rf.status_code == 507, "%s %s" % (_rf.status_code, _rf.text))
    _parts = [n for d, _, fs in os.walk(abyss.DATA) for n in fs if ".part-" in n]
    check("T1033 B5: no .part file left after the 507", not _parts, str(_parts))
''', "T1033 B5: album item upload on a full disk -> 507"),
]

texts = {}
for fname, old, new, marker in STEPS:
    t = texts.setdefault(fname, (root / fname).read_text())
    if marker in t:
        continue
    if t.count(old) != 1:
        sys.exit("anchor missing or not unique in %s: %r" % (fname, old[:60]))
    texts[fname] = t.replace(old, new)
for fname, t in texts.items():
    if t != (root / fname).read_text():
        (root / fname).write_text(t)
        print("patched", fname)
print("ok")
