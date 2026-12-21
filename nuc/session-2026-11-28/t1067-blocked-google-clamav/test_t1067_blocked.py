#!/usr/bin/env python3
"""T1067 (2026-11-28): a link whose site refuses servers (probe 401/403/429/451) gets a "refused" row with
BLOCKED_WHY and "open" = the link, never "Try again later". Fakes: _public_url, link_probe.probe, _to_pdf,
_pdf_text, _file, _readable (no network). Checks: blocked + printer fails -> refused + open; blocked + printer
prints the "Access Denied" page -> refused + open, nothing filed; blocked but the printer gets the real page ->
filed (the wall was only for HEAD); NOT blocked + printer fails -> the old "could not be printed" error; the
no-JS page shows an Open-the-page link and escapes it; a javascript: "open" never becomes a link.
Run: docker run --rm --network none -e GOTENBERG_URL=http://x --entrypoint python IMAGE test_t1067_blocked.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import link_probe  # noqa: E402
import share  # noqa: E402

FAILS = []
state = {"status": 403, "pdf": "fail", "text": "", "filed": 0}


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


async def fake_probe(url):
    return {"url": url, "status": state["status"], "content_type": "text/html", "length": None,
            "filename": None, "hops": []}


async def fake_pdf(url, text, title):
    if state["pdf"] == "fail":
        raise share.httpx.HTTPStatusError("fake 502", request=share.httpx.Request("POST", "http://x"),
                                          response=share.httpx.Response(502))
    return b"%PDF-1.4 fake", "page.pdf"


async def fake_file(path, name, email, hint=None, shelf=None, details=None):
    state["filed"] += 1
    return {"name": name, "status": "filed", "kind": "document", "dest": "paperless"}


async def no_readable(*a, **k):
    return None


share._public_url = lambda u: u.strip() or None
link_probe.probe = fake_probe
share._to_pdf = fake_pdf
share._pdf_text = lambda pdf: state["text"]
share._file = fake_file
share._readable = no_readable
app = FastAPI()
app.include_router(share.router)
c = TestClient(app)
H = {"X-Auth-Email": "test@example.invalid", "Accept": "application/json"}
URL = "https://www.afpc.af.mil/Portals/70/documents/FITNESS/Tab%204.%20The%20Warfighter"

r = c.post("/share", data={"url": URL}, headers=H).json()
check("blocked + printer fails -> refused", r[0]["status"] == "refused")
check("blocked row says what works", "blocks servers" in r[0]["why"] and "Try again later" not in r[0]["why"])
check("blocked row carries the link to open", r[0].get("open") == URL)
check("refused is not kept as a failure", not any(x.get("status") == "kept" for x in r))

state.update(pdf="ok", text="accessdeniedyoudon'thavepermissiontoaccess", filed=0)
r = c.post("/share", data={"url": URL}, headers=H).json()
check("blocked + printed refusal page -> refused, not filed", r[0]["status"] == "refused" and state["filed"] == 0
      and r[0].get("open") == URL)

state.update(pdf="ok", text="a long real article " * 50, filed=0)
r = c.post("/share", data={"url": URL}, headers=H).json()
check("blocked HEAD but the printer got the real page -> filed", r[0]["status"] == "filed" and state["filed"] == 1)

state.update(status=200, pdf="fail")
r = c.post("/share", data={"url": "https://example.com/a"}, headers=H).json()
check("not blocked + printer fails -> old error kept", r[0]["status"] == "error"
      and "could not be printed" in r[0]["why"] and "open" not in r[0])

page = share._page([{"name": "x", "status": "refused", "why": share.BLOCKED_WHY, "open": "https://a.example/?q=<b>&x='"}])
check("no-JS page shows Open the page, escaped", "Open the page" in page and "<b>&x" not in page
      and "rel='noopener noreferrer'" in page)
check("javascript: open never becomes a link", share._open_link({"open": "javascript:alert(1)"}) == "")


# --- part 2: Google Images links (Jason 2026-11-28: "was hoping to save the image exactly")
state.update(status=200, pdf="ok", text="a long real article " * 50, filed=0)
r = c.post("/share", data={"url": "https://share.google/T9uzDo6n4jVEQOX5F"}, headers=H).json()
check("share.google -> refused with the Share image tip, nothing filed", r[0]["status"] == "refused"
      and "Share image" in r[0]["why"] and state["filed"] == 0)
r = c.post("/share", data={"url": "https://www.google.com/search?q=men&udm=2"}, headers=H).json()
check("google.com/search -> refused, nothing filed", r[0]["status"] == "refused" and state["filed"] == 0)
check("imgres -> the picture link", share._imgres_target(
      "https://www.google.co.uk/imgres?imgurl=https%3A%2F%2Fpics.example%2Fa.jpg&tbnid=x") == "https://pics.example/a.jpg")
check("imgres with a non-http picture -> None", share._imgres_target("https://www.google.com/imgres?imgurl=file:///etc/passwd") is None)
check("not Google: google.evil.example is not Google", not share._google_page("https://google.evil.example/search?q=x"))
check("normal sites untouched", not share._google_page("https://example.com/search?q=x"))

print(f"{len(FAILS)} failed" if FAILS else "ALL PASS")
sys.exit(1 if FAILS else 0)
