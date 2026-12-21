"""test_share_links.py - part 4/5 (2026-12-08) share-link checks. Run on the NUC from ~/learning-src:
    python3 test_share_links.py [TICKET_NO]
A. Unit, on a temp store/dir (never the real one): create -> find ok; wrong / malformed token none; revoke -> gone and
   file trashed; expired -> gone; clean() trashes ended files; hash-only store (token not in the json).
B. Live through loopback: owner POST share on ticket N -> public 127.0.0.1:8789 /ticket-pdf/<token> gives a PDF with no
   "Your notes" / "Asked Hermes"; /shares lists it; unshare -> 410; junk token 404; POST to public 405; no owner 303/403.
   The live link it makes is stopped at the end. Owner header from todo_api.ADMIN (never printed). Token never printed.
OUTCOME 2026-12-08: see README.md next to this file."""
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

FAILS = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


# ---------------------------------------------------------------- A. unit (temp store)
tmp = pathlib.Path(tempfile.mkdtemp(prefix="share-test-"))
os.environ["SHARE_STORE"], os.environ["SHARE_DIR"] = str(tmp / "s.json"), str(tmp / "files")
import share_links as sl  # noqa: E402  (env first)

r = sl.create(5, b"%PDF-1.4 test")
tok = r["url"].rsplit("/", 1)[1]
st, f, tid = sl.find(tok)
check("create -> find ok", st == "ok" and tid == 5 and f.read_bytes().startswith(b"%PDF"))
check("store holds hash only", tok not in (tmp / "s.json").read_text())
check("file is 0600", oct(f.stat().st_mode & 0o777) == "0o600")
check("wrong token -> none", sl.find(tok[:-1] + ("A" if tok[-1] != "A" else "B"))[0] == "none")
check("malformed token -> none", sl.find("../../etc/passwd")[0] == "none" and sl.find("")[0] == "none")
check("active lists it", [a["id"] for a in sl.active(5)] == [r["id"]])
check("revoke other ticket refused", not sl.revoke(6, r["id"]))
check("revoke bad id refused", not sl.revoke(5, "zz"))
check("revoke -> gone", sl.revoke(5, r["id"]) and sl.find(tok)[0] == "gone" and not f.exists())
check("active empty after revoke", sl.active(5) == [])
r2 = sl.create(7, b"%PDF-1.4 two")
tok2 = r2["url"].rsplit("/", 1)[1]
d = json.loads((tmp / "s.json").read_text())
h2 = next(h for h in d if h.startswith(r2["id"]))
d[h2]["expires"] = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=1)).isoformat(timespec="seconds")
(tmp / "s.json").write_text(json.dumps(d))
check("expired -> gone", sl.find(tok2)[0] == "gone")
check("clean trashes ended file", sl.clean() == 1 and not (tmp / "files" / f"{h2}.pdf").exists())
try:
    sl.create(1, b"<html>")
    check("non-PDF refused", False)
except ValueError:
    check("non-PDF refused", True)

# ---------------------------------------------------------------- B. live round trip
del os.environ["SHARE_STORE"], os.environ["SHARE_DIR"]
import importlib  # noqa: E402
importlib.reload(sl)
import todo_api  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 1169
OWNER = {"X-Auth-Email": todo_api.ADMIN}
APP, PUB = "http://127.0.0.1:8788", "http://127.0.0.1:8789"


def req(url, method="GET", body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    h = dict(headers or {})
    if data is not None:
        h["Content-Type"] = "application/json"
    rq = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(rq, timeout=180) as resp:
            return resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


urllib.request.install_opener(urllib.request.build_opener(NoRedirect))

code, body, _ = req(f"{APP}/api/ticket/{N}/share", "POST", {}, OWNER)
check(f"owner share ticket {N} -> 200", code == 200)
if code == 200:
    out = json.loads(body)
    token = out["url"].rsplit("/", 1)[1]
    check("url is the public site", out["url"].startswith("https://example.com/ticket-pdf/"))
    code, pdf, hd = req(f"{PUB}/ticket-pdf/{token}")
    check("public open -> 200 PDF", code == 200 and pdf.startswith(b"%PDF"))
    check("public headers noindex/nosniff/no-store", hd.get("X-Robots-Tag", "").startswith("noindex")
          and hd.get("X-Content-Type-Options") == "nosniff" and hd.get("Cache-Control") == "no-store")
    p = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    p.write(pdf)
    p.close()
    try:   # the NUC has no pdftotext (12-08): fall back to the share-mode markdown the PDF is made from
        txt = subprocess.run(["pdftotext", p.name, "-"], capture_output=True, text=True).stdout
        how = "PDF text"
    except FileNotFoundError:
        import case_page
        import closed_pdf
        txt, how = str(closed_pdf.markdown(case_page.case(N), share=True)[0]), "share markdown"
    os.unlink(p.name)
    check(f"shared copy has text ({how})", len(txt) > 50)
    check(f"shared copy: no 'Your notes', no 'Asked Hermes' ({how})",
          "Your notes" not in txt and "Asked Hermes" not in txt)
    code, body, _ = req(f"{APP}/api/ticket/{N}/shares", headers=OWNER)
    ids = [a["id"] for a in json.loads(body)] if code == 200 else []
    check("/shares lists it, no token in it", out["id"] in ids and token not in body.decode())
    code, _, _ = req(f"{PUB}/ticket-pdf/{token}", "HEAD")
    check("HEAD -> 200", code == 200)
    code, _, _ = req(f"{PUB}/ticket-pdf/{token}", "POST", {})
    check("POST to public -> 405", code == 405)
    code, _, _ = req(f"{APP}/api/ticket/{N}/unshare", "POST", {"id": out["id"]}, OWNER)
    check("unshare -> 200", code == 200)
    code, _, _ = req(f"{PUB}/ticket-pdf/{token}")
    check("after unshare -> 410", code == 410)
    code, _, _ = req(f"{APP}/api/ticket/{N}/unshare", "POST", {"id": out["id"]}, OWNER)
    check("unshare again -> 404", code == 404)
code, _, _ = req(f"{PUB}/ticket-pdf/" + "A" * 32)
check("unknown token -> 404", code == 404)
code, _, _ = req(f"{PUB}/ticket-pdf/../../etc/passwd")
check("traversal token -> 404", code == 404)
code, _, _ = req(f"{APP}/api/ticket/{N}/share", "POST", {})
check("no owner -> refused", code in (303, 401, 403))
code, _, _ = req(f"{APP}/api/ticket/{N}/share", "POST", {}, {**OWNER, "Sec-Fetch-Site": "cross-site"})
check("cross-site -> refused", code in (403, 400))

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED: {FAILS}")
sys.exit(1 if FAILS else 0)
