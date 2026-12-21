"""T1066: wire capture.py into a COPY of intake/app.py (gatekeeper door + router)."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text()


def sub(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


# 1) /capture is not refused as cross-site: its identity is a Bearer key a web page cannot attach (no CORS for pages).
sub('''    if write and (request.headers.get("sec-fetch-site") or "").lower() == "cross-site":''',
    '''    capture_door = request.url.path == "/capture" and request.method in ("POST", "OPTIONS")   # T1066 (capture.py)
    if write and not capture_door and (request.headers.get("sec-fetch-site") or "").lower() == "cross-site":''')
# 2) the same size cap as the other upload doors
sub('''    if write and request.url.path in ("/intake", "/upload", "/share"):''',
    '''    if write and request.url.path in ("/intake", "/upload", "/share", "/capture"):''')
# 3) after the size check: the capture door needs Caddy's service key (so only Caddy reaches it) but no sign-in
#    level; capture.py checks the per-device key itself and ignores X-Auth-* (Caddy strips them anyway).
sub('''    level = (request.headers.get("x-auth-level") or "").strip().lower()
    token_door = write and request.url.path == "/intake" and bool(INTAKE_TOKEN)''',
    '''    if capture_door:
        if peer != "127.0.0.1" and not _same(request.headers.get("x-drop-key"), DROP_KEY):
            return JSONResponse({"error": "not allowed without the service key"}, status_code=403)
        return await call_next(request)
    level = (request.headers.get("x-auth-level") or "").strip().lower()
    token_door = write and request.url.path == "/intake" and bool(INTAKE_TOKEN)''')
# 4) the router
sub('''from magnet_handler import router as magnet_router  # noqa: E402

app.include_router(magnet_router)
''', '''from magnet_handler import router as magnet_router  # noqa: E402

app.include_router(magnet_router)

# T1066 (2026-11-28): "Save from anywhere": SingleFile / Windows Send to / iPhone Shortcut POST /capture with a
# per-device key; filed through share.process(), the same pipeline as a phone share. See capture.py.
from capture import router as capture_router  # noqa: E402

app.include_router(capture_router)
''')
p.write_text(s)
print("app patched")
