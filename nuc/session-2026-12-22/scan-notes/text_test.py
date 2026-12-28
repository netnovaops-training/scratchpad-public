"""text_test.py (12-22): text-only notes from the phone. Offline: odd input, privacy, second look rules, no picture left, PDFs."""
import json, sys, tempfile, time, types
from pathlib import Path
import notes as N, rebuild
N.DIR = Path(tempfile.mkdtemp()); bad = 0
sys.modules["__main__"].NAMES = {"j@x": "Jason", "m@x": "Mom"}
def ok(n, v):
    global bad
    bad += not v; print("ok  " if v else "FAIL", n)
class H:
    def __init__(s, path="", body=b""): s.path, s.headers, s.out = path, {"Content-Length": str(len(body))}, None; import io; s.rfile = io.BytesIO(body)
    def send(s, c, b, *a, **k): s.out = (c, b)
    def writable(s): return True
L = lambda t, y, good=True, o="": {"t": t, "o": o, "x": 50, "y": y, "w": 500, "h": 30, "ok": good}   # noqa: E731
P = {"w": 1700, "h": 2200, "md": "# Job Fair\n\nCall (702) 555-0l48 [unclear]\n\nRoom S12 [unclear]\n\nSee www.fair.org", "lines": [L("Job Fair", 50), L("Call (702) 555-0l48", 120, False, "Call 555-0130"), L("Room S12", 190, False, "Room 512"), L("See www.fair.org", 260)]}
h = H(); N.post(h, "/api/notes/text", {"pages": [P], "qr": ["https://fair.org/x", 7]}, "j@x"); i = h.out[1]["id"]; d = N.DIR / "jason" / i
ok("saved as done, no picture", h.out[0] == 200 and not list(d.glob("*.jpg"))); f = N._full(*N._one("jason", i)); ok("title, link and .md kept", f["title"] == "Job Fair" and f["links"] and f["doc"].startswith("# Job Fair")); ok("mom can't see it", N._one("mom", i) == (None, None))
J = b"\xff\xd8\xff" + b"0" * 50
for ln in (1, 2): h = H(f"/api/notes/cutout?id={i}&page=1&line={ln}", J); N.put(h, "/api/notes/cutout", "j@x"); ok(f"cut-out {ln} taken", h.out[0] == 200)
h = H(f"/api/notes/cutout?id={i}&page=1&line=1", J); N.put(h, "/api/notes/cutout", "m@x"); ok("someone else's note is refused", h.out[0] == 400)
h = H(f"/api/notes/cutout?id={i}&page=1&line=1", b"<svg>"); N.put(h, "/api/notes/cutout", "j@x"); ok("not a JPEG is refused", h.out[0] == 400)
ok("two lines are waiting", N._full(*N._one("jason", i))["wait"] == 2)
(d / "unclear.json").write_text(json.dumps({"u-1-1.jpg": "Call 555-0130", "u-1-2.jpg": "Room 5l2 now", "../note.json": "x", "u-1-99.jpg": "y"}))
f = N._full(*N._one("jason", i)); ok("agreed number is put right", "555-0130" in f["doc"] and "0l48" not in f["doc"] and "555-0130" in f["text"]); ok("a third, different answer changes nothing", "Room S12 [unclear]" in f["doc"]); ok("phone number is now a link", any("0148" in x["text"] for x in f["phones"])); ok("cut-outs are gone", not list(d.glob("u-*")) and not (d / "unclear.json").exists() and f["wait"] == 0)
h = H(f"/api/notes/cutout?id={i}&page=1&line=2", J); N.put(h, "/api/notes/cutout", "j@x"); n = N._read(d / "note.json"); n["cut"] = int(time.time()) - 4000; N._write(d / "note.json", json.dumps(n)); N._full(*N._one("jason", i)); ok("laptop off for an hour: cut-out deleted, still marked", not list(d.glob("u-*.jpg")) and "[unclear]" in N._full(*N._one("jason", i))["doc"])
ok("PDF like the original, no picture", N._can_like(d, N._one("jason", i)[1]) and "<image" not in (x := rebuild.like([(None, t) for t in sorted(d.glob("p*.tsv"))])) and "Job Fair" in x); ok("clean PDF", "<h1" in rebuild.clean("t", f["doc"]))
for b in ({}, {"pages": 5}, {"pages": [5, None, {"lines": [1, {"t": 9}]}]}, {"pages": [{"w": "x", "h": float("nan"), "lines": [{"t": "   "}]}]}): h = H(); N.post(h, "/api/notes/text", b, "j@x"); ok(f"odd input refused: {str(b)[:40]}", h.out[0] == 400)
h = H(); N.post(h, "/api/notes/text", {"pages": [{"w": 1e300, "h": -5, "lines": [{"t": "a\tb\n5\t1<script>alert(1)</script>", "x": True, "y": "q", "w": 1e12, "h": 3, "ok": "yes"}], "md": "<img src=x onerror=1>"}]}, "j@x"); k = h.out[1]["id"]; dd = N.DIR / "jason" / k; ok("tabs can't add fake lines", len((dd / "p01.tsv").read_text().splitlines()) == 3); ok("html is only text in both PDFs", "<script" not in rebuild.like([(None, dd / "p01.tsv")]) and "<img" not in rebuild.clean("t", N._full(*N._one("jason", k))["doc"])); ok("'ok' must be true, not a word", "[unclear]" in N._full(*N._one("jason", k))["text"])
h = H(); N.post(h, "/api/notes/again", {"id": i}, "j@x"); ok("read again says why not", h.out[0] == 409); h = H(); N.post(h, "/api/notes/delete", {"id": i}, "j@x"); ok("delete removes all of it", not d.exists()); print("failures", bad); sys.exit(bool(bad))
