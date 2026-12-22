"""find.py (2026-12-21, ticket 1413 part 7): Mom's "Find my papers" -- search, page pictures, viewer, print, feedback.

Plugged into app.py (do_GET / do_POST call find.get / find.post first; app.py has already checked the front door
and the allowed email, and do_POST's writes still need app.writable() = CSRF header + same-host Origin).
Data: /papers/papers.db + /papers/files/<doc>/{opt.pdf,pN.webp} on the PAT-USB drive, built by pd_index.py.
Search = SQLite FTS5 (porter words, every word must match, prefix allowed) on ONE ROW PER PAGE, so a hit on page 3
of 7 shows page 3. If that finds little, a trigram pass catches misspellings ("Kathrine"). "Names like it" adds
nicknames + sound-alike names found in her papers (Kathy -> Cathy, Katherine...). Cached per query until a new
paper arrives (pd_index clears the cache).
IDs come only from regexes below (digits), so no path tricks. Queries go to SQL as parameters, never as text.
Status: written 2026-12-21; tested on pat with Mom's 30 papers (see README log).
"""
import json
import re
import sqlite3
import subprocess
import threading
from pathlib import Path

PAPERS = Path("/papers")
DB = PAPERS / "papers.db"
FILES = PAPERS / "files"

NICK = {  # small nickname families; both directions are used
    "kathy": "katherine kathryn catherine cathy kate katie kat", "bob": "robert rob bobby",
    "bill": "william will willie billy", "jim": "james jimmy jamie", "liz": "elizabeth beth betty lisa eliza",
    "pat": "patricia patrick patty", "sue": "susan suzanne susie", "deb": "deborah debra debbie",
    "jen": "jennifer jenny", "mike": "michael mick", "dave": "david davey", "tom": "thomas tommy",
    "peg": "margaret maggie peggy meg", "barb": "barbara barbie", "chris": "christine christina christopher kris",
    "sam": "samuel samantha sammy", "tony": "anthony antonio", "dot": "dorothy dottie", "vicky": "victoria vickie",
    "angie": "angela angelina", "terry": "teresa theresa terri", "cindy": "cynthia lucinda", "sandy": "sandra",
}
# Common US first names (SSA lists, top of the 1940s-1990s), used so "Names like it" only offers real names, not
# word stems (12-21 test: "appeal" offered "appl", "abil"). Nickname families above are added in too.
NAMES = set("""mary patricia linda barbara elizabeth jennifer maria susan margaret dorothy lisa nancy karen betty helen
sandra donna carol ruth sharon michelle laura sarah kimberly deborah jessica shirley cynthia angela melissa brenda amy
anna rebecca virginia kathleen pamela martha debra amanda stephanie carolyn christine marie janet catherine frances
ann joyce diane alice julie heather teresa doris gloria evelyn jean cheryl mildred katherine joan ashley judith rose
janice kelly nicole judy christina kathy theresa beverly denise tammy irene jane lori rachel marilyn andrea kathryn
louise sara anne jacqueline wanda bonnie julia ruby lois tina phyllis norma paula diana annie lillian emily robin
peggy crystal gladys rita dawn connie florence tracy edna tiffany carmen rosa cindy grace wendy victoria edith kim
sherry sylvia josephine thelma shannon sheila ethel ellen elaine marjorie carrie charlotte monica esther pauline
emma juanita anita rhonda hazel amber eva debbie april leslie clara lucille jamie joanne eleanor valerie danielle
megan alicia suzanne michele gail bertha darlene veronica jill erin geraldine lauren cathy joann lorraine lynn sally
regina erica beatrice dolores bernice audrey yvonne annette june samantha marion dana stacy ana renee ida vivian
roberta holly brittany melanie loretta yolanda jeanette laurie katie kristen vanessa alma sue elsie beth jeanne
vicki carla tara rosemary eileen terri gertrude lucy tonya ella stacey wilma gina kristin jessie natalie agnes vera
willie charlene bessie delores melinda pearl arlene maureen colleen allison tamara joy georgia constance lillie
claudia jackie marcia tanya nellie minnie marlene heidi glenda lydia viola courtney marian stella caroline dora jo
vickie mattie terry maxine irma mabel marsha myrtle lena christy deanna patsy hilda gwendolyn jennie nora margie
nina cassandra leah penny kay priscilla naomi carole brandy olga billie dianne tracey leona jenny felicia sonia miriam
velma becky bobbie violet kristina toni misty mae shelly daisy ramona sherri erika katrina claire davetta
james john robert michael william david richard charles joseph thomas christopher daniel paul mark donald george
kenneth steven edward brian ronald anthony kevin jason matthew gary timothy jose larry jeffrey frank scott eric
stephen andrew raymond gregory joshua jerry dennis walter patrick peter harold douglas henry carl arthur ryan roger
joe juan jack albert jonathan justin terry gerald keith samuel willie ralph lawrence nicholas roy benjamin bruce
brandon adam harry fred wayne billy steve louis jeremy aaron randy howard eugene carlos russell bobby victor martin
ernest phillip todd jesse craig alan shawn clarence sean philip chris johnny earl jimmy antonio danny bryan tony
luis mike stanley leonard nathan dale manuel rodney curtis norman allen marvin vincent glenn jeffery travis jeff
chad jacob lee melvin alfred kyle francis bradley jesus herbert frederick ray joel edwin don eddie ricky troy
randall barry alexander bernard mario leroy francisco marcus micheal theodore clifford miguel oscar jay jim tom
calvin alex jon ronnie bill lloyd tommy leon derek warren darrell jerome floyd leo alvin tim wesley gordon dean greg
jorge dustin pedro derrick dan lewis zachary corey herman maurice vernon roberto clyde glen hector shane ricardo
sam rick lester brent ramon charlie tyler gilbert gene marc reginald ruben brett angel nathaniel rafael leslie
edgar milton raul ben chester cecil duane franklin andre elmer brad gabriel ron mitchell roland arnold harvey jared
adrian karl cory claude erik darryl jamie neil jessie christian javier fernando clinton ted mathew tyrone darren
lonnie lance cody julio kelly kurt allan nelson guy clayton hugh max dwayne dwight armando felix jimmie everett
jordan ian wallace ken bob jaime casey alfredo alberto dave ivan johnnie sidney byron julian isaac morris clifton
willard daryl ross virgil andy marshall salvador perry kirk sergio marion tracy seth kent terrance rene eduardo
terrence enrique freddie wade""".split())
FAMILY = {}
for k, v in NICK.items():
    names = {k, *v.split()}
    for n in names:
        FAMILY.setdefault(n, set()).update(names - {n})


SEE = {"Mom": ("mom", "zanetta"), "Jason": ("mom", "jason", "zanetta"), "Zanetta": ("mom", "jason", "zanetta")}   # 12-21 folders
NAME = {"user5@example.com": "Mom", "user1@example.com": "Jason", "user3@example.com": "Jason",
        "zanetta@msdee.local": "Zanetta"}


def folders_of(email):
    return SEE.get(NAME.get(email or "", ""), ("mom",))


def folder(c, fid):
    r = c.execute("select folder from folders where file_id=?", (fid,)).fetchone()
    return r[0] if r else "mom"


def may_open(c, fid, email):
    """Your folders, or a paper someone shared with you."""
    if folder(c, fid) in folders_of(email):
        return True
    try:
        return bool(c.execute("select 1 from shares where kind='paper' and ref=? and to_email=?",
                              (str(fid), email)).fetchone())
    except sqlite3.Error:
        return False


def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("create table if not exists folders(file_id integer primary key, folder text not null)")
    return c


def words(q):
    return [w for w in re.findall(r"[A-Za-z0-9']+", q.lower()) if len(w) > 1][:8]


def soundex(w):
    w = re.sub(r"[^a-z]", "", w.lower())
    if not w:
        return ""
    codes = {**dict.fromkeys("bfpv", "1"), **dict.fromkeys("cgjkqsxz", "2"), **dict.fromkeys("dt", "3"),
             "l": "4", **dict.fromkeys("mn", "5"), "r": "6"}
    out, last = w[0].upper(), codes.get(w[0], "")
    for ch in w[1:]:
        d = codes.get(ch, "")
        if d and d != last:
            out += d
        if ch not in "hw":
            last = d
    return (out + "000")[:4]


def names_like(c, w):
    """Nicknames + sound-alike first names that really occur in her papers, max 6. Checked on the trigram table
    (exact letters), not the porter vocab: porter turns "cathy" into "cathi" (seen 12-21)."""
    if w not in NAMES and w not in FAMILY:
        return []          # not a first name: no "Names like it" (keeps word stems out)
    sx = soundex(w)
    cands = (set(FAMILY.get(w, ())) | {n for n in NAMES if n != w and soundex(n) == sx})
    have = []
    for n in sorted(cands):
        try:
            if c.execute("select 1 from pages_tri where pages_tri match ? limit 1", (f'"{n}"',)).fetchone():
                have.append(n)
        except sqlite3.Error:
            pass
        if len(have) >= 6:
            break
    return have


def snippet(text, ws, width=220):
    """Two-ish lines around the first match; matches wrapped in \x01..\x02 (the page turns them into <mark>)."""
    flat = re.sub(r"\s+", " ", text).strip()
    low = flat.lower()
    # the index stems words ("kathy" -> "kathi"), so look for the word, then shorter forms of it
    found = [i for w in ws for i in (low.find(w), low.find(w[:-1]) if len(w) > 4 else -1,
                                     low.find(w[:4]) if len(w) > 5 else -1) if i >= 0]
    pos = min(found or [0])
    start = max(0, pos - 60)
    s = flat[start:start + width]
    for w in sorted(set(ws), key=len, reverse=True):
        stem = w if len(w) <= 4 else w[:-1]
        s = re.sub(r"\b" + re.escape(stem) + r"\w*", lambda m: f"\x01{m.group(0)}\x02", s, flags=re.I)
    return ("…" if start else "") + s + ("…" if start + width < len(flat) else "")


def search(q, email=""):
    ws = words(q)
    see = folders_of(email)
    if not ws:
        return {"q": q, "results": [], "like": [], "related": []}
    c = db()
    key = " ".join(ws)
    ckey = ",".join(see) + "|" + key          # each folder set has its own cached answer
    row = c.execute("select result from search_cache where query=?", (ckey,)).fetchone()
    if row:
        return json.loads(row[0])
    fts = " AND ".join(f'"{w}"*' for w in ws)
    hits = c.execute("select file_id, page, text, bm25(pages_fts) s from pages_fts where pages_fts match ? "
                     "order by s limit 40", (fts,)).fetchall()
    if len(hits) < 5:      # close spellings: trigram on the longest word
        lw = max(ws, key=len)
        if len(lw) >= 4:
            seen = {(h["file_id"], h["page"]) for h in hits}
            for h in c.execute("select file_id, page, text, 0 s from pages_tri where text like ? limit 20",
                               (f"%{lw[:max(4, len(lw) - 2)]}%",)):
                if (h["file_id"], h["page"]) not in seen:
                    hits.append(h)
    out, per_file = [], {}
    for h in hits:
        fid, pg = h["file_id"], h["page"]
        if per_file.get(fid, 0) >= 3:        # at most 3 pages per paper; the paper view shows the rest
            continue
        if folder(c, fid) not in see:        # 12-21: not this person's folders
            continue
        per_file[fid] = per_file.get(fid, 0) + 1
        f = c.execute("select title, created, pages from files where id=?", (fid,)).fetchone()
        if not f:
            continue
        det = [dict(kind=d["kind"], value=d["value"]) for d in
               c.execute("select kind, value from details where file_id=? and page=? order by kind", (fid, pg))]
        note = c.execute("select note from notes where query=? and file_id=? and page=?", (key, fid, pg)).fetchone()
        out.append({"id": fid, "page": pg, "pages": f["pages"], "title": f["title"], "date": f["created"],
                    "snippet": snippet(h["text"], ws), "details": det[:8], "note": note[0] if note else ""})
    like = []
    for w in ws:
        for n in names_like(c, w):
            like.append({"word": n, "for": w})
    ids = list(per_file)[:10]
    related = []
    if ids:
        qm = ",".join("?" * len(ids))
        for r in c.execute(f"select distinct r.other_id, r.why, f.title from related r join files f on f.id=r.other_id "
                           f"where r.file_id in ({qm}) and r.other_id not in ({qm}) limit 6", ids + ids):
            if folder(c, r[0]) in see:
                related.append({"id": r[0], "why": r[1], "title": r[2]})
        if len(related) < 6:   # same phone / address / business details on another paper
            for r in c.execute(
                    f"select distinct d2.file_id, d1.kind, d1.value, f.title from details d1 join details d2 "
                    f"on d1.kind=d2.kind and d1.value=d2.value and d2.file_id != d1.file_id join files f on "
                    f"f.id=d2.file_id where d1.file_id in ({qm}) and d2.file_id not in ({qm}) "
                    f"and d1.kind in ('phone','address','email','website') limit 6", ids + ids):
                if folder(c, r[0]) in see:
                    related.append({"id": r[0], "why": f"same {r[1]}: {r[2]}", "title": r[3]})
    res = {"q": q, "results": out, "like": like[:8], "related": related[:6]}
    try:
        c.execute("insert or replace into search_cache(query, result) values(?,?)", (ckey, json.dumps(res)))
        c.commit()
    except sqlite3.Error:
        pass
    return res


def usual():
    c = db()
    return [r[0] for r in c.execute("select query from usual_searches where hidden=0 and opened>0 "
                                    "order by opened desc, last desc limit 6")]


def paper(fid):
    c = db()
    f = c.execute("select id, title, created, pages, name from files where id=? and status!='failed'",
                  (fid,)).fetchone()
    if not f:
        return None
    det = {}
    for d in c.execute("select page, kind, value from details where file_id=? order by page", (fid,)):
        det.setdefault(d["page"], []).append({"kind": d["kind"], "value": d["value"]})
    return {"id": f["id"], "title": f["title"], "date": f["created"], "pages": f["pages"], "name": f["name"],
            "details": det}


IMG_CACHE = "private, max-age=604800"   # page pictures never change for a paper id (optimize 12-21)


def num(v, default):
    """Whole number from JSON input; junk -> default (no 500 on "copies": "two")."""
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def big_page(fid, n):
    """Large page picture for the viewer, made once on first view (pdftoppm JPEG, ~1100 px wide) and kept."""
    folder = FILES / str(fid)
    out = folder / f"big{n}.jpg"
    if not out.exists():
        pdf = folder / "opt.pdf"
        if not pdf.is_file() or not (folder / f"p{n}.webp").is_file():   # only pages that exist (review fix 12-21)
            return None
        tmp = f".big{n}-{threading.get_ident()}"   # render aside, then rename: no half-written JPEG served
        subprocess.run(["pdftoppm", "-r", "130", "-jpeg", "-jpegopt", "quality=78", "-f", str(n), "-l", str(n),
                        "-singlefile", str(pdf), str(folder / tmp)], timeout=60, check=False)
        if (folder / f"{tmp}.jpg").is_file():
            (folder / f"{tmp}.jpg").replace(out)
    return out if out.exists() else None


def get(h, path, email=""):
    """Return True when handled. h = app Handler (already signed in)."""
    if path in ("/jason", "/jason/", "/casey", "/casey/"):   # 12-21: same app; colours + folders come from who you are
        h.static("index.html")
        return True
    m = re.match(r"/api/paper/(\d{1,7})", path)
    if m and not may_open(db(), int(m[1]), email):
        h.send(404, {"error": "gone"})
        return True
    if path in ("/find", "/find/"):
        h.static("find.html")
        return True
    if path in ("/find.js", "/find.css", "/snap.js"):
        h.static(path[1:])
        return True
    if path == "/api/find":
        m = re.search(r"[?&]q=([^&]{0,200})", h.path)
        from urllib.parse import unquote_plus
        h.send(200, search(unquote_plus(m[1]), email) if m else {"results": []})
        return True
    if path == "/api/find/usual":
        h.send(200, usual())
        return True
    m = re.fullmatch(r"/api/paper/(\d{1,7})", path)
    if m:
        p = paper(int(m[1]))
        h.send(200 if p else 404, p or {"error": "gone"})
        return True
    m = re.fullmatch(r"/api/paper/(\d{1,7})/p(\d{1,4})\.webp", path)
    if m:
        f = FILES / m[1] / f"p{int(m[2])}.webp"
        h.send(200, f.read_bytes(), "image/webp", cache=IMG_CACHE) if f.is_file() else h.send(404, {"error": "gone"})
        return True
    m = re.fullmatch(r"/api/paper/(\d{1,7})/big(\d{1,4})\.jpg", path)
    if m:
        f = big_page(int(m[1]), int(m[2]))
        h.send(200, f.read_bytes(), "image/jpeg", cache=IMG_CACHE) if f else h.send(404, {"error": "gone"})
        return True
    m = re.fullmatch(r"/api/paper/(\d{1,7})\.pdf", path)
    if m:
        f = FILES / m[1] / "opt.pdf"
        if not f.is_file():
            h.send(404, {"error": "gone"})
            return True
        title = (paper(int(m[1])) or {}).get("title") or "paper"
        safe = re.sub(r"[^A-Za-z0-9 ._-]", "", title)[:80] or "paper"
        b = f.read_bytes()
        h.send_response(200)
        h.send_header("Content-Type", "application/pdf")
        h.send_header("Content-Length", str(len(b)))
        h.send_header("Content-Disposition", f'attachment; filename="{safe}.pdf"')
        h.send_header("Cache-Control", "no-store")
        h.end_headers()
        h.wfile.write(b)
        return True
    return False


def post(h, path, body, printer, who):
    """Writes; app.py already checked who() and writable(). body = parsed JSON dict."""
    if path == "/api/find/opened":
        q = " ".join(words(str(body.get("q", ""))))
        if q:
            c = db()
            c.execute("insert into usual_searches(query, opened, last) values(?,1,datetime('now')) on conflict(query) "
                      "do update set opened=opened+1, last=datetime('now')", (q,))
            c.commit()
        h.send(200, {"ok": True})
        return True
    if path == "/api/find/forget":
        c = db()
        c.execute("update usual_searches set hidden=1 where query=?", (" ".join(words(str(body.get("q", "")))),))
        c.commit()
        h.send(200, {"ok": True})
        return True
    m = re.fullmatch(r"/api/paper/(\d{1,7})/print", path)
    if m:
        f = FILES / m[1] / "opt.pdf"
        copies = max(1, min(5, num(body.get("copies"), 1)))
        if not f.is_file():
            h.send(404, {"error": "That paper is gone."})
            return True
        r = subprocess.run(["lp", "-h", "localhost", "-d", printer, "-n", str(copies), "-t", f"paper {m[1]}", str(f)],
                           capture_output=True, text=True, timeout=30)
        h.send(200 if r.returncode == 0 else 502,
               {"ok": r.returncode == 0, "error": "" if r.returncode == 0 else "The printer didn't take it."})
        return True
    m = re.fullmatch(r"/api/paper/(\d{1,7})/feedback", path)
    if m:
        kind = str(body.get("kind", ""))[:30]
        if kind not in ("good", "cut off", "size", "wrong info", "missing", "other"):
            h.send(400, {"error": "bad kind"})
            return True
        c = db()
        c.execute("insert into feedback(file_id, page, kind, text) values(?,?,?,?)",
                  (int(m[1]), num(body.get("page"), 0), kind, str(body.get("text", ""))[:1000]))
        fix = body.get("fix")
        if isinstance(fix, dict) and fix.get("kind") in ("phone", "address", "hours", "email", "name", "website"):
            c.execute("insert or ignore into details(file_id, page, kind, value, source) values(?,?,?,?, 'mom')",
                      (int(m[1]), num(body.get("page"), 1), fix["kind"], str(fix.get("value", ""))[:200]))
            c.execute("delete from search_cache")
        c.commit()
        h.send(200, {"ok": True})
        return True
    return False
