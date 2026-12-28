"""Send a paper between Mom and Jason inside Print Dammit (12-21 AFK, Jason: "if Mom wants to share PDFs with me it
saves it and also goes to me, or vice versa ... without duplicating it ... at the top of the page").

No file is ever copied: a share is a row pointing at the one stored copy (a print-list item or a Find paper).
The receiver sees it at the top of the home page under "Sent to you", gets a phone notice (push.py) if alerts are on,
and taps Done to clear it. Sending the same thing twice while it is still unseen makes no second row.
  GET  /api/share/inbox                   -> {me, other, items:[...unseen, newest first]}
  POST /api/share/send {kind, ref, page?} -> share with the other person   (CSRF checked by app.py)
  POST /api/share/seen {id}               -> clear one from my list        (CSRF checked by app.py)
  POST /api/share/ask {to:[names], what}  -> "please scan this for me" (Zanetta 12-21); shows at the top of their page
  POST /api/share/askdone {id}            -> the one asked clears it once it is scanned and sent
  POST /api/share/out {kind, ref, email}  -> email the PDF to someone OUTSIDE the family (Jason 12-21: "the option to
                                             send outside"); replies go to the sender; 20 a day per person
"""
import re
import time

import find

PEOPLE = {"user5@example.com": "Mom", "user1@example.com": "Jason", "user3@example.com": "Jason", "zanetta@msdee.local": "Zanetta"}
ADDR = {"Mom": "user5@example.com", "Jason": "user1@example.com", "Zanetta": "zanetta@msdee.local"}   # 12-21: three people
SCHEMA = """create table if not exists shares(id integer primary key, kind text not null check(kind in ('item','paper')),
  ref text not null, page integer not null default 1, title text not null, from_email text not null,
  to_email text not null, made real not null, seen real)"""


ASKS = """create table if not exists scan_asks(id integer primary key, what text not null, from_email text not null,
  to_email text not null, made real not null, done real)"""


OUTSIDE = """create table if not exists share_out(id integer primary key, from_email text not null, to_addr text not null,
  kind text not null, ref text not null, made real not null)"""
EMAIL = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(\.[A-Za-z0-9-]{1,63})+")
PER_DAY = 20


def db():
    c = find.db()
    c.execute(OUTSIDE)
    c.execute(SCHEMA)
    c.execute(ASKS)
    return c


def mine(email):
    """Every address that is the same person (Jason has two)."""
    who = PEOPLE.get(email)
    return [e for e, n in PEOPLE.items() if n == who] or [email]


def get(h, path, email, app):
    if path != "/api/share/inbox":
        return False
    me = PEOPLE.get(email, "")
    rows = db().execute(f"""select * from shares where seen is null and to_email in ({','.join('?' * len(mine(email)))})
        order by id desc limit 20""", mine(email)).fetchall()
    dev = __import__("devices").lookup(__import__("devices").cookie_of(h), touch=False) or {}
    h.send(200, {"me": me, "others": [n for n in ADDR if n != me], "other": "Jason" if me == "Mom" else "Mom",
                 "device": "android" if "android" in dev.get("name", "").lower() else "pc" if dev else "",
                 "items": [{"id": r["id"], "kind": r["kind"], "ref": r["ref"], "page": r["page"], "title": r["title"],
                            "from": PEOPLE.get(r["from_email"], "someone"),
                            "at": int(r["made"])} for r in rows],
                 "asks": [{"id": r["id"], "what": r["what"], "from": PEOPLE.get(r["from_email"], "someone"), "at": int(r["made"])}
                          for r in db().execute(f"""select * from scan_asks where done is null and to_email in
                              ({','.join('?' * len(mine(email)))}) order by id desc limit 10""", mine(email)).fetchall()]})   # the phone shows its own clock (container is UTC)
    return True


def post(h, path, b, email, app):
    if path == "/api/share/seen":
        try:
            sid = int(b.get("id"))
        except (TypeError, ValueError):
            h.send(400, {"error": "bad request"})
            return True
        c = db()
        c.execute(f"update shares set seen=? where id=? and to_email in ({','.join('?' * len(mine(email)))})",
                  (time.time(), sid, *mine(email)))
        c.commit()
        h.send(200, {"ok": True})
        return True
    if path == "/api/share/askdone":
        try:
            aid = int(b.get("id"))
        except (TypeError, ValueError):
            h.send(400, {"error": "bad request"})
            return True
        c = db()
        c.execute(f"update scan_asks set done=? where id=? and to_email in ({','.join('?' * len(mine(email)))})",
                  (time.time(), aid, *mine(email)))
        c.commit()
        h.send(200, {"ok": True})
        return True
    if path == "/api/share/ask":
        return ask(h, b, email, app)
    if path == "/api/share/out":
        return outside(h, b, email, app)
    if path != "/api/share/send":
        return False
    kind, ref = b.get("kind"), str(b.get("ref") or "")
    try:
        page = max(1, int(b.get("page") or 1))
    except (TypeError, ValueError):
        page = 1
    me = PEOPLE.get(email, "")
    names = b.get("to") if isinstance(b.get("to"), list) else [b.get("to") or ("Jason" if me == "Mom" else "Mom")]
    tos = [ADDR[n] for n in dict.fromkeys(str(x) for x in names[:3]) if n in ADDR and ADDR[n] not in mine(email)]
    if not tos or kind not in ("item", "paper"):
        h.send(400, {"error": "bad request"})
        return True
    if kind == "item":
        it = next((i for i in app.load() if i["id"] == ref and app.can_see(i, email)), None) if re.fullmatch(r"[0-9a-f]{16}", ref) else None
        title = it and it.get("name")
    else:
        ok = re.fullmatch(r"\d{1,7}", ref) and find.may_open(db(), int(ref), email)   # 12-21 review
        row = db().execute("select title from files where id=?", (int(ref),)).fetchone() if ok else None
        title = row and row["title"]
    if not title:
        h.send(404, {"error": "That paper is gone."})
        return True
    c = db()
    for to in tos:
        if c.execute("select 1 from shares where kind=? and ref=? and to_email=? and seen is null", (kind, ref, to)).fetchone():
            continue   # already waiting in their list: no second copy, no second email
        c.execute("insert into shares(kind,ref,page,title,from_email,to_email,made) values(?,?,?,?,?,?,?)",
                  (kind, ref, page, str(title)[:200], email, to, time.time()))
        c.commit()
        __import__("mailq").queue(app, kind, ref, to, str(title)[:120], me or "Someone")   # email with the paper
        if getattr(app, "PUSH", None):
            try:
                app.PUSH.send(f"{me or 'Someone'} sent you: {str(title)[:80]}", "/", only=to)
            except Exception:  # noqa: BLE001  the notice is extra; the share is saved either way
                pass
    h.send(200, {"ok": True, "to": " and ".join(PEOPLE[t] for t in tos)})
    return True


def ask(h, b, email, app):
    """Ask Mom and/or Jason to scan something (Zanetta overseas, 12-21). Words only; nothing is sent anywhere else."""
    what = " ".join(str(b.get("what") or "").split())[:300]
    me = PEOPLE.get(email, "")
    names = b.get("to") if isinstance(b.get("to"), list) else []
    tos = [ADDR[n] for n in dict.fromkeys(str(x) for x in names[:3]) if n in ADDR and ADDR[n] not in mine(email)]
    if not tos or len(what) < 2:
        h.send(400, {"error": "Say what to scan and tick who to ask."})
        return True
    c = db()
    for to in tos:
        if c.execute("select 1 from scan_asks where what=? and from_email=? and to_email=? and done is null", (what, email, to)).fetchone():
            continue   # same ask still waiting: no second row, no second notice
        c.execute("insert into scan_asks(what,from_email,to_email,made) values(?,?,?,?)", (what, email, to, time.time()))
        c.commit()
        if getattr(app, "PUSH", None):
            try:
                app.PUSH.send(f"{me or 'Someone'} asks you to scan: {what[:80]}", "/", only=to)
            except Exception:  # noqa: BLE001  the notice is extra; the ask is saved either way
                pass
    h.send(200, {"ok": True, "to": " and ".join(PEOPLE[t] for t in tos)})
    return True


def title_of(kind, ref, email, app):
    """The paper's name if this person may send it, else None (same rule as sending to family)."""
    if kind == "item":
        it = next((i for i in app.load() if i["id"] == ref and app.can_see(i, email)), None) if re.fullmatch(r"[0-9a-f]{16}", ref) else None
        return it and it.get("name")
    if kind == "paper" and re.fullmatch(r"\d{1,7}", ref) and find.may_open(db(), int(ref), email):
        row = db().execute("select title from files where id=?", (int(ref),)).fetchone()
        return row and row["title"]
    return None


def outside(h, b, email, app):
    """Email one paper (PDF attached by the NUC sender) to any address. Replies go to the sender's own mailbox."""
    kind, ref, to = b.get("kind"), str(b.get("ref") or ""), str(b.get("email") or "").strip()[:120]
    if not EMAIL.fullmatch(to) or to.lower().endswith(".local"):
        h.send(400, {"error": "That email address doesn't look right."})
        return True
    title = title_of(kind, ref, email, app)
    if not title:
        h.send(404, {"error": "That paper is gone."})
        return True
    c = db()
    if c.execute("select count(*) from share_out where from_email in (%s) and made>?" % ",".join("?" * len(mine(email))),
                 (*mine(email), time.time() - 86400)).fetchone()[0] >= PER_DAY:
        h.send(429, {"error": "That's a lot for one day. Try again tomorrow, or ask Jason."})
        return True
    c.execute("insert into share_out(from_email,to_addr,kind,ref,made) values(?,?,?,?,?)", (email, to, kind, ref, time.time()))
    c.commit()
    me = PEOPLE.get(email, "Someone")
    __import__("mailq").queue(app, kind, ref, to, str(title)[:120], me, reply="" if email.endswith(".local") else email)
    h.send(200, {"ok": True, "to": to})
    return True
