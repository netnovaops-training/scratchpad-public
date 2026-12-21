"""shoot_preview.py - screenshots + behaviour checks for the one-ticket-app preview (part 2/8, 2026-12-07; round 3 same day).

Usage: py -3.14 shoot_preview.py OUT_DIR      (run in this folder after build_preview.py)
Per device (phone 412x880 @2, desktop 1366x900) and mode (Pure, Nova): 1 list, 2 cards view, 3 filter sheet,
4 ticket 1060 top, 5 with Log opened, 6-7 lower down, 8 closed ticket 1080, 9 a thin ticket.
Writes OUT_DIR/<device>-<mode>-N.jpg and compare-<device>.jpg.
Checks (PASS/FAIL): no console errors; tabs, search and the Quick filter narrow the list; cards view stacks down
(one column on the phone); a row opens the ticket as a normal page (list hidden, focus on Back, own address);
the DOCUMENT scrolls on the ticket (round 3 bug: Brave on Android could not scroll the old fixed sheet);
a section opens on tap and its body grows; the peek handle sits below the text (no overlap) and opens to full height;
an empty answer is refused, a written one marks the question answered; a linked card opens the other ticket;
Escape closes; Back restores the list scroll; text contrast >= 4.5:1 in both modes; no element wider than the
viewport at 360 px (list, cards, every ticket section open). Repeats the scroll + width checks in WebKit when
Playwright has it. OUTCOME 2026-12-07: see the session README for the run.
Round 4 (12-07): the test server also mocks the NUC API: /api/progress (the sample rows), /api/ticket/<No.> (saved real
answers in fixtures/, untracked) and /api/ticket/<No.>/pdf. New checks: Summary of 1080 has no autopilot stamp; the
Facts log shows Opened and Closed with days open; Questions hidden on 1080, shown on 1071; the PDF button downloads a
file; a keyword chip searches the list; a ticket missing from the API falls back to the sample.
Round 5 (12-07): /api/shot/... is mocked with a sample picture. Checks: Screenshots tab shows loaded images and opens one
full size; the speed line has a point per check; before/after bars; two spider graphs with 5 corners each; findings
listed; References links open in a new tab with rel=noopener, IP / test / placeholder links left out (1080).
"""
import functools
import http.server
import io
import json
import re
import pathlib
import sys
import threading

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
# Served over local http like the NUC does (WAS file://: Chromium blocks the CSS mask image there, a false error).
_DJ = (HERE / "data.js").read_text(encoding="utf-8")
# Part 5/8: six real-shaped Result badges for closed 1080 (every state and kind once or more).
# 12-08 trophies: one badge per tier (95 gold, 85 silver, 75 bronze, 60 yellow, 30 red) + one without a score.
# 12-08 AI judge: the bronze 75 is AI judged (source "judged" + the judge's reason); the rest keep measured / typed.
RESULTS = [{"date": "2026-12-08 00:55", "state": s, "kind": k, "text": t, "score": sc, "measured": m,
            "source": None if sc is None else "judged" if k == "reliability" else "measured" if m else "typed",
            "why": "The Closed evidence shows a week with no drops, but no alert was added." if k == "reliability" else "",
            "drafted": k == "ux"}   # 12-08 drafts: the unscored ux badge is AI drafted
           for s, k, t, sc, m in (
    ("good", "security", "The old login is gone everywhere.", 95, True), ("good", "speed", "Pages load in under a second.", 85, True),
    ("was-bad", "reliability", "The VPN no longer drops at night.", 75, False), ("was-bad", "money", "The unused plan was cancelled.", 60, False),
    ("left", "data", "Old backups still need a check.", 30, False), ("left", "ux", "The sign-in page still looks dated.", None, False))]
_R = json.loads(_DJ[_DJ.index("=") + 1:].rstrip().rstrip(";"))["rows"]
# Round 8: the sample rows have no "dev" / "fixed"; give each a device by its number and closed 1080 a Fixed line.
_DV = [["NUC"], ["PC"], ["Pi 5"], ["NUC", "PC"], ["All machines"], ["NAS"]]
for _x in _R:
    _x["dev"] = _DV[_x["id"] % len(_DV)]
    _x["fixed"] = "Old login retired everywhere." if _x["id"] == 1080 else ""
    _x["res"] = [[r["state"], r["kind"], r["score"], r["source"], r["drafted"]] for r in RESULTS] if _x["id"] == 1080 else []
ROWS = json.dumps({"rows": _R}).encode()
RESOLVED = {"fixed": "The old login was retired and the pages answer 404.", "not_fixed": "The reused-password check was not done.",
            "links": [{"id": "1060", "how": "Uses the same sign-in."}, {"id": "1071", "how": "Was waiting on this."}], "stale": False}


class Quiet(http.server.SimpleHTTPRequestHandler):
    """Static files from this folder + a mock of the NUC API (round 4), no request log."""
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        """Part 4/8 writes: recorded in POSTS; text 'force-409' answers 409 like a stale page; new ticket -> No. 1071."""
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        path = self.path.split("?")[0]
        POSTS.append((path, body))
        if body.get("text") == "force-409":
            return self._send(409, b'{"error":"the questions on this ticket changed; reload it and answer again"}', "application/json")
        if path == "/api/new":
            return self._send(200, b'{"id":"1071","name":"x"}', "application/json")
        ma = re.fullmatch(r"/api/ticket/(\d+)/ask", path)
        if ma:
            ASKS.setdefault(ma.group(1), []).append({"date": "2026-12-08 12:00", "q": body.get("text", ""), "answer": "", "at": "", "failed": False})
            return self._send(202, json.dumps({"n": len(ASKS[ma.group(1)])}).encode(), "application/json")
        if re.fullmatch(r"/api/ticket/\d+/(answer|note)", path):
            return self._send(200, b'{"ok":true}', "application/json")
        return self._send(404, b'{"error":"not found"}', "application/json")

    def do_GET(self):
        """API paths as the page asks for them from /index.html (../api/progress resolves to /api/progress)."""
        if self.path.startswith("/api/shot/"):
            return self._send(200, next((HERE / "img").glob("*.jpg")).read_bytes(), "image/jpeg")
        mq = re.fullmatch(r"/api/ticket/(\d+)/asks", self.path.split("?")[0])
        if mq:   # part 6/8: the first poll after an ask "answers" every pending one (not failed)
            a = ASKS.get(mq.group(1), [])
            out = json.dumps(a).encode()
            for x in a:
                if not x["answer"] and not x["failed"]:
                    x.update(answer=f"Mock answer to: {x['q']}", at="2026-12-08 12:01")
            return self._send(200, out, "application/json")
        m = re.fullmatch(r"/api/ticket/(\d+)(/pdf)?", self.path.split("?")[0])
        if self.path.split("?")[0] == "/api/progress":
            return self._send(200, ROWS, "application/json")
        if m:
            fx = HERE / "fixtures" / f"fx-{m.group(1)}.json"
            if not fx.exists():
                return self._send(404, b'{"error":"no ticket with that number"}', "application/json")
            if m.group(2):
                return self._send(200, b"%PDF-1.4 mock\n%%EOF\n", "application/pdf")
            if m.group(1) == "1080":   # round 8: a closed ticket with a Resolved note
                return self._send(200, json.dumps(dict(json.loads(fx.read_bytes()), resolved=RESOLVED, results=RESULTS, asks=ASKS["1080"])).encode(), "application/json")
            return self._send(200, json.dumps(dict(json.loads(fx.read_bytes()), results=[], asks=ASKS.get(m.group(1), []))).encode(), "application/json")
        return super().do_GET()


POSTS = []   # (path, body) of every POST the page sent (part 4/8)
# Part 6/8 Ask Hermes: 1080 has one answered and one failed ask; a new ask (POST) is answered on its first poll
ASKS = {"1080": [{"date": "2026-12-08 10:00", "q": "Is the old login really gone?", "answer": "Yes. #1080 removed it; the Closed note shows 404s.", "at": "2026-12-08 10:01", "failed": False},
                 {"date": "2026-12-08 11:00", "q": "What about the backups?", "answer": "", "at": "", "failed": True}]}
SRV = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(HERE)))
threading.Thread(target=SRV.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{SRV.server_port}/index.html"
OUT = pathlib.Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
SIZES = {"phone": dict(viewport={"width": 412, "height": 880}, device_scale_factor=2, is_mobile=True, has_touch=True),
         "desktop": dict(viewport={"width": 1366, "height": 900})}
fails = 0
# Contrast of each selector's text against a CSS colour variable (cards = --card, page = --bg).
CONTRAST = """(pairs)=>{const lum=c=>{const m=c.match(/[\\d.]+/g).map(Number);const f=v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4};
 return .2126*f(m[0])+.7152*f(m[1])+.0722*f(m[2])};const cs=getComputedStyle(document.documentElement);
 const probe=document.createElement('i');document.body.append(probe);const rgb=v=>{probe.style.color=cs.getPropertyValue(v).trim();return getComputedStyle(probe).color};
 const out=[];for(const [s,v] of pairs){const el=document.querySelector(s);if(!el)continue;const L1=lum(getComputedStyle(el).color),L2=lum(rgb(v));
  out.push([s,+((Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05)).toFixed(2)])}probe.remove();return out}"""
PAIRS = [[".sh .t", "--card"], [".sh em", "--card"], [".sumu li span", "--card"], [".sumu li b", "--card"], ["#tk .dim", "--card"],
         [".qs p", "--card"], [".pl", "--card"], [".mk", "--card"], [".bar-top .no", "--bg"], ["ol.log b", "--card"], [".peekb", "--bg"], [".chip.kw", "--card"]]
# Round 8: elements inside a sideways scroller (device chips, tabs) are clipped by it, not past the page edge: skipped.
WIDE = """(()=>{const W=innerWidth+1,bad=[];for(const e of document.querySelectorAll('body *')){if(e.closest('[hidden],dialog:not([open])'))continue;let q=e.parentElement,inS=false;while(q){const o=getComputedStyle(q).overflowX;if(o==='auto'||o==='scroll'){inS=true;break}q=q.parentElement}if(inS)continue;
 const r=e.getBoundingClientRect();if(r.width&&r.right>W)bad.push((e.className||e.tagName)+':'+Math.round(r.right))}
 return {sw:document.documentElement.scrollWidth<=innerWidth,bad:bad.slice(0,5)}})()"""
OPEN_ALL = "document.querySelectorAll('#tk .sec:not(.open) .sh').forEach(b=>b.click());document.querySelectorAll('#tk .peekb:not([hidden])').forEach(b=>b.click())"


def check(label, ok, extra=""):
    """Print PASS/FAIL for one check and count failures."""
    global fails
    print(("PASS " if ok else "FAIL ") + label + (f"  ({extra})" if extra and not ok else ""))
    fails += 0 if ok else 1


def snap(pg, name):
    """Viewport screenshot -> JPEG; returns the PIL image."""
    im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    im.save(OUT / f"{name}.jpg", quality=85)
    return im


def page_scroll(pg, frac):
    """Scroll the document (the ticket is a normal page now) to a fraction of its height."""
    pg.evaluate(f"scrollTo(0,(document.documentElement.scrollHeight-innerHeight)*{frac})")
    pg.wait_for_timeout(250)


def scroll_and_width(br, tag):
    """The phone bug checks: the ticket page scrolls by wheel/touch, and nothing is wider than 360 px."""
    ctx = br.new_context(viewport={"width": 360, "height": 760}, has_touch=True)
    pg = ctx.new_page()
    for mode in ("0", "1"):
        pg.goto(URL + f"?nova={mode}")
        pg.wait_for_timeout(600)
        pg.click("[data-tab=All]")   # closed titles with long paths once widened the page
        w1 = w2 = pg.evaluate(WIDE)   # 12-08: cards are the only main view
        for no in ("1060", "772", "926", "1071"):
            pg.evaluate(f"location.hash='t/{no}'")
            pg.wait_for_timeout(400)
            if no == "1060":
                pg.mouse.move(180, 400)
                pg.mouse.wheel(0, 900)
                pg.wait_for_timeout(400)
                check(f"{tag} nova={mode}: ticket page scrolls by wheel", pg.evaluate("scrollY") > 100, pg.evaluate("scrollY"))
            pg.evaluate(OPEN_ALL)
            pg.wait_for_timeout(450)
            w3 = pg.evaluate(WIDE)
            check(f"{tag} nova={mode}: No. {no} fits 360 px with every section open", w3["sw"] and not w3["bad"], w3)
        check(f"{tag} nova={mode}: cards fit 360 px", w1["sw"] and not w1["bad"] and w2["sw"] and not w2["bad"], (w1, w2))
    ctx.close()


with sync_playwright() as p:
    br = p.chromium.launch()
    for dev, opts in SIZES.items():
        rows = []
        for mode in ("pure", "nova"):
            ctx = br.new_context(**opts)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            # 404 from api/ticket/<No.> is the intended fallback test (772 has no fixture); any other failed load counts
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and not m.text.startswith("Failed to load resource") else None)
            pg.on("response", lambda r: errs.append(f"{r.status} {r.url}") if r.status >= 400 and "/api/ticket/" not in r.url else None)
            pg.goto(URL + ("?nova=1" if mode == "nova" else "?nova=0"))
            pg.wait_for_timeout(1200)
            tag = f"{dev}/{mode}"
            row = [snap(pg, f"{dev}-{mode}-1-list")]
            check(f"{tag}: no List/Cards switch (cards only, 12-08)", pg.locator("[data-view]").count() == 0 and pg.locator(".row").count() == 0)
            xs = pg.evaluate("[...document.querySelectorAll('.stack>li')].slice(0,4).map(l=>Math.round(l.getBoundingClientRect().left))")
            check(f"{tag}: cards stack down" + (" (one column)" if dev == "phone" else ""), len(xs) > 1 and (len(set(xs)) == 1 if dev == "phone" else True), xs)
            row.append(snap(pg, f"{dev}-{mode}-2-cards"))
            n_open = pg.locator("#rows .card").count()
            tb = pg.evaluate("[...document.querySelectorAll('#tabs [data-tab]')].map(b=>b.firstChild.textContent.trim())")
            check(f"{tag}: Completed tab sits next to Open (12-08)", tb[:2] == ["Open", "Completed"], tb)
            pg.click("[data-tab=Blocked]")
            bd = pg.evaluate("[...document.querySelectorAll('#rows .card .badge')].map(b=>b.textContent.trim())")
            check(f"{tag}: Blocked tab shows only blocked", len(bd) > 0 and all(b == "Blocked" for b in bd), bd[:5])
            pg.click("[data-tab=All]")
            pg.fill("#q", "simplefin")
            check(f"{tag}: search finds 1071", pg.locator("#rows .card").count() == 1 and pg.get_attribute("#rows .card", "data-id") == "1071")
            pg.fill("#q", "")
            # 12-08 cards only: 40 at a time, "Show N more" adds the next 40 (no ticket hidden for good)
            pg.click("[data-tab=All]")
            c0, nb = pg.locator("#rows .card").count(), pg.locator("[data-more]").count()
            if nb:
                pg.click("[data-more]")
                pg.wait_for_timeout(200)
            check(f"{tag}: Show more adds cards (or none needed)", (c0 == 40 and pg.locator("#rows .card").count() > 40) if nb else c0 <= 40,
                  (c0, nb, pg.locator("#rows .card").count()))
            pg.click("[data-tab=Open]")
            pg.click("#filterb")
            pg.wait_for_timeout(300)
            row.append(snap(pg, f"{dev}-{mode}-3-filter"))
            pg.click("[data-size=quick]")
            pg.keyboard.press("Escape")
            check(f"{tag}: Quick filter narrows the list", 0 < pg.locator("#rows .card").count() <= n_open)
            pg.click("#filterb")
            pg.click("[data-clear]")
            pg.keyboard.press("Escape")
            # Back restores the list scroll: scroll, open a row in view, go back.
            pg.click("[data-tab=All]")
            pg.evaluate("scrollTo(0,500)")
            pg.wait_for_timeout(200)
            y0 = pg.evaluate("scrollY")
            # a card fully in view (desktop cards sit in a grid, so the screen centre can be a gap)
            pg.evaluate("[...document.querySelectorAll('#rows .card')].find(c=>{const b=c.getBoundingClientRect();return b.top>=0&&b.bottom<=innerHeight}).click()")
            pg.wait_for_timeout(400)
            pg.click("[data-close]")
            pg.wait_for_timeout(400)
            check(f"{tag}: Back restores the list scroll", abs(pg.evaluate("scrollY") - y0) < 6 and y0 > 0, (y0, pg.evaluate("scrollY")))
            pg.click("[data-tab='In Progress']")
            pg.click("#rows .card[data-id='1060']")
            pg.wait_for_timeout(500)
            check(f"{tag}: card opens ticket 1060 as a page (list hidden, #t/1060, focus on Back)",
                  pg.evaluate("!document.querySelector('#tk').hidden && document.querySelector('.app').hidden && location.hash==='#t/1060' && document.activeElement.matches('[data-close]')"))
            row.append(snap(pg, f"{dev}-{mode}-4-ticket"))
            # round 5: graphs, security, references, screenshots tab (1060 has 3 checks, 5 shots, 18 findings)
            g = pg.evaluate("""(()=>{const q=s=>document.querySelectorAll(s).length;return {lines:q('[data-sec=speed] .gline polyline'),
              pts:q('[data-sec=speed] .gline circle.pt'),bars:q('[data-sec=speed] .gbr'),radars:q('[data-sec=secu] .radar'),
              labels:[...document.querySelectorAll('[data-sec=secu] .radar')].map(r=>r.querySelectorAll('.rl').length),
              shapes:q('[data-sec=secu] .shape'),finds:q('[data-sec=secu] .finds li'),
              refs:[...document.querySelectorAll('[data-sec=refs] a')].map(a=>a.rel+'|'+a.target)}})()""")
            check(f"{tag}: speed line has 4 scores x a point per check", g["lines"] == 4 and g["pts"] == 12, g)
            check(f"{tag}: before/after bars for 4 scores", g["bars"] == 4, g)
            check(f"{tag}: two spider graphs, 5 corners each, findings listed", g["radars"] == 2 and g["labels"] == [5, 5]
                  and g["shapes"] >= 2 and g["finds"] > 0, g)
            check(f"{tag}: references open in a new tab with noopener", g["refs"] and all(r == "noopener noreferrer|_blank" for r in g["refs"]), g["refs"])
            pg.click("[data-ttab=s]")
            pg.wait_for_timeout(700)
            sh = pg.evaluate("""(()=>({tp:!document.querySelector('#tp-s').hidden&&document.querySelector('#tp-t').hidden,
              imgs:[...document.querySelectorAll('#tp-s img')].map(i=>i.complete&&i.naturalWidth>0),sel:document.querySelector('[data-ttab=s]').getAttribute('aria-selected')}))()""")
            check(f"{tag}: Screenshots tab shows {len(sh['imgs'])} loaded images", sh["tp"] and sh["sel"] == "true" and len(sh["imgs"]) == 5 and all(sh["imgs"]), sh)
            row.append(snap(pg, f"{dev}-{mode}-4b-shots"))
            pg.click("#tp-s .shot")
            pg.wait_for_timeout(300)
            check(f"{tag}: a screenshot opens full size", pg.evaluate("document.querySelector('#shotd').open"))
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(200)
            pg.focus("[data-ttab=s]")
            pg.keyboard.press("ArrowLeft")
            check(f"{tag}: arrow key goes back to the Ticket tab", pg.evaluate("!document.querySelector('#tp-t').hidden && document.activeElement.dataset.ttab==='t'"))
            ratios = pg.evaluate(CONTRAST, PAIRS)
            low = [r for r in ratios if r[1] < 4.5]
            check(f"{tag}: text contrast >= 4.5:1 ({len(ratios)} kinds)", not low and len(ratios) >= 9, f"low: {low}, n={len(ratios)}")
            check(f"{tag}: live rows from the API (no 'sample' in the count)", "sample" not in pg.inner_text("#count"))
            # expand: a folded section (Full write-up) opens on tap, body grows; the Facts log (open) has a peek handle
            # below the text that opens to full height
            h0 = pg.evaluate("document.querySelector('[data-sec=wrong] .sb').getBoundingClientRect().height")
            pg.click("[data-sec=wrong] .sh")
            pg.wait_for_timeout(450)
            st = pg.evaluate("""(()=>{const s0=document.querySelector('[data-sec=wrong]'),s=document.querySelector('[data-sec=log]'),b=s.querySelector('.peekb'),p=s.querySelector('.peek');
              const pr=p.getBoundingClientRect(),br=b.getBoundingClientRect();return {open:s0.classList.contains('open'),aria:s0.querySelector('.sh').getAttribute('aria-expanded'),
              h:s0.querySelector('.sb').getBoundingClientRect().height,handle:!b.hidden,below:br.top>=pr.bottom-0.5,
              centered:Math.abs((br.left+br.right)/2-(pr.left+pr.right)/2)<3,ph:pr.height,full:p.scrollHeight}})()""")
            check(f"{tag}: Full write-up opens on tap (aria-expanded, body grows)", st["open"] and st["aria"] == "true" and st["h"] > h0 + 40, st)
            check(f"{tag}: peek handle shows, centered, below the text (no overlap)", st["handle"] and st["below"] and st["centered"], st)
            row.append(snap(pg, f"{dev}-{mode}-5-log-open"))
            pg.click("[data-sec=log] .peekb")
            pg.wait_for_timeout(500)
            ph = pg.evaluate("document.querySelector('[data-sec=log] .peek').getBoundingClientRect().height")
            check(f"{tag}: peek handle opens to full height", ph >= st["full"] - 2, (ph, st["full"]))
            y = pg.evaluate("scrollY")
            pg.mouse.move(200, 500)
            pg.mouse.wheel(0, 700)
            pg.wait_for_timeout(400)
            check(f"{tag}: the ticket page scrolls (document)", pg.evaluate("scrollY") > y + 100, (y, pg.evaluate("scrollY")))
            page_scroll(pg, .5)
            row.append(snap(pg, f"{dev}-{mode}-6-ticket-mid"))
            pg.click("[data-sec=link] .sh")
            pg.wait_for_timeout(400)
            pg.locator("[data-sec=link] .card").first.scroll_into_view_if_needed()
            row.append(snap(pg, f"{dev}-{mode}-7-linked"))
            known = pg.evaluate("[...document.querySelectorAll('[data-sec=link] .card')].map(c=>c.dataset.id).find(i=>D.rows.some(r=>r.id==i)||D.cases[i])")
            if not known:   # sample has none: show more first is not enough, so open one by hash like a card would
                print("NOTE no linked ticket of 1060 is in the sample")
            pg.locator(f"[data-sec=link] .card[data-id='{known}']").click() if known else pg.locator("[data-sec=link] .card").first.click()
            pg.wait_for_timeout(400)
            check(f"{tag}: a linked card opens the other ticket" if known else f"{tag}: a card not in the sample keeps ticket 1060 open",
                  (pg.evaluate("location.hash") == f"#t/{known}" and pg.evaluate("scrollY") == 0) if known
                  else (pg.evaluate("location.hash") == "#t/1060" and not pg.evaluate("document.querySelector('#tk').hidden")))
            pg.evaluate("location.hash='t/1071'")   # 1071 has open questions
            pg.wait_for_timeout(400)
            done0 = pg.locator(".qs li.done").count()
            btn = pg.locator("[data-answer]").first
            qid = btn.get_attribute("data-answer")
            btn.click()
            check(f"{tag}: empty answer refused", pg.is_visible("#toast") and pg.locator(".qs li.done").count() == done0)
            pg.fill(f"#a{qid}", "Re-linked the bank in SimpleFIN")
            btn.click()
            pg.wait_for_timeout(600)
            # part 4/8: the answer is POSTed and the ticket re-read from the API (the mock fixture stays unanswered)
            # WAS: the fake write marked the question done on the page
            check(f"{tag}: written answer is sent to the server", any(u.endswith("/answer") and b.get("text") == "Re-linked the bank in SimpleFIN" for u, b in POSTS))
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(300)
            check(f"{tag}: Escape closes the ticket", pg.evaluate("document.querySelector('#tk').hidden && !document.querySelector('.app').hidden"))
            pg.goto(URL + ("?nova=1" if mode == "nova" else "?nova=0") + "#t/1071")
            pg.wait_for_timeout(700)
            check(f"{tag}: Questions shown on 1071", pg.locator("[data-sec=q]").count() == 1)
            pg.evaluate("location.hash='t/1080'")
            pg.wait_for_timeout(700)
            row.append(snap(pg, f"{dev}-{mode}-8-closed"))
            sm = pg.inner_text("[data-sec=sum]")
            check(f"{tag}: 1080 Summary has no autopilot stamp", "autopilot" not in sm.lower() and len(sm) > 40, sm[:120])
            lg = pg.inner_text("[data-sec=log]")
            check(f"{tag}: 1080 Facts log shows Opened, Closed and days open", "Opened" in lg and "Closed" in lg and "Open 1 day" in lg, lg[:160])
            check(f"{tag}: Questions hidden on 1080 (none asked)", pg.locator("[data-sec=q]").count() == 0)
            check(f"{tag}: 1080 has no In depth block (no draft Brief)", pg.locator("[data-sec=sum] .depth").count() == 0)
            # round 6b (12-08): 1060's 12-06 local-model Brief shows as "In depth" in the Summary
            pg.evaluate("location.hash='t/1060'")
            pg.wait_for_timeout(700)
            check(f"{tag}: 1060 Summary shows In depth (4+ rows, steps)",
                  pg.locator("[data-sec=sum] .depth dt").count() >= 4 and pg.locator("[data-sec=sum] .depth ol li").count() >= 1)
            row.append(snap(pg, f"{dev}-{mode}-9-depth"))
            pg.evaluate("location.hash='t/1080'")
            pg.wait_for_timeout(700)
            hrefs = pg.evaluate("[...document.querySelectorAll('[data-sec=refs] a')].map(a=>a.href)")
            check(f"{tag}: 1080 References leave out IP / test / placeholder links ({len(hrefs)} kept)",
                  not any(re.search(r"//(\d{1,3}\.){3}\d{1,3}|example\.|evil\.|\$|%7B|//[a-z]+(:\d+)?/?$", h) for h in hrefs), hrefs[:8])
            with pg.expect_download(timeout=8000) as dl:
                pg.click("[data-pdf]")
            check(f"{tag}: PDF button downloads ticket-1080-*.pdf", re.fullmatch(r"ticket-1080-[a-z0-9-]+\.pdf", dl.value.suggested_filename or "") is not None, dl.value.suggested_filename)
            kw = pg.get_attribute(".chip.kw", "data-kw")
            pg.click(".chip.kw")
            pg.wait_for_timeout(400)
            check(f"{tag}: keyword chip '{kw}' searches the list", pg.evaluate("document.querySelector('#tk').hidden") and pg.input_value("#q") == kw
                  and pg.locator("#rows .card").count() > 0, (kw, pg.locator("#rows .card").count()))
            pg.fill("#q", "")
            pg.evaluate("location.hash='t/1080'")
            pg.wait_for_timeout(500)
            pg.evaluate("location.hash='t/772'")
            pg.wait_for_timeout(500)
            row.append(snap(pg, f"{dev}-{mode}-9-thin"))
            check(f"{tag}: No. 772 (not in the API) falls back to the sample", not pg.evaluate("document.querySelector('#tk').hidden")
                  and "772" in pg.inner_text(".bar-top .no"))
            # ---- part 4/8 (12-08): real writes against the mock API
            POSTS.clear()
            pg.evaluate("location.hash='t/1071'")
            pg.wait_for_timeout(700)
            pg.fill("#a0", "force-409")
            pg.click("[data-answer='0']")
            pg.wait_for_timeout(500)
            check(f"{tag}: a refused answer keeps the text and says why", pg.input_value("#a0") == "force-409"
                  and "Not saved" in pg.inner_text("#toast") and pg.is_enabled("[data-answer='0']"), pg.inner_text("#toast"))
            pg.fill("#a0", "Logged in at the bank page")
            pg.click("[data-answer='0']")
            pg.wait_for_timeout(700)
            pa = [b for u, b in POSTS if u == "/api/ticket/1071/answer"]
            check(f"{tag}: answer POST sends q, text and the question stem", pa and pa[-1].get("q") == 0
                  and pa[-1].get("text") == "Logged in at the bank page" and pa[-1].get("stem", "").startswith("Broadview"), pa[-1:])
            check(f"{tag}: saved answer says so", "Answer saved" in pg.inner_text("#toast"), pg.inner_text("#toast"))
            pg.click("[data-nk=security]")
            pg.fill("#note", "Checked the SimpleFIN token")
            pg.click("[data-note]")
            pg.wait_for_timeout(700)
            pn = [b for u, b in POSTS if u == "/api/ticket/1071/note"]
            check(f"{tag}: note POST sends text + kind", pn and pn[-1] == {"text": "Checked the SimpleFIN token", "kind": "security"}, pn[-1:])
            # part 6/8 Ask Hermes: ask, the answer arrives by polling, newest first
            check(f"{tag}: Ask Hermes is the first section of the ticket", pg.evaluate("document.querySelector('#tp-t .sec').dataset.sec") == "ask")
            pg.click("[data-ask]"); pg.wait_for_timeout(300)
            check(f"{tag}: empty question is not sent", not [u for u, b in POSTS if u.endswith("/ask") and not b.get("text")])
            pg.fill("#ask-q", f"What is left here? {tag}")
            pg.click("[data-ask]"); pg.wait_for_timeout(6500)
            pq = [b for u, b in POSTS if u == "/api/ticket/1071/ask"]
            first = pg.locator("#qa li").first.inner_text()
            check(f"{tag}: ask POST sends the question; the answer shows by polling", pq and pq[-1] == {"text": f"What is left here? {tag}"}
                  and f"Mock answer to: What is left here? {tag}" in first and pg.locator("#ask-q").input_value() == ""
                  and pg.locator("#ask-msg").inner_text().strip() == "Hermes answered.", (pq[-1:], first, pg.locator("#ask-msg").inner_text()))
            check(f"{tag}: Ask Hermes button is at least 44px tall", pg.locator("[data-ask]").bounding_box()["height"] >= 44)
            pg.click("[data-close]")
            pg.wait_for_timeout(300)
            pg.click("#newb")
            pg.fill("#n-title", "Test ticket from the page")
            pg.select_option("#n-pri", index=1)
            pg.click("[data-create]")
            pg.wait_for_timeout(1200)
            pw = [b for u, b in POSTS if u == "/api/new"]
            check(f"{tag}: New ticket POSTs title + P1 and opens it", pw and pw[-1].get("title") == "Test ticket from the page"
                  and pw[-1].get("pri") == "P1" and pg.evaluate("location.hash") == "#t/1071", (pw[-1:], pg.evaluate("location.hash")))
            pg.click("[data-close]")
            pg.wait_for_timeout(300)
            pg.click("[data-tab=Blocked]")
            pg.reload()
            pg.wait_for_timeout(1200)
            check(f"{tag}: filters remembered after a reload (Blocked tab)", pg.get_attribute("[data-tab=Blocked]", "aria-pressed") == "true")
            pg.click("[data-tab=Open]")
            # round 8: device chips + Resolved section
            pg.click("#devs [data-dev='NUC']")
            pg.wait_for_timeout(300)
            want = pg.evaluate("D.rows.filter(inTab).filter(x => devOf(x).includes('NUC')).length")
            shown = int(pg.inner_text("#count").split()[0])
            chip = int(pg.inner_text("#devs [data-dev='NUC'] em"))
            check(f"{tag}: NUC chip filters to NUC tickets ({want}) and its count matches", want and shown == want == chip, (want, shown, chip))
            pg.reload()
            pg.wait_for_timeout(1200)
            check(f"{tag}: device chip remembered after a reload", pg.get_attribute("#devs [data-dev='NUC']", "aria-pressed") == "true")
            pg.click("#devs [data-dev='']")
            pg.wait_for_timeout(300)
            check(f"{tag}: All devices shows the whole tab again", int(pg.inner_text("#count").split()[0]) == pg.evaluate("D.rows.filter(inTab).length"))
            pg.click("[data-tab=Closed]")
            pg.wait_for_timeout(300)
            check(f"{tag}: Completed card shows the Fixed line", "Old login retired everywhere." in pg.inner_text("#rows"))
            dl = pg.locator(".card .deco").first
            check(f"{tag}: Completed card shows 6 decals with a spoken label incl. tier", dl.count() and dl.locator("i").count() == 6
                  and "6 results" in (dl.get_attribute("aria-label") or "") and "gold 95" in (dl.get_attribute("aria-label") or "") and "bronze 75 ai judged" in (dl.get_attribute("aria-label") or "") and "ease of use ai drafted" in (dl.get_attribute("aria-label") or ""), dl.get_attribute("aria-label") if dl.count() else "none")
            check(f"{tag}: card decals coloured by tier", dl.locator("i.tr-gold").count() == 1 and dl.locator("i.tr-red").count() == 1)
            pg.click("[data-tab=Open]")
            pg.evaluate("location.hash='t/1080'")
            pg.wait_for_timeout(1500)
            rs = pg.locator("[data-sec=res]")
            rt = rs.inner_text() if rs.count() else ""
            check(f"{tag}: closed ticket shows Resolved: Fixed, Not fixed, 2 linked tickets", "The old login was retired" in rt
                  and "reused-password" in rt and "Affects 2 other tickets" in rt and rs.locator(".card, a[href*='t/'], [data-id]").count() >= 2, rt[:200])
            # 12-08: small results badge at the top; the badge section is closed until "Show all" is pressed
            qa = pg.locator("#qa li")
            check(f"{tag}: closed 1080 lists its 2 asks newest first: failed one says it retries, answered one shows Hermes",
                  qa.count() == 2 and "could not answer yet" in qa.nth(0).inner_text() and "Hermes" in qa.nth(1).inner_text()
                  and "removed it" in qa.nth(1).inner_text(), [qa.nth(i).inner_text()[:80] for i in range(qa.count())])
            rs = pg.locator(".under .rsum")
            check(f"{tag}: top badge shows the average trophy + 6 icons + Show all 6", rs.count() == 1
                  and rs.locator(".rscore").inner_text().strip() == "Pass 69" and "Results trophy" in rs.locator(".rline").inner_text() and rs.locator(".deco i").count() == 6
                  and rs.locator(".rmore").inner_text().strip() == "Show all 6"
                  and pg.locator("[data-sec=six]").get_attribute("class") == "sec", rs.inner_text() if rs.count() else "none")
            check(f"{tag}: trophy score is big (>= 22px)", float(pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.rscore')).fontSize)")) >= 22)
            rs.locator(".rwhy summary").click(); pg.wait_for_timeout(300)
            wt = " ".join(rs.locator(".rwhy").inner_text().split())
            check(f"{tag}: drop-down explains tiers + where scores came from", rs.locator(".rwhy").get_attribute("open") is not None
                  and rs.locator(".rtiers li").count() == 5 and rs.locator(".rtiers li.me").inner_text().startswith("Pass")
                  and "2 measured" in wt and "1 scored by the local AI judge" in wt
                  and "2 scored by hand" in wt and "1 not scored yet" in wt
                  and "1 of the 6 badges were drafted" in wt, wt[:400])
            rs.locator(".rwhy summary").click()
            rs.locator(".rmore").click(); pg.wait_for_timeout(400)
            check(f"{tag}: Show all opens the badges and turns into Show less", "open" in pg.locator("[data-sec=six]").get_attribute("class")
                  and rs.locator(".rmore").get_attribute("aria-expanded") == "true" and rs.locator(".rmore").inner_text().strip() == "Show less")
            check(f"{tag}: Show all button is at least 44px tall", rs.locator(".rmore").bounding_box()["height"] >= 44)
            six = pg.locator("[data-sec=six] .six li")
            st = pg.evaluate("[...document.querySelectorAll('[data-sec=six] .six li')].map(l => l.className.split(' ')[0] + ':' + l.querySelector('b').textContent).join('|')")
            tiers = pg.evaluate("[...document.querySelectorAll('[data-sec=six] .six li')].map(l => (l.className.match(/tr-([a-z]+)/) || [,'none'])[1] + ':' + (l.querySelector('.cup') ? l.querySelector('.cup').textContent.split(',')[0].trim() : '-')).join('|')")
            check(f"{tag}: trophy tiers 95 gold, 85 silver, 75 bronze, 60 pass, 30 failing, none plain", tiers == 'gold:Gold 95|silver:Silver 85|bronze:Bronze 75|yellow:Pass 60|red:Failing 30|none:-', tiers)
            aj = pg.evaluate("[...document.querySelectorAll('[data-sec=six] .six li')].map(l => (l.querySelector('.aj') ? 'J' : '-') + (l.querySelector('.why') ? 'W' : '-')).join('')")
            jt = pg.locator("[data-sec=six] .six li.tr-bronze").inner_text()
            check(f"{tag}: only the judged badge says AI judged + shows the judge's reason", aj == "--,--,JW,--,--,J-".replace(",", "")
                  and "AI judged" in jt and "Judge: The Closed evidence shows a week" in jt, (aj, jt))
            dt = pg.locator("[data-sec=six] .six li").nth(5).inner_text()
            check(f"{tag}: the drafted badge says AI drafted", "AI drafted" in dt and "Judge:" not in dt, dt)
            check(f"{tag}: 6 real badges, colour by state, decal label by kind", six.count() == 6 and st.count("good:Good") == 2
                  and st.count("bad:Was bad") == 2 and st.count("left:Still wrong") == 2 and "ease of use" in st and "money" in st, st)
            check(f"{tag}: no sample note on real badges", pg.locator("[data-sec=six] .sample").count() == 0)
            pg.evaluate("location.hash='t/1060'")
            pg.wait_for_timeout(1200)
            check(f"{tag}: ticket without Result lines has no badge section", pg.locator("[data-sec=six]").count() == 0)
            check(f"{tag}: ticket without Result lines has no top badge", pg.locator(".rsum").count() == 0)
            check(f"{tag}: open ticket has no Resolved section", pg.locator("[data-sec=res]").count() == 0)
            pg.click("[data-close]")
            pg.wait_for_timeout(300)
            check(f"{tag}: no console errors", not errs, "; ".join(errs[:3]))
            rows.append(row)
            ctx.close()
        w, h = rows[0][0].size
        sc = 300 / w if dev == "phone" else 520 / w
        tw, th = int(w * sc), int(h * sc)
        sheet = Image.new("RGB", (tw * len(rows[0]) + 10 * (len(rows[0]) + 1), th * 2 + 30), "#222")
        for r, row in enumerate(rows):
            for c, im in enumerate(row):
                sheet.paste(im.resize((tw, th)), (10 + c * (tw + 10), 10 + r * (th + 10)))
        sheet.save(OUT / f"compare-{dev}.jpg", quality=86)
    scroll_and_width(br, "chromium 360")
    br.close()
    try:
        wk = p.webkit.launch()
    except Exception as e:  # noqa: BLE001  WebKit is optional (not always installed on Windows)
        print("SKIP webkit:", str(e).splitlines()[0][:120])
    else:
        scroll_and_width(wk, "webkit 360")
        wk.close()
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
