"""patch_ticket_picture.py - team MCP tool ticket_picture (2026-12-09, afk run b, idea 3).

Jason 12-09: "Can we have the pc follow along or the nuc or the pi or you when doing tickets. Send the image through
the mcp. Or some method ... upload it to the ticket." ticket_pic.py (stdin) already does the storing; this gives any
Claude that has the team MCP (phone, cloud, Pi) the same door: image as base64 (png/jpeg/webp/gif, <= 8 MB decoded)
+ a caption (+ optional page url). It runs ~/nuc-homelab/bin/ticket_pic.py with argv (no shell), so the checks,
the 60-per-ticket cap and the sha256 file name are the same as Jason's own uploads.
Run on the NUC: python3 patch_ticket_picture.py (backups server.py/.new.py .bak-picture-20261209).
"""
import pathlib
import shutil

D = pathlib.Path.home() / "team-mcp"

FUNC = '''

TP_MAX = 8 * 1024 * 1024
TICKET_PIC = HOME / "nuc-homelab" / "bin" / "ticket_pic.py"


def ticket_picture(name, image_b64, caption, url=""):
    """12-09: put one picture on a ticket (WRITES): name (ticket name or number), image_b64 (png/jpeg/webp/gif,
    base64, <= 8 MB decoded), caption (what it shows), url (the page, optional). Same store and checks as Jason's
    uploads (ticket_pic.py -> case_page.save_pic). Returns the stored file name or the refusal."""
    import base64
    import binascii
    name = str(name or "").strip().removesuffix(".md")
    if not (TICKET_NAME.match(name) or re.fullmatch(r"\\d{1,6}", name)):
        raise ValueError(f"{name!r} is not a ticket name or number")
    try:
        data = base64.b64decode(str(image_b64 or ""), validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("image_b64 is not valid base64") from None
    if not data or len(data) > TP_MAX:
        raise ValueError("picture must be 1 byte .. 8 MB")
    cap = _tw_text(caption, "caption")[:300]
    u = _tw_text(url, "url", need=False)[:300]
    if u and not re.fullmatch(r"https?://\\S+", u):
        raise ValueError("url must start with http:// or https://")
    argv = [sys.executable, str(TICKET_PIC), name, cap, "--by", "mcp"] + (["--url", u] if u else [])
    try:
        r = subprocess.run(argv, input=data, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        log({"tool": "ticket_picture", "ticket": name, "rc": "timeout"})
        return "FAILED: ticket_pic.py took over 60 s; check the ticket's Pictures tab before retrying."
    log({"tool": "ticket_picture", "ticket": name, "rc": r.returncode, "bytes": len(data)})
    out = (r.stdout + r.stderr).decode(errors="replace").strip()[-500:]
    return f"{'ok' if r.returncode == 0 else 'FAILED rc ' + str(r.returncode)}: {out or '(no output)'}"
'''

ENTRY = '''    "ticket_picture": (ticket_picture, "Put one picture of a change on a ticket (WRITES): name (ticket name or "
                       "number), image_b64 (png/jpeg/webp/gif as base64, <= 8 MB), caption (what it shows), url "
                       "(optional page). Shown in order under While working on the ticket and in its PDF. Use after "
                       "each step that changes something you can see; never a sign-in page.",
                       {"name": {"type": "string"}, "image_b64": {"type": "string"}, "caption": {"type": "string"},
                        "url": {"type": "string"}}, ["name", "image_b64", "caption"]),
'''

for fn in ("server.py", "server.new.py"):
    p = D / fn
    shutil.copy2(p, p.with_name(fn + ".bak-picture-20261209"))
    s = p.read_text()
    a = "\nTOOLS = {\n"
    assert s.count(a) == 1 and "def ticket_picture" not in s, fn
    s = s.replace(a, FUNC + "\n" + a, 1)
    b = '    "run_code": (run_code,'
    assert s.count(b) == 1, fn
    s = s.replace(b, ENTRY + b, 1)
    p.write_text(s)
    print("patched", fn)
