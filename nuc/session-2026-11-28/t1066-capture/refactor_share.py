"""T1066 (2026-11-28): split share.share() into share.process() (the pipeline) + the /share door, so /capture
(capture.py) files things through EXACTLY the same steps as a phone share. Run on a COPY of intake/share.py."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text()

head = '''@router.post("/share")
async def share(request: Request, x_auth_email: str | None = Header(default=None)):
    from app import safe_name  # late import: app imports this module
    email = (x_auth_email or "").strip().lower()
    if not email:
        return HTMLResponse(_page([{"name": "-", "status": "error", "why": "no identity from the gate"}]), 401)
    form = await request.form()
    title, text, url = (str(form.get(k) or "") for k in ("title", "text", "url"))
    files = [f for f in form.getlist("files") if getattr(f, "filename", None)]
'''
start_body = "    results: list[dict] = []\n"
tail = '''    if request.headers.get("accept", "").startswith("application/json"):
        return JSONResponse(results)
    return HTMLResponse(_page(results))'''
assert s.count(head) == 1 and s.count(tail) == 1
i = s.index(head)
j = s.index(start_body, i)
k = s.index(tail, j)
body = s[j:k]
assert not any("request" in ln.split("#")[0] for ln in body.splitlines()), "pipeline body still uses request"

new = ('''async def process(email: str, title: str, text: str, url: str, files: list) -> list[dict]:
    """The share pipeline, door-independent (T1066, 2026-11-28; was the body of share()). files = uploaded file
    objects (.filename + async .read). Returns the result rows. /share (phone share sheet, sign-in) and /capture
    (capture.py: SingleFile, Windows Send to, iPhone Shortcut, per-device key) both call this, so a capture is
    filed by exactly the same steps as a phone share: virus check, classify, place, keep failures in .failed."""
    from app import safe_name  # late import: app imports this module
''' + body + '''    return results


@router.post("/share")
async def share(request: Request, x_auth_email: str | None = Header(default=None)):
    email = (x_auth_email or "").strip().lower()
    if not email:
        return HTMLResponse(_page([{"name": "-", "status": "error", "why": "no identity from the gate"}]), 401)
    form = await request.form()
    title, text, url = (str(form.get(k) or "") for k in ("title", "text", "url"))
    files = [f for f in form.getlist("files") if getattr(f, "filename", None)]
    results = await process(email, title, text, url, files)
''' + tail)
s = s[:i] + new + s[k + len(tail):]
p.write_text(s)
print("refactored")
