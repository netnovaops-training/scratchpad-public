"""make_mag4.py - build mag4.template.html = mag3 (garden) + a "sliding cards" layout for the five pages (2026-12-07).

Ticket P3-UI-garden-report-category-pages-sliding-cards: Jason wants to test the magazine pages as a swipeable row of
cards (like a shop's "Popular offers" carousel: picture, a corner badge, a big number, a link, arrows + dots under it).
Both layouts ship (Jason 2026-12-07): a Spread / Cards switch sits above the pages, the browser remembers the
last pick (localStorage), ?cards=1 / ?cards=0 wins. Card sizes are CSS knobs in the TUNE HERE block. Everything else is mag3 unchanged,
so the two can be compared side by side. Usage: py -3.14 make_mag4.py   (writes mag4.template.html next to it)
OUTCOME 2026-12-07: built + shot with shoot_cards.py; Jason picks spread, cards or both.
"""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
s = (HERE / "mag3.template.html").read_text(encoding="utf-8")


def rep(a, b):
    """Replace exactly one occurrence of a with b, or stop (the mag3 anchor moved)."""
    global s
    assert s.count(a) == 1, f"anchor not unique: {a[:60]!r}"
    s = s.replace(a, b)


CSS = """
/* ---------------------------------------------------------------- sliding cards (test 2026-12-07)
   The five pages as a row of cards that snap one at a time (swipe on a phone, arrows + dots everywhere).
   Pure mode: warm paper cards with a gold hairline. Nova mode: plum-black cards with the page colour as a glow. */
/* TUNE HERE (Jason): the card knobs. Change a number, rebuild (build_mag.py), reload. */
:root{
  --dk-w:min(80%,330px);            /* card width: phone shows 1 card + a peek of the next, desktop about 3 */
  --dk-gap:16px;                    /* space between cards */
  --dk-pic:clamp(130px,16vw,170px); /* picture height */
  --dk-radius:20px;                 /* corner roundness */
  --dk-items:2;                     /* how many top items each card lists (0 = none) */
  --dk-big:1.55rem;                 /* the big minutes number */
  --dk-h:400px;                     /* photo cards: card height (the photo fills all of it) */
  --dk-scrim:.94;                   /* photo cards: how dark the fade behind the text is (0 = none, 1 = full) */
}
.spread[hidden],.deck[hidden]{display:none}
.viewbar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 16px;margin:0 0 14px}
.viewbar .hint{margin:0}
.viewbar .seg button{color:var(--text)}
.viewbar .seg button[aria-pressed=true]{color:var(--shell)}
.viewbar .seg button:focus-visible{outline:2px solid var(--gold2);outline-offset:-3px}
.deck{margin:0 calc(-1 * clamp(20px,5vw,44px)) 6px}
.rail{position:relative;display:flex;gap:var(--dk-gap);overflow-x:auto;scroll-snap-type:x mandatory;list-style:none;margin:0;
  padding:6px clamp(20px,5vw,44px) 16px;scroll-padding:0 clamp(20px,5vw,44px);scrollbar-width:none;overscroll-behavior-x:contain}
.rail::-webkit-scrollbar{display:none}
.rail li{flex:0 0 var(--dk-w);scroll-snap-align:start;display:flex}
.dk-card{all:unset;box-sizing:border-box;flex:1;display:flex;flex-direction:column;cursor:pointer;background:var(--paper);color:var(--ink);
  border:1px solid var(--gold);border-radius:var(--dk-radius);overflow:hidden;transition:transform .3s var(--ease),opacity .3s,filter .3s}
.dk-card:hover{transform:translateY(-3px)}
.dk-card:focus-visible{outline:2px solid var(--gold2);outline-offset:3px}
.dk-card.dim{opacity:.4;filter:grayscale(1)}
.dk-pic{position:relative;height:var(--dk-pic);background:#000 center/cover no-repeat}
.dk-pic .toon{position:absolute;inset:0;background:linear-gradient(#05060f 0 62%,#8a8ea2 62% 66%,#5b5f72 100%)}
.dk-pic .toon svg{position:absolute;inset:10% 8% 14%;width:84%;height:76%}
.dk-off{position:absolute;top:12px;right:12px;display:inline-flex;align-items:center;gap:6px;background:var(--paper);color:var(--ink);
  border:1px solid var(--gold);border-radius:9px;padding:6px 10px;font-size:.85rem;font-weight:600;font-variant-numeric:tabular-nums}
.dk-off i{width:7px;height:7px;border-radius:50%;background:var(--c)}
.dk-bd{display:flex;flex-direction:column;gap:4px;padding:16px 18px 18px;flex:1}
.dk-bd h3{margin:0;font-size:1.3rem;font-weight:600;font-stretch:104%;line-height:1.25}
.dk-tg{margin:0;padding:0 0 12px;border-bottom:1px solid var(--hair);color:var(--ink2);font-size:.88rem;font-variant-numeric:tabular-nums}
.dk-was{margin:10px 0 0;color:var(--ink2);font-size:.85rem}
.dk-big{margin:0;font-size:var(--dk-big);font-weight:650;font-variant-numeric:tabular-nums;line-height:1.2}
.dk-top{list-style:none;margin:6px 0 0;padding:0;font-size:.88rem;color:var(--ink2)}
.dk-top li{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dk-go{margin-top:auto;padding-top:12px;color:#7d5f1f;font-weight:600;font-size:.92rem}
.dk-nav{display:flex;align-items:center;justify-content:center;gap:2px;margin:2px 0 22px}
.dk-nav button{all:unset;box-sizing:border-box;cursor:pointer;width:44px;height:44px;display:grid;place-items:center;border-radius:50%;color:var(--text)}
.dk-nav button:focus-visible{outline:2px solid var(--gold2);outline-offset:-4px}
.dk-nav button[disabled]{opacity:.3;cursor:default}
.dk-nav svg{width:22px;height:22px}
.dk-dot::before{content:"";width:11px;height:11px;border-radius:50%;border:1.5px solid var(--text);box-sizing:border-box}
.dk-dot[aria-current=true]::before{background:var(--text)}
:root.nova:not(.bw) .dk-card{--ink:#ece8f2;--ink2:#a9a3ba;--hair:#2c2838;border-color:#b8954d;
  background:radial-gradient(80% 60% at 0% 100%,color-mix(in srgb,var(--c) 24%,transparent) 0,transparent 70%),var(--stars-nova,none) 0 0/720px 720px,linear-gradient(160deg,#120d22 0,#0b0914 100%)}
:root.nova:not(.bw) .dk-off{background:#1d1a28;color:#ece8f2;border-color:#b8954d}
:root.nova:not(.bw) .dk-go{color:var(--gold2)}
:root.bw .dk-card{background:#fff;color:#000;filter:grayscale(1)}
/* photo cards (Jason 2026-12-07: "can the photo be the card?"): the picture fills the card, the text sits on a dark
   fade at the bottom. Paper cards stay as View options > Card style > Paper. Default = Photo. */
:root.dkphoto .dk-card{position:relative;min-height:var(--dk-h);background:#0b0914;--ink:#fff;--ink2:#dcd8e6;--hair:#ffffff38}
:root.dkphoto .dk-pic{position:absolute;inset:0;height:auto;transition:transform .6s var(--ease)}
:root.dkphoto .dk-pic::after{content:"";position:absolute;inset:0;opacity:var(--dk-scrim);
  background:linear-gradient(0deg,#0b0914 0,#0b0914 38%,#0b0914cc 58%,#0b091400 86%)}
:root.dkphoto .dk-off{z-index:2;background:#0b0914d9;color:#fff;border-color:#b8954d}   /* WAS paper bg: white-on-cream, unreadable in Pure */
:root.dkphoto .dk-bd{position:relative;z-index:1;margin-top:auto;flex:0 0 auto;padding-top:28px}
:root.dkphoto .dk-card:hover .dk-pic{transform:scale(1.04)}
:root.dkphoto .dk-go{color:var(--gold2)}
:root.dkphoto.nova:not(.bw) .dk-pic::after{background:linear-gradient(0deg,#120d22 0,#120d22 38%,#120d22cc 58%,#120d2200 86%)}
@media (prefers-reduced-motion:reduce){.dk-card{transition:none}.rail{scroll-behavior:auto}:root.dkphoto .dk-pic{transition:none}:root.dkphoto .dk-card:hover .dk-pic{transform:none}}
@media print{.deck{display:none}}
:root.cards .card{margin-top:0}   /* the chart card is pulled 48px over the spread; over the cards it hid the arrows */
</style>"""
rep("</style>", CSS)

rep(""" <div class="brk" id="brk\"""", """ <div class="deck" id="deck" hidden>
  <ul class="rail" id="rail" aria-label="Pages: where the effort went"></ul>
  <div class="dk-nav"><button type="button" id="dkprev" aria-label="Previous card"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg></button><span id="dkdots" style="display:flex"></span><button type="button" id="dknext" aria-label="Next card"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg></button></div>
 </div>
 <div class="brk" id="brk\"""")
rep(""" <p class="hint">Open a page for the full story behind it.</p>""",
    """ <div class="viewbar"><p class="hint" id="hint"></p><span class="seg" id="layout" role="group" aria-label="Layout"></span></div>""")
rep("""nova:(q.get("nova")||q.get("night"))==="1"};""", """nova:(q.get("nova")||q.get("night"))==="1", cards:q.has("cards") ? q.get("cards")==="1" : savedLayout()==="cards",
  photo:q.has("photo") ? q.get("photo")!=="0" : savedStyle()!=="paper"};""")
rep("""let S = {""", """function savedStyle(){ try { return localStorage.getItem("garden-cardstyle"); } catch { return null; } }
let S = {""")

JS_CARDS = """
// ---------------------------------------------------------------- sliding cards (test 2026-12-07)
const rail=$("rail"), dkdots=$("dkdots");
const cards = CATS.map((c,i)=>{
  const li=document.createElement("li"), b=document.createElement("button"); b.type="button"; b.className="dk-card"; b.style.setProperty("--c",c.c);
  b.innerHTML=`<div class="dk-pic"><div class="toon" hidden></div><span class="dk-off"><i></i><span></span></span></div>`+
    `<div class="dk-bd"><h3>${c.label}</h3><p class="dk-tg"></p><p class="dk-was"></p><p class="dk-big"></p><ul class="dk-top"></ul><span class="dk-go">Open the full page</span></div>`;
  b.onclick=()=>openPage(i); li.append(b); rail.append(li); return b;
});
dkdots.innerHTML=CATS.map((c,i)=>`<button type="button" class="dk-dot" data-i="${i}" aria-label="Card ${i+1} of 5: ${c.label}"></button>`).join("");
const railPad=()=>parseFloat(getComputedStyle(rail).paddingLeft)||0;
// want = the card last asked for (arrow, dot, chip, key). Near the end of a wide row the scroll stops early, so the
// nearest-left card is not the one asked for; keep showing the asked one while it is fully in view. A swipe or wheel
// clears it. (WAS: an end-of-row rule that lit the last visible card; clicking dot 3 on desktop lit dot 4.)
let want=-1;
const inView = i => { const r=rail.getBoundingClientRect(), c=cards[i].getBoundingClientRect(); return c.left>=r.left-2 && c.right<=r.right+2; };
function cardAt(){ if (want>=0 && inView(want)) return want;
  const x=rail.scrollLeft; let best=0,d=1e9;
  cards.forEach((b,i)=>{ const dd=Math.abs(b.parentElement.offsetLeft-railPad()-x); if(dd<d){d=dd;best=i;} });
  return best; }
["pointerdown","wheel","touchstart"].forEach(ev=>rail.addEventListener(ev,()=>{want=-1;},{passive:true}));
function goCard(i, focus){ i=Math.max(0,Math.min(cards.length-1,i)); want=i;
  rail.scrollTo({left:cards[i].parentElement.offsetLeft-railPad(), behavior:reduce?"auto":"smooth"});
  if (focus) cards[i].focus({preventScroll:true}); }
function syncDots(){ const n=cardAt();
  dkdots.querySelectorAll("button").forEach((d,i)=>d.setAttribute("aria-current", i===n));
  const end=rail.scrollLeft+rail.clientWidth>=rail.scrollWidth-4;
  $("dkprev").disabled = rail.scrollLeft<=4; $("dknext").disabled = end; }
let dkRaf=0; rail.addEventListener("scroll",()=>{ cancelAnimationFrame(dkRaf); dkRaf=requestAnimationFrame(syncDots); },{passive:true});
$("dkprev").onclick=()=>goCard(cardAt()-1); $("dknext").onclick=()=>goCard(cardAt()+1);
dkdots.onclick=e=>{ const b=e.target.closest("[data-i]"); if(b) goCard(+b.dataset.i); };
rail.addEventListener("keydown",e=>{ const i=cards.indexOf(document.activeElement); if(i<0) return;
  if (e.key==="ArrowRight"||e.key==="ArrowLeft"){ e.preventDefault(); goCard(i+(e.key==="ArrowRight"?1:-1), true); } });
function fillCards(){
  const {segs, share, toon}=cur, basis=S.basis==="min"?"time":"tokens";
  const nTop=Math.max(0,parseInt(getComputedStyle(document.documentElement).getPropertyValue("--dk-items"))||0);
  cards.forEach((b,i)=>{ const c=CATS[i], p=cur.art[i], s=segs[i], pic=b.querySelector(".dk-pic"), tv=pic.querySelector(".toon");
    if (toon){ tv.hidden=false; tv.innerHTML=`<svg viewBox="0 0 120 80" aria-hidden="true">${p.svg}</svg>`; pic.style.backgroundImage="none"; }
    else { tv.hidden=true; tv.innerHTML=""; pic.style.backgroundImage=`url(img/${p.num}.jpg)`; pic.style.backgroundPosition=`${20+i*15}% 50%`; }
    const pct=Math.round(share[i]*100);
    b.querySelector(".dk-off span").textContent=`${pct}% of the ${basis}`;
    b.querySelector(".dk-tg").textContent=`#${c.key} · ${s.items.length} item${s.items.length===1?"":"s"}`;
    b.querySelector(".dk-was").textContent=`${ft(s.tok)} tokens`;
    b.querySelector(".dk-big").textContent=fm(s.min);
    b.querySelector(".dk-top").innerHTML=s.items.slice(0,nTop).map(it=>`<li>${esc(it.title)}</li>`).join("");
    b.setAttribute("aria-label",`${c.label}: ${fm(s.min)}, ${pct} percent of the ${basis}, ${s.items.length} items. Open the full page.`);
    b.classList.toggle("dim", S.tag!=="all" && S.tag!==c.key);
  });
  requestAnimationFrame(syncDots);
}
function layout(){ document.documentElement.classList.toggle("cards",S.cards); document.documentElement.classList.toggle("dkphoto",S.photo); $("spread").hidden=S.cards; $("deck").hidden=!S.cards; $("brk").classList.remove("on");
  $("brkprint").hidden=S.cards; $("hint").textContent = S.cards
    ? "Swipe or use the arrows; open a card for the full story behind it." : "Open a page for the full story behind it."; }
const srcOf = i => S.cards ? cards[i] : pages[i];
"""
rep("""<span><span class="lab">Mode</span>""", """<span><span class="lab">Card style</span><span class="seg" id="cardstyle"></span></span>
   <span><span class="lab">Mode</span>""")
rep("""let S = {""", """function savedLayout(){ try { return localStorage.getItem("garden-layout"); } catch { return null; } }
let S = {""")
rep("""let cur = {};""", JS_CARDS + "\nlet cur = {};")

# the bracket only belongs to the spread; the open/close flight starts from whichever layout is showing
rep("""const el=$("brk"); if (i<0||busy){""", """const el=$("brk"); if (i<0||busy||S.cards){""")
rep("""const c=CATS[i], src=pages[i].getBoundingClientRect(), p=cur.art[i];""",
    """const c=CATS[i], src=srcOf(i).getBoundingClientRect(), p=cur.art[i];""")
rep("""const src=pages[at].getBoundingClientRect();""", """const src=srcOf(at).getBoundingClientRect();""")
rep("""pages[at].focus({preventScroll:true}); busy=false;""", """srcOf(at).focus({preventScroll:true}); busy=false;""")
rep("""  chart(t); index(t);""", """  fillCards();
  chart(t); index(t);""")
# a tag chip in cards mode also slides that card into view
rep("""S.tag=b.dataset.k; render(false);};""",
    """S.tag=b.dataset.k; render(false); if(S.cards&&S.tag!=="all") goCard(CATS.findIndex(c=>c.key===S.tag));};""")
rep("""seg("mode",""", """seg("layout",[["spread","Spread"],["cards","Cards"]],()=>S.cards?"cards":"spread",v=>{S.cards=v==="cards"; try { localStorage.setItem("garden-layout", v); } catch {} layout();render(false);});
seg("cardstyle",[["photo","Photo"],["paper","Paper"]],()=>S.photo?"photo":"paper",v=>{S.photo=v==="photo"; try { localStorage.setItem("garden-cardstyle", v); } catch {} layout();});
seg("mode",""")
rep("""render(true);
</script>""", """layout();
render(true);
</script>""")

(HERE / "mag4.template.html").write_text(s, encoding="utf-8")
print("wrote mag4.template.html")
