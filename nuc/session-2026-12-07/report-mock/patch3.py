"""Round 3 of the #1060 report mock (Jason 12-07): 8 badges (5 earned, 1 to improve, 2 bad), chapters newest first,
a sci-fi battle graph (orange hero vs purple energy, gold beacons to a landing pad) with two other directions to pick
from, and a black-and-white ink-saver view in the same layout."""
import pathlib

p = pathlib.Path(__file__).with_name("index.template.html")
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


# --- 8 badges
start = s.index("const P=[\n{i:\"shield\"")
end = s.index("];", start) + 2
s = s[:start] + '''const P=[
{i:"check",s:"good",v:"143 / 0",l:"Auth tests pass / fail (was 138 / 5)",h:"#sec"},
{i:"route",s:"good",v:"8 routes",l:"Checked against live, 1 fixed",h:"#ch-sandbox"},
{i:"eye",s:"good",v:"0 calls",l:"To Google from sign-in (was every visit)",h:"#sec"},
{i:"gauge",s:"good",v:"100",l:"Page speed score",h:"#spd"},
{i:"person",s:"good",v:"100",l:"Accessibility score",h:"#spd"},
{i:"loop",s:"meh",v:"~0.8 s",l:"Lost to an extra redirect",h:"#spd"},
{i:"search",s:"bad",v:"54",l:"SEO score",h:"#spd"},
{i:"user",s:"bad",v:"1 left",l:"Guest test account still live",h:"#sec"}];''' + s[end:]
rep(".patches{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));", ".patches{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));")
rep("@media(max-width:520px){.patches{grid-template-columns:repeat(3,minmax(0,1fr))}.patch svg{width:72px;height:72px}}",
    "@media(max-width:520px){.patches{grid-template-columns:repeat(4,minmax(0,1fr));gap:14px 4px}.patch svg{width:62px;height:62px}.patch span{font-size:12.5px}}")
rep('<span><em class="good" style="font-style:normal;font-weight:600">Earned</em> went well</span>',
    '<span><em class="good" style="font-style:normal;font-weight:600">Earned</em> went well</span>')

# --- chapters newest first (Jason: the work usually reads newest to oldest)
rep('document.getElementById("chapters").innerHTML=CH.map(', 'document.getElementById("chapters").innerHTML=CH.slice().reverse().map(')
rep('<h2 id="story">How it went</h2>', '<h2 id="story">How it went</h2>\n<p class="note">Newest first.</p>')

# --- battle graph: CSS
rep('''.track{position:relative;height:30px;margin:14px 0 8px;border-radius:8px;background:var(--lavsoft)}''',
    '''.art{position:relative;margin:10px 0 4px}
.art svg{display:block;width:100%;height:100%}
.art.big{height:250px}.art.small{height:150px}
.alts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:18px}
.alt{border:1px solid var(--line);border-radius:14px;padding:12px 14px}
.alt h3{font-size:16px}
.art text{font:13px Archivo,Arial,sans-serif;fill:var(--dim)}
.art .lbl{fill:var(--ink);font-weight:600}
@media(max-width:700px){.alts{grid-template-columns:1fr}.art.big{height:220px}}''')
rep('''<h2 id="bl">The battle line</h2>
<p class="note">True time scale, 28 November to 7 December.</p>''',
    '''<h2 id="bl">The battle line</h2>
<p class="note">True time scale, 28 November to 7 December. Purple is the bad energy, orange is the fix pushing back, gold is the waiting run to the landing pad. Bar height shows how hard each phase hit.</p>''')
s = s.replace(s[s.index('<div class="track" id="track"'):s.index('</section>', s.index('<div class="track" id="track"'))],
'''<div class="art big" id="artA" role="img" aria-label="Purple energy storm from 28 November to 2 December, an orange hero bar pushing it back on 2 and 3 December, then gold beacon lights to a landing pad on 7 December."></div>
<div class="keys"><span><i style="background:#9b3cff"></i>Invites broken (bad energy)</span><span><i style="background:#ff7a1a"></i>The push (the fix)</span><span><i style="background:#ffd166"></i>Waiting on the phone check</span></div>
<div class="alts">
<div class="alt"><h3>Direction B: asteroid strike</h3><p class="note">The outage is a field of purple rocks; the fix smashes through in orange; gold dust trails to the end.</p><div class="art small" id="artB" role="img" aria-label="Same phases drawn as asteroids, an impact and a dust trail."></div></div>
<div class="alt"><h3>Direction C: eclipse</h3><p class="note">Each phase is a body sized by how long it lasted; the fix outshines the dark one.</p><div class="art small" id="artC" role="img" aria-label="Same phases drawn as a dark eclipsed moon, a flaring orange sun and a gold crescent."></div></div>
</div>
''')

# --- battle graph: JS (replaces the old track renderer)
start = s.index("const SEG=[")
end = s.index("\n", s.index('document.getElementById("track").innerHTML'))
end = s.index("\n", end + 1)  # the tick line continues onto the next line
s = s[:start] + r'''// Phases on a true time axis. k: neg = bad energy, pos = the fix, wait = waiting. force = bar height 0..1 (how hard it hit).
const PH=[{k:"neg",a:[11,28],b:[12,2],force:.62},{k:"pos",a:[12,2],b:[12,3],force:1},{k:"wait",a:[12,3],b:[12,7],force:.28}];
const DAY=d=>(Date.UTC(2026,d[0]-1,d[1])-D0)/864e5;
const TICKS=[[[11,28],"Nov 28"],[[11,30],"Nov 30"],[[12,2],"Dec 2"],[[12,4],"Dec 4"],[[12,7],"Dec 7"]];
const rnd=seed=>()=>(seed=seed*16807%2147483647)/2147483647;
const DEFS=`<defs><linearGradient id="gNeg" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#2a0b5e"/><stop offset=".6" stop-color="#7b2cff"/><stop offset="1" stop-color="#e07bff"/></linearGradient>
<linearGradient id="gPos" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#c2410c"/><stop offset="1" stop-color="#ffb347"/></linearGradient>
<radialGradient id="gFlare"><stop offset="0" stop-color="#fff7d6"/><stop offset=".35" stop-color="#ffb347" stop-opacity=".9"/><stop offset="1" stop-color="#ff7a1a" stop-opacity="0"/></radialGradient>
<radialGradient id="gSun"><stop offset="0" stop-color="#fff1c2"/><stop offset=".55" stop-color="#ff9a2e"/><stop offset="1" stop-color="#e2550a"/></radialGradient>
<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="2.2" height="6" fill="#000"/></pattern></defs>`;
function axis(W,H,m,base){return `<line x1="${m}" x2="${W-m}" y1="${base}" y2="${base}" stroke="var(--line)" stroke-width="1.5"/>`
 +TICKS.filter((t,i)=>W>=520||i%2===0||i===TICKS.length-1).map(([d,l])=>{const x=m+DAY(d)/SPAN*(W-2*m);return `<line x1="${x}" x2="${x}" y1="${base}" y2="${base+6}" stroke="var(--dim)"/><text x="${x}" y="${base+22}" text-anchor="${x<m+20?"start":x>W-m-20?"end":"middle"}">${l}</text>`}).join("")}
function drawA(el){const W=el.clientWidth,H=el.clientHeight,m=14,base=H-34,top=24,X=d=>m+DAY(d)/SPAN*(W-2*m),r=rnd(7);let g="";
 // faint flight-deck grid
 for(let i=1;i<5;i++)g+=`<line x1="${m}" x2="${W-m}" y1="${base-i*(base-top)/5}" y2="${base-i*(base-top)/5}" stroke="var(--line)" stroke-dasharray="2 6"/>`;
 const [n,p,w]=PH,hN=(base-top)*n.force,hP=(base-top)*p.force;
 // purple energy storm: jagged crest
 let x0=X(n.a),x1=X(n.b),pts=[`${x0},${base}`];for(let x=x0;x<=x1;x+=Math.max(6,(x1-x0)/26))pts.push(`${x.toFixed(1)},${(base-hN+r()*hN*.28).toFixed(1)}`);pts.push(`${x1},${base-hN*.9}`,`${x1},${base}`);
 g+=`<polygon class="neg" points="${pts.join(" ")}" fill="url(#gNeg)"/>`;
 for(let i=0;i<14;i++){const x=x0+r()*(x1-x0),y=base-hN*(.2+r()*.8);g+=`<path class="spark" d="M${x} ${y}l${4+r()*6} ${-6-r()*8}l-3 1l5 -9" stroke="#f1b6ff" stroke-width="1.2" fill="none" opacity=".7"/>`}
 // orange hero push, flare where it meets the storm
 const xp0=X(p.a),xp1=X(p.b);g+=`<rect class="pos" x="${xp0}" y="${base-hP}" width="${xp1-xp0}" height="${hP}" rx="4" fill="url(#gPos)"/>`;
 g+=`<circle class="flare" cx="${xp0}" cy="${base-hN*.75}" r="${Math.min(46,hP*.35)}" fill="url(#gFlare)"/>`;
 // the hero: a small craft riding the top of the push
 const hx=xp1-4,hy=base-hP-12;g+=`<g class="hero" transform="translate(${hx} ${hy})"><path d="M0 0l-22 -7l4 7l-4 7z" fill="#ffd9a8" stroke="#ff7a1a" stroke-width="1.5"/><path d="M-22 -3l-12 3l12 3z" fill="#ff7a1a"/></g>`;
 // gold beacons to a landing pad
 const xw0=X(w.a),xw1=X(w.b),hw=(base-top)*w.force;for(let i=0;i<=10;i++){const x=xw0+(xw1-xw0-34)*i/10,h=hw*(.35+.65*i/10);g+=`<rect class="wait" x="${x}" y="${base-h}" width="4" height="${h}" rx="2" fill="#ffd166" opacity="${.45+.5*i/10}"/>`}
 g+=`<path class="pad" d="M${xw1-32} ${base}l6 -12h28l6 12z" fill="var(--lavsoft)" stroke="#ffd166" stroke-width="1.5"/><circle cx="${xw1-20}" cy="${base-16}" r="2.5" fill="#ffd166"/><circle cx="${xw1-6}" cy="${base-16}" r="2.5" fill="#ffd166"/>`;
 g+=`<text class="lbl" x="${(x0+x1)/2}" y="${Math.max(14,base-hN-10)}" text-anchor="middle">~4 days down</text><text class="lbl" x="${xw1-18}" y="${base-24}" text-anchor="end">PR #1</text>`;
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}">${DEFS}${g}${axis(W,H,m,base)}</svg>`}
function drawB(el){const W=el.clientWidth,H=el.clientHeight,m=10,base=H-30,X=d=>m+DAY(d)/SPAN*(W-2*m),r=rnd(11);let g="";const [n,p,w]=PH;
 for(let i=0;i<22;i++){const x=X(n.a)+8+r()*(X(n.b)-X(n.a)-16),y=base-10-r()*(base-30),R=4+r()*11,k=7;let d="";for(let j=0;j<k;j++){const a=j/k*6.283,rr=R*(.75+r()*.35);d+=(j?"L":"M")+(x+Math.cos(a)*rr).toFixed(1)+" "+(y+Math.sin(a)*rr).toFixed(1)}g+=`<path class="neg" d="${d}Z" fill="#5b21b6" stroke="#c084fc" stroke-width="1"/>`}
 const xi=X(p.a);g+=`<path class="pos" d="M${xi-30} ${base-20}L${X(p.b)+6} ${base-(base-20)*.85}" stroke="#ff7a1a" stroke-width="6" stroke-linecap="round"/><circle class="flare" cx="${xi}" cy="${base-(base-20)*.45}" r="26" fill="url(#gFlare)"/>`;
 for(let i=0;i<40;i++){const x=X(w.a)+r()*(X(w.b)-X(w.a)),y=base-4-r()*(base-30)*.35;g+=`<circle class="wait" cx="${x}" cy="${y}" r="${.8+r()*1.6}" fill="#ffd166" opacity="${.4+r()*.6}"/>`}
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}">${DEFS}${g}${axis(W,H,m,base)}</svg>`}
function drawC(el){const W=el.clientWidth,H=el.clientHeight,m=10,base=H-30,X=d=>m+DAY(d)/SPAN*(W-2*m);let g="";const [n,p,w]=PH,cy=(base)/2+4,R=d=>Math.min(cy-6,10+Math.sqrt(d)*14);
 const cN=(X(n.a)+X(n.b))/2,cP=(X(p.a)+X(p.b))/2,cW=(X(w.a)+X(w.b))/2,rN=R(4),rP=R(1)*1.25,rW=R(4)*.8;
 g+=`<circle class="neg" cx="${cN}" cy="${cy}" r="${rN+5}" fill="none" stroke="#9b3cff" stroke-width="3" opacity=".7"/><circle class="neg" cx="${cN}" cy="${cy}" r="${rN}" fill="#1a0f3a" stroke="#c084fc"/>`;
 for(let i=0;i<12;i++){const a=i/12*6.283;g+=`<line class="pos" x1="${cP+Math.cos(a)*(rP+3)}" y1="${cy+Math.sin(a)*(rP+3)}" x2="${cP+Math.cos(a)*(rP+11)}" y2="${cy+Math.sin(a)*(rP+11)}" stroke="#ff9a2e" stroke-width="2.5" stroke-linecap="round"/>`}
 g+=`<circle class="pos" cx="${cP}" cy="${cy}" r="${rP}" fill="url(#gSun)"/>`;
 g+=`<path class="wait" d="M${cW} ${cy-rW}a${rW} ${rW} 0 1 1 0 ${2*rW}a${rW*.72} ${rW} 0 1 0 0 ${-2*rW}z" fill="#ffd166"/>`;
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}">${DEFS}${g}${axis(W,H,m,base)}</svg>`}
const ARTS=[["artA",drawA],["artB",drawB],["artC",drawC]].map(([id,f])=>[document.getElementById(id),f]);
const artRO=new ResizeObserver(()=>ARTS.forEach(([el,f])=>f(el)));ARTS.forEach(([el])=>artRO.observe(el));''' + s[end:]
rep("@media(prefers-reduced-motion:no-preference){.seg{animation:grow .9s ease-out both}@keyframes grow{from{clip-path:inset(0 100% 0 0)}}}",
    "@media(prefers-reduced-motion:no-preference){.art.big .pos,.art.big .hero{animation:push 1.1s ease-out both}@keyframes push{from{opacity:0;transform:translateX(-24px)}}}")

# --- black-and-white ink saver, same layout (Jason: save ink and toner, easy to read)
rep('<p class="status" role="status">', '<p class="tools"><button type="button" id="ink" aria-pressed="false">Black-and-white print view</button></p>\n<p class="status" role="status">')
rep("/* stars: fine, sparse, still;", '''.tools{margin:0 0 6px}
#ink{min-height:44px;padding:0 16px;border-radius:12px;border:1.5px solid var(--ink);background:transparent;color:var(--ink);font:600 15px Archivo,Arial,sans-serif;cursor:pointer}
#ink[aria-pressed=true]{background:#000;color:#fff;border-color:#000}
/* ink saver: white paper, black outlines, no fills or stars; layout untouched */
:root[data-ink]{color-scheme:light;--bg:#fff;--panel:#fff;--ink:#000;--dim:#2b2b2b;--line:#000;--lav:#000;--lavsoft:#fff;--coral:#000;--mint:#000;--gold:#000}
:root[data-ink] .sky{display:none}
:root[data-ink] .patch svg circle:first-child{fill:none}
:root[data-ink] em.good,:root[data-ink] em.meh,:root[data-ink] em.bad,:root[data-ink] em.info{background:none;border:1px solid #000;color:#000}
:root[data-ink] em.bad{border-width:2px}
:root[data-ink] .art svg :is(path,rect,polygon,circle):not(.flare){fill:#fff!important;stroke:#000!important;stroke-width:1.2px}
:root[data-ink] .art svg .neg{fill:url(#hatch)!important}
:root[data-ink] .art svg .flare,:root[data-ink] .art svg .spark{display:none}
:root[data-ink] .keys i{border:1px solid #000;background:#fff!important}
:root[data-ink] figure img{filter:grayscale(1) contrast(1.1)}
:root[data-ink] .btn{background:#fff;color:#000;border:1.5px solid #000}
:root[data-ink] .status i{background:#000}
/* stars: fine, sparse, still;''')
rep("// a still, sparse starfield:", '''const ink=document.getElementById("ink");
ink.addEventListener("click",()=>{const on=ink.getAttribute("aria-pressed")!=="true";ink.setAttribute("aria-pressed",String(on));
 if(on)document.documentElement.setAttribute("data-ink","");else document.documentElement.removeAttribute("data-ink")});
// a still, sparse starfield:''')
p.write_text(s, encoding="utf-8")
print("ok", len(s))
