"""patch_api.py - route the 4b POSTs (notes, picture upload/remove) from todo_api.py to case_page.py."""
import pathlib

p = pathlib.Path("todo_api.py")
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep('''        # a browser form from another site cannot send JSON without a preflight; refuse anything cross-site anyway
''', '''        path0 = self.path.split("?")[0]
        if case_page and re.fullmatch(r"/api/case/\\d{1,6}/pic", path0):
            # P2-OPS-ticket-system-v2-parts-1-n 4b (2026-12-06): picture upload, raw image body, so it cannot pass the
            # JSON-only rule below. Same CSRF idea instead: same-origin only, and an image/* Content-Type, which a
            # cross-site page can only send with fetch() after a CORS preflight this server never answers.
            if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none") or \\
                    not (self.headers.get("Content-Type") or "").startswith("image/"):
                return self.send(403, '{"error":"cross-site or not an image"}')
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self.send(400, '{"error":"bad length"}')
            return self.send(*case_page.handle_upload(path0, n, self.rfile))
        # a browser form from another site cannot send JSON without a preflight; refuse anything cross-site anyway
''')

rep('''        elif path == "/api/add":''', '''        elif case_page and path.startswith("/api/case/"):
            # 4b: technician note + picture remove, owner-only (allowed() above), see case_page.handle_post
            self.send(*(case_page.handle_post(path, body) or (404, '{"error":"not found"}')))
        elif path == "/api/add":''')

p.write_bytes(s.encode("utf-8"))
print("patched todo_api.py")
