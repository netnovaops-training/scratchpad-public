"""12-20 Jason (relax, hurricane screenshot): "The forground branches don't move at all especially during hurricanes
and the lilies should look like it's being tugged" + "it looks streaky" (brick streaks on windy water).
Runs ON THE NUC: python3 - <root> [<root> ...]   root = folder holding living/ and addons/ (or living/addons/).
1. living-shader.js wv(): the ripple normals came from value-noise gradients on a 30x90 grid = brick-shaped cells in
   rows. Now four slanted sine trains, all drifting +x with the wind, bent by a slow low-frequency warp (no grid).
2. living-shader.js: ivy pads (land with water both left and right = in the pond) are tugged: drift with the wind,
   bob, more in gales; colour and water edge move together so the whole pad moves.
3. hang add-on: branches + hanging items lean and gust with sky.wind (per-frame transform on top of the CSS sway).
Idempotent (marker "12-20 tug"). Reduced motion: the add-on loop does not run.
"""
import sys, os

def rw(path, fn):
    with open(path, "r+", encoding="utf-8") as f:
        s = f.read(); t = fn(s)
        if t != s: f.seek(0); f.write(t); f.truncate(); print("patched", path)
        else: print("unchanged", path)

OLD_WV_HEAD = "float wv(vec2 p){float dp=clamp((p.y-WTOP)/(1.-WTOP),0.,1.);vec2 q=vec2(p.x*ASP,p.y)*mix(2.6,1.,dp);\n"
NEW_WV = (OLD_WV_HEAD +
 " vec2 w=vec2(n(q*vec2(4.,11.)-vec2(T*(.12+.3*WIND),0.)),n(q*vec2(5.,13.)+vec2(7.1-T*(.1+.25*WIND),3.3)))-.5;   // 12-20 tug: slow warp, no grid\n"
 " return (.25+WIND)*(sin(q.y*90.+q.x*20.+w.x*5.-T*(1.5+2.*WIND))*.5+sin(q.y*140.+q.x*28.+w.y*6.-T*2.3)*.3\n"
 "  +(sin(q.y*67.+q.x*43.+w.y*4.-T*(1.1+1.6*WIND))*.5+sin(q.y*118.+q.x*61.+w.x*7.-T*(1.7+1.9*WIND))*.35)*(.4+WIND)*.55)\n"
 "  +RAIN*.7*(n2(q*160.+T*3.)-.5);}\n")

def shader(s):
    if "12-20 tug" in s: return s
    i = s.index(OLD_WV_HEAD); j = s.index("vec2 nr(vec2 p)", i)
    s = s[:i] + NEW_WV + s[j:]
    if "float n2(" not in s:   # live copies before the streak patch
        s = s.replace("float wv(vec2 p)", "float n2(vec2 p){return .5*(n(p)+n(mat2(.8,-.6,.6,.8)*p*1.37+vec2(17.3,5.1)));}\nfloat wv(vec2 p)", 1)
    a = "  float hw=smoothstep(.5,1.,WIND);"
    k = s.index(a); e = s.index("\n", k) + 1
    s = s[:e] + ("  // 12-20 tug: ivy pads (water both sides = in the pond) drift with the wind, bob, lean further in gales\n"
                 "  float pz=min(texture2D(Wt,p-o3).a,texture2D(Wt,p+o3).a)*step(WTOP,p.y)*(1.-FROZEN);\n"
                 "  vec2 pt=vec2((.35+.65*WIND)*(.6*sin(T*(.7+1.2*WIND)+p.x*31.+p.y*17.)+.4*sin(T*(1.9+2.*WIND)+p.y*53.))+.5*WIND*WIND,\n"
                 "   .35*(.3+.7*WIND)*sin(T*(1.1+1.4*WIND)+p.x*23.))*(1.2+2.2*WIND)/1536.*pz;\n") + s[e:]
    s = s.replace("vec3 cs=texture2D(B,p+so).rgb,cw=texture2D(B,p+wo).rgb;", "vec3 cs=texture2D(B,p+so+pt).rgb,cw=texture2D(B,p+wo+pt).rgb;", 1)
    c = "  c*=1.+.06*gust*fo*(1.-FROZEN);"
    k = s.index(c)
    s = s[:k] + "  if(pz>.001)c=mix(c,texture2D(B,p+pt).rgb,pz*(1.-fo));\n" + s[k:]
    s = s.replace("c=mix(c,cw,wa*texture2D(Wt,p+wo).a);", "c=mix(c,cw,mix(wa,texture2D(Wt,p+pt).a*(1.-FROZEN),pz)*texture2D(Wt,p+wo+pt).a);", 1)
    assert s.count("+pt") >= 5, "anchor missing"
    return s

HANG = """  // 12-20 tug (Jason "the foreground branches don't move at all especially during hurricanes"): branches and
  // hanging items lean with the wind (+x, like the clouds) and gust on top of their CSS sway; per frame, transform only.
  (function wind() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let els = [], seen = 0, idle = false;
    const tick = now => {
      requestAnimationFrame(tick);
      if (now - seen > 2000) { seen = now; els = [...document.querySelectorAll(".addon-hang .hang-branch, .addon-hang .hang-branch > .hang-item")]; }
      const s = window.gardenSky || {}, W = Math.min(1.3, (s.wind || 0) + .3 * (s.gale || 0)), T = now / 1000;
      if (W < .03) { if (!idle) { els.forEach(e => e.style.transform = ""); idle = true; } return; }
      idle = false;
      els.forEach((e, i) => {
        const it = e.classList.contains("hang-item"), k = it ? 2.2 : 1, f = .6 + 1.2 * W;
        const a = -(k * (.4 + 3.2 * W * W) + k * (.3 + 2.6 * W) * (.7 * Math.sin(T * f + i * 1.7) + .3 * Math.sin(T * f * 2.9 + i)) + (it ? .8 * W * Math.sin(T * (4 + 3 * W) + i * 2.3) : 0));
        e.style.transform = `rotate(${a.toFixed(2)}deg)`;
      });
    };
    requestAnimationFrame(tick);
  })();
"""

def hang(s):
    if "12-20 tug" in s: return s
    a = "  start(80);\n})();"
    assert a in s
    return s.replace(a, "  start(80);\n" + HANG + "})();", 1)

def css(s):
    return s.replace("will-change: rotate;", "will-change: rotate, transform;")

for root in sys.argv[1:]:
    liv = os.path.join(root, "living") if os.path.isdir(os.path.join(root, "living")) else root
    rw(os.path.join(liv, "living-shader.js"), shader)
    ad = os.path.join(root, "addons") if os.path.isdir(os.path.join(root, "addons")) else os.path.join(liv, "addons")
    h = os.path.join(ad, "hang")
    if os.path.isdir(h):
        rw(os.path.join(h, "addon.js"), hang); rw(os.path.join(h, "addon.css"), css)
    else: print("no hang add-on under", root)
