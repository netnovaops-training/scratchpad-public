"""gallery.py (2026-12-22): the photo gallery tab of the review server (nsfw_review.py routes /gallery*).

Ticket P2-UI-best-shots-photo-grades-f-look, "Photo gallery for review". Jason 12-22: "view and filter out photographs
based on ratings and duplication ... pick the best shots ... people I don't know or photos that are really bad I can
dismiss ... into a deletion folder ... erase and remove those files for good"; "filter and sort, then Jellyfin is the
one place where I show off my collection". The gallery is the WORKSHOP; Jellyfin is the SHOWCASE.
Views: /gallery (grid with filters + sort, lightbox with arrows/swipe and Keep / Safe / Dismiss), /gallery/sets
(duplicate + look-alike sets, best first, "Keep only best" / "Keep whole set"), /gallery/bin (deletion folder: Restore,
"Empty for good" with a count + size confirm).
Safety: photos are addressed by SHA-256 from the catalog, never by a path from the request; POSTs go through the
server's same-origin + Host checks; thumbnails cached on local disk (M:\\photo-convert\\gallery-thumbs), never the NAS.
Nothing is ever pre-selected. Dismiss moves (verified copy) into the deletion folder; only Empty for good deletes.
"""
import html, io, json, os, threading, time, urllib.parse

from PIL import Image, ImageOps

import gallery_db as gdb

THUMBS = os.environ.get("GALLERY_THUMBS", r"M:\photo-convert\gallery-thumbs")
PER = 96
LETTERS = ["A", "B", "C", "D", "F"]
_LOCAL = threading.local()


def con():
    """One SQLite connection per server thread (12-22 test: a shared one failed with "bad parameter or other API
    misuse" when the grid loaded many thumbnails at once)."""
    if getattr(_LOCAL, "con", None) is None:
        _LOCAL.con = gdb.connect()
    return _LOCAL.con


def size_txt(b):
    return f"{b / 1e9:.2f} GB" if b >= 1e9 else f"{b / 1e6:.0f} MB"


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def image(sha, size):
    """Cached WebP of one photo at `size` px (long side). Returns bytes or None."""
    if not sha.isalnum() or len(sha) != 64:
        return None
    path = os.path.join(THUMBS, str(size), sha[:2], sha + ".webp")
    if os.path.exists(path):
        return open(path, "rb").read()
    row = con().execute("SELECT * FROM photo WHERE sha=?", (sha,)).fetchone()
    if not row:
        return None
    try:
        im = Image.open(gdb.src_path(row))
        im.draft("RGB", (size * 2, size * 2))
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((size, size))
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=78)
    except Exception:
        return None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(buf.getvalue())
    return buf.getvalue()


CSS = """
.gtabs a{display:inline-block;padding:10px 14px;border-radius:8px;background:#222;color:#eee;text-decoration:none;margin:0 8px 8px 0}
.gtabs a[aria-current]{background:#e05a7a}
form.f{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:end;background:#1d1d1d;padding:10px;border-radius:8px;margin:8px 0}
form.f label{display:flex;flex-direction:column;font-size:13px;color:#aaa;gap:4px}
form.f select,form.f input[type=text]{font-size:15px;padding:8px;border-radius:6px;border:1px solid #444;background:#111;color:#eee;min-height:44px}
form.f .ck{flex-direction:row;align-items:center;gap:6px;min-height:44px}
.gg{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px}
.gg button.ph{all:unset;cursor:pointer;display:block;position:relative;border-radius:8px;overflow:hidden;background:#222;aspect-ratio:1}
.gg button.ph:focus-visible{outline:3px solid #9cf}
.gg img{width:100%;height:100%;object-fit:cover;display:block}
.badge{position:absolute;left:6px;top:6px;font:700 13px system-ui;padding:2px 7px;border-radius:6px;background:#000c}
.st{position:absolute;right:6px;top:6px;font-size:12px;padding:2px 6px;border-radius:6px;background:#000c}
.gA{color:#6fdc8c}.gB{color:#9cf}.gC{color:#eee}.gD{color:#f0b35a}.gF{color:#ff7b7b}
.cap{position:absolute;left:0;right:0;bottom:0;font-size:12px;padding:4px 6px;background:linear-gradient(transparent,#000d);
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pager a{color:#9cf;margin-right:10px}.sum{color:#aaa}
dialog{background:#000;color:#eee;border:0;padding:0;max-width:100vw;max-height:100vh;width:100vw;height:100vh}
dialog::backdrop{background:#000}
.lb{display:grid;grid-template-rows:1fr auto;height:100%}
.lb figure{margin:0;display:flex;align-items:center;justify-content:center;min-height:0;position:relative}
.lb figure img{max-width:100%;max-height:100%;width:auto;height:auto;object-fit:contain;background:none;border-radius:0}
details.fd>summary{cursor:pointer;display:inline-block;padding:10px 14px;border-radius:8px;background:#222;min-height:24px;margin:4px 0}
details.fd[open]>summary{background:#333}
.lb .nav{position:absolute;top:50%;transform:translateY(-50%);background:#0008;color:#fff;border:0;font-size:28px;
width:48px;height:64px;border-radius:8px;cursor:pointer}.lb .prev{left:8px}.lb .next{right:8px}
.lb footer{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px;background:#111}
.lb footer .info{flex:1 1 240px;font-size:13px;color:#bbb}
.lb footer button{min-height:44px}.b-keep{background:#2f8f55}.b-safe{background:#3a6ea5}.b-dis{background:#b8434f}
.b-x{background:#333}
.set{background:#1d1d1d;border-radius:8px;padding:10px;margin:10px 0}
.set h2{font-size:15px;margin:0 0 8px;color:#ccc}
.srow{display:flex;gap:8px;overflow-x:auto;padding-bottom:6px}
.scard{flex:0 0 150px;background:#222;border-radius:8px;padding:6px}
.scard img{width:100%;height:130px;object-fit:cover;border-radius:6px}
.scard fieldset{border:0;margin:4px 0 0;padding:0;display:flex;flex-direction:column;gap:2px;font-size:13px}
.scard label{display:flex;gap:6px;align-items:center;min-height:32px;cursor:pointer;background:none;padding:0;border:0}
.best{color:#6fdc8c;font-size:12px}
.sbtn{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}.sbtn button{padding:10px 14px;font-size:14px;background:#444}
.warn{background:#3a1f22;border:1px solid #b8434f;padding:12px;border-radius:8px}
.msg{background:#1f3a28;padding:10px;border-radius:8px}
@media (prefers-reduced-motion:no-preference){.gg button.ph img{transition:transform .15s}.gg button.ph:hover img{transform:scale(1.03)}}
"""


def gtabs(cur, n_bin):
    t = [("grid", "/gallery", "Photos"), ("sets", "/gallery/sets", "Duplicate sets"),
         ("bin", "/gallery/bin", f"Deletion folder ({n_bin})")]
    return '<nav class=gtabs aria-label="Gallery views">' + "".join(
        f'<a href="{u}"{" aria-current=page" if k == cur else ""}>{esc(lbl)}</a>' for k, u, lbl in t) + "</nav>"


def shell(title, body, server_css, top):
    return (f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content=\"width=device-width\">"
            f"<title>{esc(title)}</title><style>{server_css}{CSS}</style>{top}{body}</html>")


def where(q):
    """SQL WHERE + args from the filter query. Every value is bound, never pasted into SQL."""
    w, a = [], []
    state = q.get("state", "library")
    if state == "all":
        w.append("state IN ('library','safe')")
    elif state in ("library", "safe"):
        w.append("state=?"); a.append(state)
    who = q.get("who", "")
    if who:
        w.append("('|'||names||'|') LIKE ?"); a.append(f"%|{who}|%")
    if q.get("unknown"):
        w.append("unknown>0")
    if q.get("nonames"):
        w.append("names=''")
    if q.get("dups"):
        w.append("set_id IS NOT NULL")
    if q.get("blurry"):
        w.append("sharp IS NOT NULL AND sharp<60")
    g = q.get("grade", "")
    if g == "DF":
        w.append("letter IN ('D','F')")
    elif g in LETTERS:
        w.append("letter=?"); a.append(g)
    elif g == "none":
        w.append("letter IS NULL")
    tag = q.get("tag", "").strip().lower()
    if tag:
        w.append("('|'||tags||'|') LIKE ?"); a.append(f"%|{tag}|%")
    return (" WHERE " + " AND ".join(w)) if w else "", a


SORTS = {"new": "taken IS NULL, taken DESC, mtime DESC", "old": "taken IS NULL, taken ASC, mtime ASC", "best": "score IS NULL, score DESC", "worst": "score IS NULL, score ASC",
         "blur": "sharp IS NULL, sharp ASC", "faces": "unknown DESC, mtime DESC"}


def card_caption(r):
    bits = []
    if r["names"]:
        bits.append(r["names"].replace("|", ", "))
    elif r["unknown"]:
        bits.append(f"{r['unknown']} unknown face{'s' if r['unknown'] > 1 else ''}")
    elif r["tags"]:
        bits.append(r["tags"].split("|")[0])
    return " · ".join(bits)


def grid_page(q, server_css, top, msg=""):
    c = con()
    w, a = where(q)
    total = c.execute(f"SELECT COUNT(*) FROM photo{w}", a).fetchone()[0]
    pages = max(1, -(-total // PER))
    p = max(1, min(int(q.get("p", "1") or 1), pages))
    order = SORTS.get(q.get("sort", "new"), SORTS["new"])
    rows = c.execute(f"SELECT * FROM photo{w} ORDER BY {order}, sha LIMIT ? OFFSET ?", a + [PER, (p - 1) * PER]).fetchall()
    names = sorted({n for (s,) in c.execute("SELECT names FROM photo WHERE names!=''") for n in s.split("|")})
    graded = c.execute("SELECT COUNT(*) FROM photo WHERE letter IS NOT NULL").fetchone()[0]

    def opt(name, val, lbl):
        return f'<option value="{esc(val)}"{" selected" if q.get(name, "") == val else ""}>{esc(lbl)}</option>'

    def ck(name, lbl):
        return (f'<label class=ck><input type=checkbox name={name} value=1{" checked" if q.get(name) else ""}> '
                f'{esc(lbl)}</label>')
    form = (
        '<details class=fd id=fd><summary>Filter and sort</summary>'
        '<form class=f method=get action="/gallery" aria-label="Filter and sort">'
        '<label>Person or pet<select name=who>' + opt("who", "", "Anyone") +
        "".join(opt("who", n, n) for n in names) + '</select></label>'
        '<label>Grade<select name=grade>' + opt("grade", "", "Any") + "".join(opt("grade", L, L) for L in LETTERS) +
        opt("grade", "DF", "D and F") + opt("grade", "none", "Not graded yet") + '</select></label>'
        f'<label>Scene tag<input type=text name=tag value="{esc(q.get("tag", ""))}" placeholder="flower, beach…" '
        'autocomplete=off></label>'
        '<label>Sort<select name=sort>' + opt("sort", "new", "Newest") + opt("sort", "old", "Oldest") +
        opt("sort", "best", "Best grade") + opt("sort", "worst", "Worst grade") + opt("sort", "blur", "Blurriest") +
        opt("sort", "faces", "Most unknown faces") + '</select></label>'
        '<label>Show<select name=state>' + opt("state", "library", "In the library") + opt("state", "safe", "Safe") +
        opt("state", "all", "Library + Safe") + '</select></label>' +
        ck("unknown", "Unknown people") + ck("nonames", "No one named") + ck("dups", "In a duplicate set") +
        ck("blurry", "Blurry") + '<button>Show</button> <a href="/gallery" style="color:#9cf">Clear</a></form></details>'
        # open on wide screens; on a phone it starts closed so the photos are on the first screen
        '<script>if(matchMedia("(min-width:800px)").matches)document.getElementById("fd").open=true</script>')
    cards = []
    for i, r in enumerate(rows):
        L = r["letter"]
        badge = f'<span class="badge g{L}">{L} {r["score"]}</span>' if L else ""
        st = {"safe": "Safe", "library": "Kept" if r["kept"] else ""}.get(r["state"], "")
        cap = card_caption(r)
        cards.append(f'<button type=button class=ph data-i="{i}" data-sha="{r["sha"]}" '
                     f'data-info="{esc(json.dumps(info(r)))}" aria-label="{esc(cap or "photo")}{", grade " + L if L else ""}">'
                     f'<img loading=lazy decoding=async src="/gallery/t/{r["sha"]}" alt="">{badge}'
                     f'{f"<span class=st>{st}</span>" if st else ""}<span class=cap>{esc(cap)}</span></button>')
    base = {k: v for k, v in q.items() if k != "p"}
    pager = " ".join(f'<a href="/gallery?{urllib.parse.urlencode({**base, "p": k})}"'
                     f'{" aria-current=page" if k == p else ""}>{k}</a>'
                     for k in range(max(1, p - 4), min(pages, p + 4) + 1))
    body = (f'<h1>Photo gallery</h1>{gtabs("grid", gdb.trash_totals(c)[0])}'
            f'{f"<p class=msg role=status>{esc(msg)}</p>" if msg else ""}{form}'
            f'<p class=sum>{total:,} photos · page {p} of {pages} · {graded:,} graded so far. '
            f'Tap a photo to open it: arrows or swipe to move, K = keep, S = safe, D = dismiss.</p>'
            f'<nav class=pager aria-label=Pages>{pager}</nav><div class=gg id=grid>{"".join(cards)}</div>'
            f'<nav class=pager aria-label=Pages>{pager}</nav>{LIGHTBOX}')
    return shell("Photo gallery", body, server_css, top)


def info(r):
    return {"names": r["names"].replace("|", ", "), "unknown": r["unknown"], "tags": r["tags"].replace("|", ", "),
            "letter": r["letter"], "score": r["score"], "sharp": r["sharp"] and round(r["sharp"]),
            "why": (r["reasons"] or "").replace("blurry", "soft, no sharp detail").replace(",", ", "),
            "set": r["set_id"], "state": r["state"], "kept": r["kept"],
            # date TAKEN only (EXIF, filled by the grading run); file mtimes are copy/convert dates, not photo dates
            "date": r["taken"] and time.strftime("%Y-%m-%d", time.localtime(r["taken"]))}


LIGHTBOX = """
<dialog id=lb aria-label="Photo"><div class=lb><figure><button type=button class="nav prev" aria-label="Previous photo">&#8249;</button>
<img id=lbimg alt=""><button type=button class="nav next" aria-label="Next photo">&#8250;</button></figure>
<footer><span class=info id=lbinfo></span>
<button type=button class=b-keep data-a=keep>Keep (K)</button><button type=button class=b-safe data-a=safe>Safe (S)</button>
<button type=button class=b-dis data-a=dismiss>Dismiss (D)</button><button type=button class=b-x id=lbclose>Close</button>
<span id=lbmsg role=status aria-live=polite></span></footer></div></dialog>
<script>
(()=>{const g=document.getElementById('grid');if(!g)return;const cards=[...g.querySelectorAll('button.ph')];
const d=document.getElementById('lb'),im=document.getElementById('lbimg'),inf=document.getElementById('lbinfo'),
m=document.getElementById('lbmsg');let i=0,x0=null;
function show(k){if(!cards.length)return;i=(k+cards.length)%cards.length;const c=cards[i],j=JSON.parse(c.dataset.info);
im.src='/gallery/f/'+c.dataset.sha;m.textContent='';
inf.textContent=[j.letter?('Grade '+j.letter+' ('+j.score+')'+(j.why?': '+j.why:'')):'Not graded yet',j.names||(j.unknown?j.unknown+' unknown face(s)':''),
j.tags,j.sharp!=null?('sharpness '+j.sharp):'',j.set?('duplicate set '+j.set):'',j.date,j.state==='safe'?'Safe':(j.kept?'Kept':'')]
.filter(Boolean).join(' · ');}
cards.forEach((c,k)=>c.addEventListener('click',()=>{show(k);d.showModal();}));
async function act(a){const c=cards[i];m.textContent='Working…';
const r=await fetch('/gallery/act',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},
body:new URLSearchParams({sha:c.dataset.sha,a:a})});const t=await r.json().catch(()=>({ok:false,msg:'Request failed ('+r.status+')'}));
m.textContent=t.msg;if(t.ok){const j=JSON.parse(c.dataset.info);if(a==='dismiss'){c.remove();cards.splice(i,1);
if(!cards.length){d.close();return;}show(i);m.textContent='Moved to the deletion folder';}
else{j.kept=1;if(a==='safe')j.state='safe';c.dataset.info=JSON.stringify(j);show(i+1);m.textContent=a==='safe'?'Marked Safe':'Kept';}}}
d.querySelectorAll('[data-a]').forEach(b=>b.addEventListener('click',()=>act(b.dataset.a)));
d.querySelector('.prev').addEventListener('click',()=>show(i-1));d.querySelector('.next').addEventListener('click',()=>show(i+1));
document.getElementById('lbclose').addEventListener('click',()=>d.close());
d.addEventListener('keydown',e=>{if(e.key==='ArrowLeft')show(i-1);else if(e.key==='ArrowRight')show(i+1);
else if(e.key==='k'||e.key==='K')act('keep');else if(e.key==='s'||e.key==='S')act('safe');else if(e.key==='d'||e.key==='D')act('dismiss');});
d.addEventListener('touchstart',e=>{x0=e.touches[0].clientX},{passive:true});
d.addEventListener('touchend',e=>{if(x0==null)return;const dx=e.changedTouches[0].clientX-x0;x0=null;
if(Math.abs(dx)>50)show(i+(dx<0?1:-1));},{passive:true});
d.addEventListener('close',()=>{if(d.dataset.reload)location.reload();});})();
</script>"""


def sets_page(q, server_css, top, msg=""):
    c = con()
    who = q.get("who", "")
    args, cond = [], "set_id IS NOT NULL AND state IN ('library','safe')"
    if who:
        cond += " AND set_group=?"; args.append(who)
    sids = [r[0] for r in c.execute(
        f"SELECT set_id FROM photo WHERE {cond} GROUP BY set_id HAVING COUNT(*)>1 ORDER BY MIN(set_group), "
        f"COUNT(*) DESC, set_id", args)]
    total = len(sids)
    per = 20
    pages = max(1, -(-total // per))
    p = max(1, min(int(q.get("p", "1") or 1), pages))
    groups = [g for (g,) in c.execute("SELECT DISTINCT set_group FROM photo WHERE set_group IS NOT NULL ORDER BY "
                                      "set_group NOT LIKE 'person:%', set_group NOT LIKE 'pet:%', set_group")]
    blocks = []
    for sid in sids[(p - 1) * per: p * per]:
        mem = c.execute("SELECT * FROM photo WHERE set_id=? AND state IN ('library','safe') ORDER BY set_keep DESC, "
                        "score IS NULL, score DESC, px DESC, size DESC", (sid,)).fetchall()
        cards = []
        for k, r in enumerate(mem):
            L = r["letter"]
            nm = f"d_{r['sha']}"
            safe = r["state"] == "safe"
            grade = f"{L} {r['score']} · " if L else ""
            cards.append(
                f'<div class=scard><img loading=lazy src="/gallery/t/{r["sha"]}" alt="">'
                f'{"<div class=best>Best copy</div>" if k == 0 else ""}'
                f'<div style="font-size:12px;color:#aaa">{grade}'
                f'{(r["px"] or 0) // 1000:,}k px · {round((r["size"] or 0) / 1e6, 1)} MB{" · Safe" if safe else ""}</div>'
                f'<fieldset><legend class=sr style="position:absolute;left:-9999px">Photo {k + 1}</legend>'
                f'<label><input type=radio name="{nm}" value=keep data-best="{1 if k == 0 else 0}"> Keep</label>'
                f'<label><input type=radio name="{nm}" value=dismiss data-best="{1 if k == 0 else 0}"'
                f'{" disabled" if safe else ""}> Dismiss</label></fieldset></div>')
        g = mem[0]["set_group"] if mem else ""
        blocks.append(f'<section class=set aria-label="Set {sid}"><h2>{esc(g)} · {len(mem)} copies</h2>'
                      f'<div class=srow>{"".join(cards)}</div><div class=sbtn>'
                      f'<button type=button data-fill=best>Keep only best</button>'
                      f'<button type=button data-fill=all>Keep whole set</button>'
                      f'<button type=button data-fill=clear>Clear</button></div></section>')

    def opt(val, lbl):
        return f'<option value="{esc(val)}"{" selected" if who == val else ""}>{esc(lbl)}</option>'
    pager = " ".join(f'<a href="/gallery/sets?{urllib.parse.urlencode({"who": who, "p": k})}"'
                     f'{" aria-current=page" if k == p else ""}>{k}</a>' for k in range(max(1, p - 4), min(pages, p + 4) + 1))
    body = (f'<h1>Duplicate sets</h1>{gtabs("sets", gdb.trash_totals(c)[0])}'
            f'{f"<p class=msg role=status>{esc(msg)}</p>" if msg else ""}'
            f'<form class=f method=get action="/gallery/sets"><label>Group<select name=who>{opt("", "All groups")}'
            f'{"".join(opt(g, g) for g in groups)}</select></label><button>Show</button></form>'
            f'<p class=sum>{total:,} sets · page {p} of {pages}. Copies of the same shot, best copy first. Nothing is '
            f'chosen for you: pick per photo or use a set button, then Save. Dismissed photos go to the deletion '
            f'folder, where you can restore them until you empty it.</p><nav class=pager>{pager}</nav>'
            f'<form method=post action="/gallery/sets"><input type=hidden name=back value="{esc(urllib.parse.urlencode({"who": who, "p": p}))}">'
            f'{"".join(blocks)}<p><button>Save this page</button></p></form><nav class=pager>{pager}</nav>'
            """<script>document.querySelectorAll('.set').forEach(s=>s.querySelectorAll('[data-fill]').forEach(b=>
b.addEventListener('click',()=>{const f=b.dataset.fill;s.querySelectorAll('input[type=radio]').forEach(r=>{
if(f==='clear')r.checked=false;else if(f==='all')r.checked=r.value==='keep';
else r.checked=(r.dataset.best==='1')?r.value==='keep':(r.value==='dismiss'&&!r.disabled);});})));</script>""")
    return shell("Duplicate sets", body, server_css, top)


def bin_page(q, server_css, top, msg=""):
    c = con()
    n, size = gdb.trash_totals(c)
    # look-alike duplicates the run moved come first, so Jason can check which copy was kept (approved 12-22)
    rows = c.execute("SELECT * FROM photo WHERE state='dismissed' ORDER BY why_dismissed='dup-near' DESC, "
                     "updated DESC LIMIT 300").fetchall()
    cards = "".join(
        f'<label class=scard style="display:block"><img loading=lazy src="/gallery/t/{r["sha"]}" alt="">'
        f'<span style="display:flex;gap:6px;align-items:center;min-height:44px"><input type=checkbox name=s '
        f'value="{r["sha"]}"> Restore</span></label>' for r in rows)
    empty = (f'<div class=warn><p><strong>Empty for good</strong> deletes these {n:,} photos ({size_txt(size)}) '
             f'forever. They cannot be restored after this.</p><form method=post action="/gallery/empty">'
             f'<input type=hidden name=n value="{n}"><label class=ck style="display:flex;gap:8px;align-items:center;'
             f'min-height:44px"><input type=checkbox name=sure value=yes required> Yes, delete these {n:,} photos '
             f'forever</label><button class=b-dis>Empty for good</button></form></div>') if n else \
        "<p>The deletion folder is empty.</p>"
    body = (f'<h1>Deletion folder</h1>{gtabs("bin", n)}{f"<p class=msg role=status>{esc(msg)}</p>" if msg else ""}'
            f'<p class=sum>{n:,} photos, {size_txt(size)}, waiting here. They are out of the library and Jellyfin. '
            f'Tick any you want back.</p><form method=post action="/gallery/restore"><div class=gg '
            f'style="grid-template-columns:repeat(auto-fill,minmax(150px,1fr))">{cards}</div>'
            f'{"<p><button>Restore ticked</button></p>" if rows else ""}</form>{empty}')
    return shell("Deletion folder", body, server_css, top)


def handle_get(path, query, server_css, top):
    """Returns (code, body, ctype) or None when the path is not a gallery route."""
    q = {k: v[-1] for k, v in urllib.parse.parse_qs(query).items()}
    msg = q.pop("msg", "")
    if path.startswith("/gallery/t/") or path.startswith("/gallery/f/"):
        b = image(path[11:], 400 if path[9] == "t" else 1800)
        # 400 px thumbs are written by grade_scan.py into THUMBS\400 too; empty_for_good removes both sizes
        return (200, b, "image/webp") if b else (404, "not found", "text/plain")
    if path == "/gallery":
        return 200, grid_page(q, server_css, top, msg), "text/html; charset=utf-8"
    if path == "/gallery/sets":
        return 200, sets_page(q, server_css, top, msg), "text/html; charset=utf-8"
    if path == "/gallery/bin":
        return 200, bin_page(q, server_css, top, msg), "text/html; charset=utf-8"
    return None


def handle_post(path, form):
    """form = parse_qs dict. Returns ('json', obj) or ('redirect', url) or None."""
    c = con()
    if path == "/gallery/act":
        sha, a = (form.get("sha") or [""])[0], (form.get("a") or [""])[0]
        try:
            ok, m = gdb.act(c, sha, a)
        except OSError as e:
            ok, m = False, f"move failed ({type(e).__name__}); the photo was left where it was"
        return "json", {"ok": ok, "msg": {"keep": "Kept", "safe": "Marked Safe", "dismiss": "Moved to the deletion folder"}.get(m, m)}
    if path == "/gallery/sets":
        kept = moved = failed = 0
        for k, v in form.items():
            if not k.startswith("d_") or v[-1] not in ("keep", "dismiss"):
                continue
            try:
                ok, _ = gdb.act(c, k[2:], v[-1])
            except OSError:
                ok = False
            if not ok:
                failed += 1
            elif v[-1] == "keep":
                kept += 1
            else:
                moved += 1
        back = (form.get("back") or [""])[0]
        msg = f"Saved: {kept} kept, {moved} moved to the deletion folder" + (f", {failed} could not be changed" if failed else "")
        return "redirect", f"/gallery/sets?{back}&{urllib.parse.urlencode({'msg': msg})}"
    if path == "/gallery/restore":
        ok_n = bad = 0
        for sha in form.get("s", []):
            try:
                ok, _ = gdb.act(c, sha, "restore")
            except OSError:
                ok = False
            ok_n += ok; bad += not ok
        return "redirect", "/gallery/bin?" + urllib.parse.urlencode(
            {"msg": f"{ok_n} restored to the library" + (f", {bad} could not be restored" if bad else "")})
    if path == "/gallery/empty":
        if (form.get("sure") or [""])[0] != "yes":
            return "redirect", "/gallery/bin?" + urllib.parse.urlencode({"msg": "Nothing deleted: tick the box first"})
        try:
            n = int((form.get("n") or ["-1"])[0])
        except ValueError:
            n = -1
        done, failed = gdb.empty_for_good(c, n)
        msg = ("The deletion folder changed since you opened this page; nothing was deleted. Check it and try again."
               if failed == -1 else f"{done} photos deleted for good" + (f", {failed} failed" if failed else ""))
        return "redirect", "/gallery/bin?" + urllib.parse.urlencode({"msg": msg})
    return None
