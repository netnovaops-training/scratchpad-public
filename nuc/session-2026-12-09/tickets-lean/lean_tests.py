# 12-09 lean build (P2-UI-tickets-lean-optimize): the /lean/ copy beside live. Files, its API mapping, and refusals.
for path, ctype in (("/lean/", "text/html"), ("/lean/app.js", "javascript"), ("/lean/data.js", "javascript"),
                    ("/lean/img/g-sky-1.webp", "image/webp"), ("/lean/fonts/archivo-normal-latin.woff2", "font/woff2")):
    st, hd, b = req(path, headers=OWNER)
    check(st == 200 and ctype in (hd.get("Content-Type") or ""), f"lean {path} -> {st} {hd.get('Content-Type')}")
st, hd, b = req("/lean/api/progress", headers=OWNER)
check(st == 200 and isinstance(json.loads(b or b"null"), dict), f"lean api/progress -> {st}")
for bad in ("/lean/print.js", "/lean/img/x.webp", "/lean/img/1.jpg", "/lean/fonts/../app.js", "/lean/../todo_api.py",
            "/lean/build_preview.py", "/lean/fonts/A.woff2"):
    st, hd, b = req(bad, headers=OWNER)
    check(st in (403, 404), f"lean {bad} must be refused, got {st}")
st, hd, b = req("/lean/", headers={})
check(st in (401, 403), f"no owner: GET /lean/ -> {st}")
