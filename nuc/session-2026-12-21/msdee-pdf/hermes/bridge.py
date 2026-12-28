"""Ask about my papers + Hermes notes: the msdee half of the Hermes Agent bridge (12-21, ticket 1419 / 1413).

Why a pull bridge: msdee never calls the PC (no port opens there). The PC's hermes-bridge container polls msdee over
Tailscale, takes one waiting question, asks Hermes Agent (Mom's profile: local model "mama", memory tools only) and
posts the answer back. If the PC is off, questions wait and Find keeps working on its own.

Mom-facing routes (signed in through the NUC front door; writes CSRF-checked by app.py first):
  POST /api/ask      {q}   -> search her papers now (same FTS as Find), store the question with the top pages
                              (the ONLY pages the answer may cite), return {id, cards}
  GET  /api/ask/<id>       -> {status, answer, cites, cards}   (only the person who asked can read it)
Bridge routes (PC only: source address PC_TS AND Bearer token == bridge.token; never through the front door):
  POST /api/bridge/next    -> claim one waiting question (pending -> working, atomic) with its pages; {} if none
  POST /api/bridge/answer  {id, answer, cites:[n], notes:{n: "why it matches"}} -> stored once (working -> answered)
  POST /api/bridge/fail    {id, error}
State: table asks in /papers/papers.db (created here if missing). A question stuck in "working" > 2 min goes back to
pending (bridge died mid-answer). Logs never contain question text.
"""
import hmac
import json
import re
import time
from pathlib import Path

import find

PC_TS = "100.64.0.13"            # Jason's PC on Tailscale (the only bridge caller)
TOKEN_FILE = Path("/run/secrets/bridge.token")
STOP = set("""a an the is are was were be been am i me my mine we our you your it its of to in on at for from by with
and or but if so do does did can could would should will shall may might what when where which who whom whose why how
this that these those there here have has had about please tell find show give any some get got need want know
""".split())
SCHEMA = """create table if not exists asks(id integer primary key, email text not null, q text not null,
  status text not null default 'pending' check(status in ('pending','working','answered','failed')),
  pages text not null, answer text, cites text, error text,
  made real not null, updated real not null)"""


def db():
    c = find.db()
    c.execute(SCHEMA)
    return c


def keywords(q):
    """Search words from a question: drop small talk ("when is my VA appointment" -> "va appointment")."""
    return " ".join(w for w in find.words(q) if w not in STOP)[:200]


def cards_for(q):
    """Top pages for the question: Find's search on the keywords, else on each keyword alone (max 6)."""
    k = keywords(q)
    res = find.search(k).get("results", []) if k else []
    if not res:
        for w in k.split()[:4]:
            res += [r for r in find.search(w).get("results", []) if r not in res]
    return res[:6]


def page_text(c, fid, page, limit=1500):
    """Page text for the model (the whole page up to limit chars)."""
    r = c.execute("select text from pages_fts where file_id=? and page=?", (fid, page)).fetchone()
    return (r[0] if r else "")[:limit]


def bridge_ok(h):
    """PC address + bridge token; anything else is 403."""
    tok = ""
    try:
        tok = TOKEN_FILE.read_text().strip()
    except OSError:
        pass
    got = (h.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    return h.client_address[0] == PC_TS and len(tok) >= 32 and hmac.compare_digest(got, tok)


def body(h, cap):
    try:
        b = json.loads(h.rfile.read(max(0, min(int(h.headers.get("Content-Length") or 0), cap))) or b"{}")
        return b if isinstance(b, dict) else {}
    except ValueError:
        return {}


def handle_bridge(h, path):
    """POST /api/bridge/* from the PC. Returns True when handled (before the front-door check)."""
    if not path.startswith("/api/bridge/"):
        return False
    if not bridge_ok(h):
        h.send(403, {"error": "no"})
        return True
    c = db()
    now = time.time()
    c.execute("update asks set status='pending', updated=? where status='working' and updated < ?", (now, now - 120))
    if path == "/api/bridge/next":
        row = c.execute("select id, q, pages from asks where status='pending' order by id limit 1").fetchone()
        if not row or c.execute("update asks set status='working', updated=? where id=? and status='pending'",
                                (now, row["id"])).rowcount != 1:
            c.commit()
            h.send(200, {})
            return True
        c.commit()
        pages = json.loads(row["pages"])
        for i, p in enumerate(pages, 1):
            p["n"] = i
            p["text"] = page_text(c, p["id"], p["page"])
        h.send(200, {"id": row["id"], "q": row["q"], "pages": pages})
        print(f"bridge: gave ask {row['id']} ({len(pages)} pages)", flush=True)
        return True
    b = body(h, 20000)
    aid = int(b.get("id") or 0) if str(b.get("id", "")).isdigit() else 0
    if path == "/api/bridge/answer":
        row = c.execute("select pages from asks where id=? and status='working'", (aid,)).fetchone()
        if not row:
            h.send(409, {"error": "not waiting"})
            return True
        pages = json.loads(row["pages"])
        cites = [n for n in b.get("cites") or [] if isinstance(n, int) and 1 <= n <= len(pages)]
        c.execute("update asks set status='answered', answer=?, cites=?, updated=? where id=? and status='working'",
                  (str(b.get("answer") or "")[:3000], json.dumps(cites), now, aid))
        key = " ".join(find.words(keywords(c.execute("select q from asks where id=?", (aid,)).fetchone()[0])))
        for n, note in (b.get("notes") or {}).items():
            if str(n).isdigit() and 1 <= int(n) <= len(pages) and note:
                p = pages[int(n) - 1]
                c.execute("insert or replace into notes(query, file_id, page, note) values(?,?,?,?)",
                          (key, p["id"], p["page"], str(note)[:300]))
        c.execute("delete from search_cache where query=?", (key,))   # so Find shows the new notes
        c.commit()
        print(f"bridge: answered ask {aid}", flush=True)
        h.send(200, {"ok": True})
        return True
    if path == "/api/bridge/fail":
        c.execute("update asks set status='failed', error=?, updated=? where id=? and status='working'",
                  (str(b.get("error") or "")[:200], now, aid))
        c.commit()
        h.send(200, {"ok": True})
        return True
    h.send(404, {"error": "not found"})
    return True


def post(h, path, b, email):
    """POST /api/ask {q} (signed in, CSRF already checked)."""
    if path != "/api/ask":
        return False
    q = re.sub(r"\s+", " ", str(b.get("q") or "")).strip()[:300]
    if len(q) < 3:
        h.send(400, {"error": "Type a question first."})
        return True
    cards = cards_for(q)
    c = db()
    if c.execute("select count(*) from asks where email=? and status in ('pending','working')", (email,)).fetchone()[0] >= 3:
        h.send(429, {"error": "Still working on your other questions. One moment."})
        return True
    keep = [{"id": r["id"], "page": r["page"], "title": r["title"], "date": r["date"],
             "details": r.get("details", [])} for r in cards]
    now = time.time()
    cur = c.execute("insert into asks(email, q, pages, made, updated) values(?,?,?,?,?)",
                    (email, q, json.dumps(keep), now, now))
    c.commit()
    h.send(200, {"id": cur.lastrowid, "cards": cards})
    return True


def get(h, path, email):
    """GET /api/ask/<id>: only the asker sees it."""
    m = re.fullmatch(r"/api/ask/(\d{1,9})", path)
    if not m:
        return False
    row = db().execute("select * from asks where id=? and email=?", (int(m[1]), email)).fetchone()
    if not row:
        h.send(404, {"error": "not found"})
        return True
    h.send(200, {"status": row["status"], "answer": row["answer"] or "", "cites": json.loads(row["cites"] or "[]"),
                 "waited": round(time.time() - row["made"])})
    return True
