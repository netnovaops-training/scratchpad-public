"""Round 4 (Jason 12-07): "a moon walk; that bar graph is too high; shadows and lighting showing the contrast; a fourth
thing: sun glare, a flag pole, moon boots". Main graph becomes a low moon-surface walk: the outage is a crater (bad
goes BELOW the surface, depth = how hard it hit), the fix is a sunlit ridge climbing out, each work moment is a boot
print at its real time, the wait is a faint trail, and the flag pole stands at the pull request. Sun glare top left
sets the light: lit faces left, shadows fall right. Landing pad moves to the alternatives; asteroid strike is dropped."""
import pathlib

p = pathlib.Path(__file__).with_name("index.template.html")
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep(".art.big{height:250px}", ".art.big{height:190px}")
rep("@media(max-width:700px){.alts{grid-template-columns:1fr}.art.big{height:220px}}",
    "@media(max-width:700px){.alts{grid-template-columns:1fr}.art.big{height:170px}}")
rep("<p class=\"note\">True time scale, 28 November to 7 December. Purple is the bad energy, orange is the fix pushing back, gold is the waiting run to the landing pad. Bar height shows how hard each phase hit.</p>",
    "<p class=\"note\">A moon walk on a true time scale, 28 November to 7 December. Trouble digs a crater below the surface, the fix climbs out into the sun, each boot print is a work session at its real time, and the flag marks the pull request.</p>")
a0 = s.index('<div class="art big" id="artA"')
a1 = s.index('</div>', a0) + 6
s = s[:a0] + '<div class="art big" id="artA" role="img" aria-label="Moon surface from 28 November to 7 December: a deep purple-shadowed crater from 28 November to 2 December, a sunlit orange ridge climbing out on 2 and 3 December, six boot prints at the work sessions, a faint trail through the wait, and a flag at 7 December for pull request 1."></div>' + s[a1:]
rep('<div class="keys"><span><i style="background:#9b3cff"></i>Invites broken (bad energy)</span><span><i style="background:#ff7a1a"></i>The push (the fix)</span><span><i style="background:#ffd166"></i>Waiting on the phone check</span></div>',
    '<div class="keys"><span><i style="background:#5b2a9e"></i>Crater: invites broken</span><span><i style="background:#ff8a3d"></i>Sunlit ridge: the fix</span><span><i style="background:#ffd166"></i>Boot prints: work sessions</span><span><i style="background:#e9e6ff"></i>Flag: pull request</span></div>')
rep('<div class="alt"><h3>Direction B: asteroid strike</h3><p class="note">The outage is a field of purple rocks; the fix smashes through in orange; gold dust trails to the end.</p><div class="art small" id="artB" role="img" aria-label="Same phases drawn as asteroids, an impact and a dust trail."></div></div>',
    '<div class="alt"><h3>Earlier idea: landing pad</h3><p class="note">Purple storm, orange hero push, gold beacons to the pad.</p><div class="art small" id="artB" role="img" aria-label="Same phases as an energy storm, a hero push and beacons to a landing pad."></div></div>')
rep('<div class="alt"><h3>Direction C: eclipse</h3>', '<div class="alt"><h3>Earlier idea: eclipse</h3>')

# moon walk drawer; the old landing pad drawer (drawA) now fills the small artB box
rep('const ARTS=[["artA",drawA],["artB",drawB],["artC",drawC]]', r'''// work moments from the ticket history (local time), each one a boot print
const WORK=[[12,2,19.08],[12,2,22.3],[12,3,9.42],[12,3,9.67],[12,6,19.08],[12,7,5.28]];
function drawM(el){const W=el.clientWidth,H=el.clientHeight,m=14,hz=Math.round(H*.5),gb=H-24,X=d=>m+DAY(d)/SPAN*(W-2*m),Xh=([mo,d,h])=>m+(DAY([mo,d])+h/24)/SPAN*(W-2*m),r=rnd(3);let g="";
 const [n,p,w]=PH;
 g+=`<defs><linearGradient id="mSky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#05060f"/><stop offset="1" stop-color="#151935"/></linearGradient>
 <linearGradient id="mGround" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#b9bccb"/><stop offset=".25" stop-color="#7d8194"/><stop offset="1" stop-color="#3a3d4f"/></linearGradient>
 <radialGradient id="mGlare" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#ffffff"/><stop offset=".18" stop-color="#fff6d8" stop-opacity=".9"/><stop offset="1" stop-color="#fff6d8" stop-opacity="0"/></radialGradient>
 <linearGradient id="mPit" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#140a2e"/><stop offset=".55" stop-color="#3b1d73"/><stop offset="1" stop-color="#a98bd8"/></linearGradient>
 <linearGradient id="mRidge" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ffd2a1"/><stop offset=".5" stop-color="#ff8a3d"/><stop offset="1" stop-color="#7a3410"/></linearGradient></defs>`;
 g+=`<rect class="sky" x="0" y="0" width="${W}" height="${hz+2}" fill="url(#mSky)"/>`;
 for(let i=0;i<40;i++)g+=`<circle class="spark" cx="${(r()*W).toFixed(1)}" cy="${(r()*hz*.95).toFixed(1)}" r="${(.3+r()*.7).toFixed(2)}" fill="#fff" opacity="${(.2+r()*.6).toFixed(2)}"/>`;
 // sun glare, top left: the light source for every shadow below
 g+=`<circle class="flare" cx="${m+26}" cy="18" r="46" fill="url(#mGlare)"/><path class="spark" d="M${m+26} -10V46M${m-6} 18H${m+58}" stroke="#fff6d8" stroke-width="1" opacity=".6"/>`;
 // ground
 g+=`<rect class="ground" x="0" y="${hz}" width="${W}" height="${H-hz}" fill="url(#mGround)"/><line x1="0" x2="${W}" y1="${hz}" y2="${hz}" stroke="#e7e9f5" stroke-width="1.2" opacity=".8"/>`;
 // crater = the outage, dug below the surface; depth = how hard it hit
 const x0=X(n.a),x1=X(n.b),dep=(gb-hz-6)*n.force;
 g+=`<path class="neg" d="M${x0} ${hz}C${x0+(x1-x0)*.15} ${hz+dep} ${x1-(x1-x0)*.2} ${hz+dep} ${x1} ${hz}Z" fill="url(#mPit)"/>`;
 g+=`<path d="M${x0} ${hz}C${x0+(x1-x0)*.15} ${hz+dep} ${x1-(x1-x0)*.2} ${hz+dep} ${x1} ${hz}" fill="none" stroke="#d9ccff" stroke-width="1.2" opacity=".55"/>`;
 g+=`<path d="M${x0-6} ${hz}q6 -5 12 0M${x1-6} ${hz}q8 -7 16 0" fill="none" stroke="#f4f2ff" stroke-width="2"/>`;
 // sunlit ridge = the fix, climbing out of the crater; lit face left, shadow right
 const xp0=X(p.a),xp1=X(p.b),hR=(hz-26)*.55;
 g+=`<path class="pos" d="M${xp0-4} ${hz}L${xp0+(xp1-xp0)*.45} ${hz-hR}L${xp1+6} ${hz}Z" fill="url(#mRidge)"/>`;
 g+=`<path d="M${xp1+6} ${hz}L${xp1+6+hR*1.6} ${hz+5}L${xp0+(xp1-xp0)*.45+hR*1.1} ${hz+3}Z" fill="#1b1d2b" opacity=".55"/>`;
 // faint trail through the wait
 g+=`<path class="wait" d="M${xp1+8} ${hz+12}L${X(w.b)-24} ${hz+12}" stroke="#ffd166" stroke-width="1.2" stroke-dasharray="2 7" opacity=".7"/>`;
 // moon boots: one print per work session, with its short shadow to the right
 WORK.forEach(([mo,d,h],i)=>{const x=Xh([mo,d,h]),y=hz+(i%2?16:9);g+=`<ellipse cx="${x+2.5}" cy="${y+1.5}" rx="5" ry="2.6" fill="#1b1d2b" opacity=".5"/><ellipse class="boot" cx="${x}" cy="${y}" rx="5" ry="2.6" fill="#ffd166" stroke="#7a5a00" stroke-width=".8"/>`});
 // flag pole at the pull request, long shadow to the right
 const fx=X(w.b)-14,fh=hz-14;g+=`<path d="M${fx} ${hz}L${fx+fh*1.4} ${hz+8}" stroke="#1b1d2b" stroke-width="2" opacity=".55"/><line x1="${fx}" x2="${fx}" y1="${hz}" y2="${hz-fh}" stroke="#e9e6ff" stroke-width="2"/><path class="pos" d="M${fx} ${hz-fh}h-26l5 7l-5 7h26z" fill="#ff8a3d"/>`;
 g+=`<text class="lbl" x="${fx-30}" y="${hz-fh+11}" text-anchor="end" style="fill:#e9e6ff">PR #1</text><text class="lbl" x="${(x0+x1)/2}" y="${hz-8}" text-anchor="middle" style="fill:#e9e6ff">~4 days down</text>`;
 // date ticks along the bottom of the ground
 g+=TICKS.filter((t,i)=>W>=520||i%2===0||i===TICKS.length-1).map(([d,l])=>{const x=X(d);return `<text x="${x}" y="${H-7}" text-anchor="${x<m+20?"start":x>W-m-20?"end":"middle"}" style="fill:#eceafe">${l}</text>`}).join("");
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}">${DEFS}${g}</svg>`}
const ARTS=[["artA",drawM],["artB",drawA],["artC",drawC]]''')
# ink saver: the moon scene becomes outlines too (sky and ground white)
rep(":root[data-ink] .art svg .flare,:root[data-ink] .art svg .spark{display:none}",
    ":root[data-ink] .art svg .flare,:root[data-ink] .art svg .spark{display:none}\n:root[data-ink] .art svg .sky{stroke:none!important}\n:root[data-ink] .art svg text{fill:#000!important}")
rep("@media(prefers-reduced-motion:no-preference){.art.big .pos,.art.big .hero{animation:push 1.1s ease-out both}",
    "@media(prefers-reduced-motion:no-preference){.art.big .boot{animation:push .5s ease-out both}")
p.write_text(s, encoding="utf-8")
print("ok")
