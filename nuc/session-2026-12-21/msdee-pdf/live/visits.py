"""Appointment follow-ups for Print Dammit (12-21, Jason: "if it's already passed, follow up to reschedule; guess
weekly/monthly/yearly; a yellow/green check to call and verify the next one; let her or me say we went, 1-5 stars and
optional feedback").

One table `visits` in the papers DB. Each row is one thing a person did about one appointment on one page:
  kind 'went'      -> stars 1-5 + optional note ("We went")
  kind 'confirmed' -> she called and the next date is confirmed (turns the yellow check green)
Household-shared on purpose: Mom and Jason both see each other's marks (Jason 12-21: "her or me").

Routes (wired in app.py next to bridge.get/post; the front door who() has already passed, CSRF checked for POST):
  GET  /api/visits           -> latest 'went' and 'confirmed' per (file, page, appt)
  POST /api/visits {file_id, page, appt, kind, stars?, note?, next?}
Tested 12-21: see README (bad kind 400, stars out of range 400, signed out 303 via the front door).
"""
import re
import time

import find

SCHEMA = """create table if not exists visits(id integer primary key, email text not null,
  file_id integer not null, page integer not null, appt text not null,
  kind text not null check(kind in ('went','confirmed')),
  stars integer check(stars between 1 and 5), note text, next text, made real not null)"""


def db():
    c = find.db()
    c.execute(SCHEMA)
    return c


def get(h, path, email):
    if path != "/api/visits":
        return False
    if not email:
        h.send(403, {"error": "no"})
        return True
    rows = db().execute("""select v.* from visits v join (select file_id, page, appt, kind, max(id) m from visits
        group by file_id, page, appt, kind) l on v.id = l.m""").fetchall()
    h.send(200, [{"file_id": r["file_id"], "page": r["page"], "appt": r["appt"], "kind": r["kind"],
                  "stars": r["stars"], "note": r["note"] or "", "next": r["next"] or "",
                  "when": time.strftime("%b %-d", time.localtime(r["made"]))} for r in rows])
    return True


def post(h, path, b, email):
    if path != "/api/visits":
        return False
    kind = b.get("kind")
    try:
        fid, page = int(b.get("file_id")), int(b.get("page"))
        stars = None if b.get("stars") in (None, "") else int(b.get("stars"))
    except (TypeError, ValueError):
        h.send(400, {"error": "bad request"})
        return True
    appt = re.sub(r"\s+", " ", str(b.get("appt") or "")).strip()[:120]
    note = re.sub(r"\s+", " ", str(b.get("note") or "")).strip()[:500]
    nxt = re.sub(r"\s+", " ", str(b.get("next") or "")).strip()[:60]
    if kind not in ("went", "confirmed") or not appt or (stars is not None and not 1 <= stars <= 5):
        h.send(400, {"error": "bad request"})
        return True
    if kind == "went" and stars is None:
        h.send(400, {"error": "Pick 1 to 5 stars."})
        return True
    c = db()
    if not c.execute("select 1 from details where file_id=? and page=? and kind='appointment' and value=?",
                     (fid, page, appt)).fetchone():
        h.send(404, {"error": "not found"})
        return True
    c.execute("insert into visits(email,file_id,page,appt,kind,stars,note,next,made) values(?,?,?,?,?,?,?,?,?)",
              (email, fid, page, appt, kind, stars, note, nxt, time.time()))
    c.commit()
    h.send(200, {"ok": True})
    return True
