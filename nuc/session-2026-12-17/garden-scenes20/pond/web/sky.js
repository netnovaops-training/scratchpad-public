/* sky.js - Garden Live living weather (12-17, Jason: "windy and make its own reflections ... any moon or sun ... a TOD
   or night and moon phase reflect off any water ... effects last in the next and fade ... wet land after a rain and
   stay after 20 mins of rain ... blend together like real weather" + "plants sway in the wind in heavy sway days").

   What it does (no extra video, no GPU job: the phone draws it):
   - .glb canvas (under the CSS tints) redraws the still with plants swaying (strong on windy days, a faint rustle
     otherwise), water rippling outside the video tiles, and wet ground: darker earth plus puddles that mirror the
     sky. Inside the video tiles the water is left see-through so the VACE clip shows.
   - .gll canvas (screen-blended above the tints) adds light: a sun glitter path on the water and puddles when the sun
     is up and the sky is clear, warm when the sun is low; at night a moon reflection in the moon's real phase.
   - Weather never switches hard: wind, cloud and rain ease toward their target (1.5 / 4 / 0.75 min), and "wetness"
     builds while it rains (full after 20 min) then dries over ~25-45 min (faster in sun). Saved in localStorage, so a
     reload keeps the wet ground.
   - Live weather (default): the same /home/wx feed and saved place as /home, every 10 min; real sun, moon and phase
     for that place and time (math from SunCalc, BSD-2-Clause, (c) Vladimir Agafonkin). Pressing a Time or Weather
     button pins that choice (Live off). "Fast-forward a rain day" plays ~75 weather minutes in ~75 seconds.
   Camera heading is unknown, so the picture is treated as facing south: east = left, west = right; a sun or moon
   behind the viewer gives no glint. Reduced motion: drawn still (no sway, no ripples), redrawn every few seconds.
   Outcome: written 2026-12-17; see sky_check.py for the Playwright check. */
function gardenSkyStart() {
  const sc = window.gardenScene, body = document.body, stage = document.querySelector(".stage");
  const glb = stage && stage.querySelector(".glb"), gll = stage && stage.querySelector(".gll");
  const still = stage && stage.querySelector(".base"), out = document.getElementById("sky");
  if (!sc || !glb || !gll) return;
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- sun and moon (SunCalc formulas, trimmed) ---------------------------------------------------------------------
  const rad = Math.PI / 180, e = rad * 23.4397;
  const days = d => d / 864e5 - 0.5 + 2440588 - 2451545;
  const ra = (l, b) => Math.atan2(Math.sin(l) * Math.cos(e) - Math.tan(b) * Math.sin(e), Math.cos(l));
  const dec = (l, b) => Math.asin(Math.sin(b) * Math.cos(e) + Math.cos(b) * Math.sin(e) * Math.sin(l));
  function sunC(d) {
    const M = rad * (357.5291 + 0.98560028 * d);
    const L = M + rad * (1.9148 * Math.sin(M) + 0.02 * Math.sin(2 * M) + 0.0003 * Math.sin(3 * M)) + rad * 102.9372 + Math.PI;
    return { dec: dec(L, 0), ra: ra(L, 0) };
  }
  function moonC(d) {
    const L = rad * (218.316 + 13.176396 * d), M = rad * (134.963 + 13.064993 * d), F = rad * (93.272 + 13.229350 * d);
    const l = L + rad * 6.289 * Math.sin(M), b = rad * 5.128 * Math.sin(F);
    return { ra: ra(l, b), dec: dec(l, b), dist: 385001 - 20905 * Math.cos(M) };
  }
  function pos(c, d, lat, lng) {            // azimuth from south (west +), altitude, radians
    const H = rad * (280.16 + 360.9856235 * d) - rad * -lng - c.ra, phi = rad * lat;
    return { az: Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(phi) - Math.tan(c.dec) * Math.cos(phi)),
             alt: Math.asin(Math.sin(phi) * Math.sin(c.dec) + Math.cos(phi) * Math.cos(c.dec) * Math.cos(H)) };
  }
  function moonPhase(d) {                   // fraction lit 0..1, waxing true/false
    const s = sunC(d), m = moonC(d), sd = 149598000;
    const phi = Math.acos(Math.sin(s.dec) * Math.sin(m.dec) + Math.cos(s.dec) * Math.cos(m.dec) * Math.cos(s.ra - m.ra));
    const inc = Math.atan2(sd * Math.sin(phi), m.dist - sd * Math.cos(phi));
    const ang = Math.atan2(Math.cos(s.dec) * Math.sin(s.ra - m.ra),
      Math.sin(s.dec) * Math.cos(m.dec) - Math.cos(s.dec) * Math.sin(m.dec) * Math.cos(s.ra - m.ra));
    return { f: (1 + Math.cos(inc)) / 2, waxing: ang < 0 };
  }
  const PHASE = f => f < .04 ? "new" : f < .35 ? "crescent" : f < .65 ? "half" : f < .96 ? "gibbous" : "full";

  // ---- weather state: targets, eased current values, wetness ------------------------------------------------------
  const TGT = {                             // button / feed word -> wind, cloud, rain targets (0..1)
    sun: [.15, .08, 0], partly: [.25, .45, 0], cloudy: [.25, .85, 0], calm: [.03, .3, 0],
    breeze: [.45, .3, 0], wind: [.85, .45, 0], rain: [.4, .92, 1], snow: [.2, .8, 0] };
  const TAU = { wind: 90, cloud: 240, rain: 45 };               // seconds to get ~63 % of the way
  const KEY = "garden-sky";
  const sky = { wind: .15, cloud: .1, rain: 0, wet: 0, tw: .15, tc: .1, tr: 0, live: true, ff: null, speed: 1,
                hour: null, lat: 42.9, lng: -73.8, mph: null, sunUp: 0 };
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || "null");
    if (s) {                                // dry the saved wetness for the time the page was closed
      const gone = (Date.now() - s.at) / 1000;
      Object.assign(sky, { wind: s.wind, cloud: s.cloud, wet: Math.max(0, s.wet - gone / (35 * 60)) });
    }
  } catch (e) { /* private window */ }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify({ wind: sky.wind, cloud: sky.cloud, wet: sky.wet, at: Date.now() })); } catch (e) { /* */ } };
  function target(word, mph) {
    const t = TGT[word] || TGT.calm;
    sky.tw = mph != null ? Math.min(1, mph / 25) : t[0]; sky.tc = t[1]; sky.tr = t[2];
  }
  target(body.dataset.weather || "sun");
  window.gardenSky = sky;

  function now() {                          // pinned hour (Time button) or the real clock
    const d = new Date();
    if (sky.hour != null) d.setHours(Math.floor(sky.hour), (sky.hour % 1) * 60, 0, 0);
    return d;
  }
  function step(dt) {                       // dt in weather seconds
    const ease = (k, t, tau) => { sky[k] += (t - sky[k]) * (1 - Math.exp(-dt / tau)); };
    ease("wind", sky.tw, TAU.wind); ease("cloud", sky.tc, TAU.cloud); ease("rain", sky.tr, TAU.rain);
    if (sky.rain > .1) sky.wet = Math.min(1, sky.wet + dt / (20 * 60) * sky.rain);
    else sky.wet = Math.max(0, sky.wet - dt / (45 * 60) * (1 + .8 * sky.sunUp));   // ~45 min shade, ~25 min sun
  }

  // ---- live feed: the /home weather (same saved place) ------------------------------------------------------------
  function word(icon, mph, rainPct) {
    const i = String(icon || "").toLowerCase();
    if (/snow|sleet|flurr/.test(i)) return "snow";
    if (/rain|shower|drizzle|storm|thunder/.test(i)) return "rain";
    if (mph >= 18) return "wind";
    if (/overcast|cloudy|fog|mist/.test(i) && !/partly|mostly ?sunny/.test(i)) return "cloudy";
    if (/partly|mostly ?sunny|few|scattered/.test(i)) return "partly";
    if (mph >= 10) return "breeze";
    return /clear|sun/.test(i) ? "sun" : "calm";
  }
  async function feed() {
    if (!sky.live || sky.ff) return;
    let at = null; try { at = localStorage.getItem("home-wx-at"); } catch (e) { /* */ }
    if (at) { const [a, b] = at.split(",").map(Number); if (isFinite(a) && isFinite(b)) { sky.lat = a; sky.lng = b; } }
    try {
      const r = await fetch(at ? `/home/wx?at=${encodeURIComponent(at)}` : "/home/wx",
        { cache: "no-store", credentials: "same-origin", headers: { "X-Home": "1" } });
      if (!r.ok) return;
      const w = await r.json(); if (!w || typeof w.temp !== "number") return;
      const mph = typeof w.wind === "number" ? (w.wind_unit === "km/h" ? w.wind / 1.609 : w.wind) : null;
      sky.mph = mph; sky.src = w.icon;
      const wd = word(w.icon, mph || 0, w.rain);
      target(wd, mph); window.gardenSet("weather", wd);
    } catch (e) { /* offline or signed out: keep the current weather */ }
  }

  // ---- fast-forward: a rain day in about 75 seconds (x60) -----------------------------------------------------------
  const DAY = [[0, "sun"], [4, "partly"], [8, "cloudy"], [11, "rain"], [35, "partly"], [40, "sun"], [75, null]];
  function fastForward() {
    sky.ff = { t: 0, i: 0 }; sky.speed = 60; sky.live = false; sky.wet = 0; press();
  }
  function ffTick(dt) {
    const f = sky.ff; if (!f) return; f.t += dt / 60;           // weather minutes
    while (f.i < DAY.length && f.t >= DAY[f.i][0]) {
      const w = DAY[f.i][1]; f.i++;
      if (!w) { sky.ff = null; sky.speed = 1; press(); return; }
      target(w); window.gardenSet("weather", w);
    }
  }

  // ---- buttons ------------------------------------------------------------------------------------------------------
  const HOUR = { morning: 8, day: 13, evening: 18.6, night: 22.5 };
  // Morning / Evening follow the real sun (12-17: fixed 18:36 was full dark in December): the hour when the sun stands
  // 3 deg above the horizon, rising or setting, today at this place, so the sun burst shows.
  function hourFor(t) {
    if (t !== "morning" && t !== "evening") return HOUR[t];
    const d = new Date(); let best = HOUR[t];
    for (let h = 0; h < 24; h += 1 / 30) {
      d.setHours(Math.floor(h), Math.round((h % 1) * 60), 0, 0);
      const day = days(d.valueOf()), a = pos(sunC(day), day, sky.lat, sky.lng).alt / rad;
      if (a > 3) { if (t === "morning") return h; best = h; }
    }
    return best;
  }
  function press() {
    for (const b of document.querySelectorAll("button[data-sky]"))
      b.setAttribute("aria-pressed", b.dataset.sky === "live" ? sky.live : !!sky.ff);
  }
  document.querySelector("header").addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.sky === "live") { sky.live = !sky.live; sky.ff = null; sky.speed = 1; if (sky.live) { sky.hour = null; feed(); } press(); return; }
    if (b.dataset.sky === "ff") { fastForward(); return; }
    if (b.dataset.k === "weather") { sky.live = false; sky.ff = null; sky.speed = 1; target(b.dataset.v); press(); }
    if (b.dataset.k === "time") { sky.live = false; sky.hour = hourFor(b.dataset.v); press(); }
  });
  press();

  // ---- WebGL --------------------------------------------------------------------------------------------------------
  const VS = "attribute vec2 a;varying vec2 v;void main(){v=vec2(a.x*.5+.5,.5-a.y*.5);gl_Position=vec4(a,0.,1.);}";
  const FS = `#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
varying vec2 v;
uniform sampler2D B,F,Wt,V0,V1,S,C,M;uniform float HZ,STORM,SKYK,MSV,MOONL,NIGHT;uniform vec3 SKYTOP,SKYHOR;uniform vec4 MS,SB;uniform float T,WIND,RAIN,WET,FROZEN,ASP,WTOP,MODE,GLINT,SPARK,VCLAMP,VMIX,SWAY,RIP;uniform vec4 SUN,MOON,TI[4];uniform int NT;uniform vec3 SKY;
float h(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);}
float wv(vec2 p){float dp=clamp((p.y-WTOP)/(1.-WTOP),0.,1.);vec2 q=vec2(p.x*ASP,p.y)*mix(2.6,1.,dp);
 return (.25+WIND)*(sin(q.y*90.+q.x*20.-T*(1.5+2.*WIND))*.5+sin(q.y*140.-q.x*35.-T*2.3)*.3+(n(q*vec2(30.,90.)+vec2(T*(.3+WIND),0.))-.5)*(.4+WIND))
  +RAIN*.7*(n(q*160.+T*3.)-.5);}
vec2 nr(vec2 p){float e=.0015;return vec2(wv(p+vec2(e,0.))-wv(p-vec2(e,0.)),wv(p+vec2(0.,e))-wv(p-vec2(0.,e)));}
float tiles(vec2 p){float m=0.;for(int i=0;i<4;i++){if(i>=NT)break;vec4 r=TI[i];
 vec2 a=smoothstep(r.xy,r.xy+.012,p)*(1.-smoothstep(r.xy+r.zw-.012,r.xy+r.zw,p));m=max(m,a.x*a.y);}return m;}
// 12-17 Jason "the water is flashing ... in squares": the VACE clip only ADDS its change from the still, only on
// water (soft mask), fading out at the tile edge, and each change is soft-capped at VCLAMP (a compressing curve), so
// grain / brightness pumps in the clip can no longer flash a square. VCLAMP / VMIX come from tune.json.
vec3 vdelta(sampler2D V,vec4 r,vec2 p,vec3 c0){vec2 l=(p-r.xy)/r.zw;
 if(l.x<0.||l.y<0.||l.x>1.||l.y>1.)return vec3(0.);
 vec2 e=smoothstep(0.,.1,l)*smoothstep(0.,.1,1.-l);
 vec2 o=vec2(.008,0.),o2=vec2(0.,.012);
 float ws=smoothstep(.3,.9,(texture2D(Wt,p).a*2.+texture2D(Wt,p+o).a+texture2D(Wt,p-o).a+texture2D(Wt,p+o2).a+texture2D(Wt,p-o2).a)/6.);
 vec3 d=texture2D(V,l).rgb-c0;d=d/(1.+abs(d)/max(VCLAMP,.001));
 return d*e.x*e.y*ws*VMIX;}
float fbm(vec2 p){return n(p)*.5+n(p*2.03)*.25+n(p*4.1)*.125+.0625;}
float pud(vec2 p){return smoothstep(.6,.74,n(vec2(p.x*ASP*9.,p.y*26.)))*smoothstep(WTOP,WTOP+.1,p.y);}
void main(){vec2 p=v;float fo=texture2D(F,p).a,wa=texture2D(Wt,p).a*(1.-FROZEN),gr=clamp(1.-fo-wa,0.,1.);
 vec3 c0=texture2D(B,p).rgb;
 // puddles only on grey ground (paths, gravel) well away from water; colour test on a 5-tap blur so compression
 // blocks in flat grey water do not flip it (12-17 check: blocky grey squares at the pond edge before this)
 vec2 o1=vec2(.006,0.),o2=vec2(0.,.01);
 vec3 cb=(c0+texture2D(B,p+o1).rgb+texture2D(B,p-o1).rgb+texture2D(B,p+o2).rgb+texture2D(B,p-o2).rgb)/5.;
 float mx0=max(cb.r,max(cb.g,cb.b)),sat=mx0-min(cb.r,min(cb.g,cb.b));
 vec2 o3=vec2(.035,0.),o4=vec2(0.,.05);
 float nearW=max(max(texture2D(Wt,p+o3).a,texture2D(Wt,p-o3).a),max(texture2D(Wt,p+o4).a,texture2D(Wt,p-o4).a));
 gr*=smoothstep(WTOP-.15,WTOP,p.y);
 float wet=smoothstep(.0,1.,WET),pd=pud(p)*gr*(1.-nearW)*(1.-smoothstep(.08,.16,sat))*smoothstep(.25,.4,mx0)*smoothstep(.25,.85,WET)*(1.-FROZEN);
 if(MODE<.5){
  float g=.55+.45*sin(T*.6+p.x*4.)*n(vec2(T*.3,p.x*3.));
  // 12-17 Jason "none of the trees nor the lilies moved": sway was < 1 px on a light day and leaf edges were held
  // still (silhouettes never moved). Now: 1.7 px on a light day, ~8 px on a heavy-sway day, tree tops (upper frame)
  // move more than the ground, whole canopies lean together (slow wave) with a leaf flutter on top, and a leaf may
  // move over the sky next to it (outline moves).
  float amp=SWAY*(1.+3.5*WIND+6.*WIND*WIND)*mix(1.5,.6,p.y)/1536.;
  float ph=T*(1.1+1.6*WIND)+p.x*5.+n(p*vec2(8.,6.))*2.5,fl=T*(3.+4.*WIND)+n(p*vec2(70.,50.))*6.28;
  vec2 so=(vec2(sin(ph),cos(ph*1.3)*.3)*.75+vec2(sin(fl),cos(fl*1.7))*.35)*amp*g, wo=nr(p)*(.0012+.004*WIND+.002*RAIN)*8.*RIP*(1.-tiles(p));   // a video drives the water inside a tile
  vec3 cs=texture2D(B,p+so).rgb,cw=texture2D(B,p+wo).rgb;
  vec3 c=mix(c0,cs,max(fo,texture2D(F,p+so).a)*(1.-wa*.7));   // outline moves tooc=mix(c,cw,wa*texture2D(Wt,p+wo).a);
  if(NT>0)c+=vdelta(V0,TI[0],p,c0);
  if(NT>1)c+=vdelta(V1,TI[1],p,c0);
  c*=1.-wet*(.3*gr*(1.-nearW)+.12*fo);
  // 12-17 sky: S = sky / far-hills / depth (depth/<scene>-*.png); C = cloud canvas (skyclouds.js)
  vec4 sk=texture2D(S,p);float skm=sk.r,fr=sk.g,dp=sk.b,vis=clamp(skm+fr*.3,0.,1.);
  // recolour mask grown ~5 px into tree / roof edges: the photo's bright sky fringe there glowed at night (12-17 check)
  vec2 e1=vec2(.008,0.),e2=vec2(0.,.014);
  float skd=max(skm,max(max(texture2D(S,p+e1).r,texture2D(S,p-e1).r),max(texture2D(S,p+e2).r,texture2D(S,p-e2).r)));
  float gy=clamp(p.y/max(HZ,.05),0.,1.);vec3 grad=mix(SKYTOP,SKYHOR,gy*gy);   // dawn / dusk / night sky colour
  c=mix(c,grad*(.55+.7*dot(c,vec3(.333))),SKYK*max(skd,fr*.5));
  if(STORM>.01){float f=fbm(vec2(p.x*ASP*2.5+T*.012*(1.+3.*WIND),p.y*7.));   // storm deck, rolling slowly
   vec3 dk=mix(vec3(.62,.65,.7),vec3(.2,.22,.26),smoothstep(.35,.8,f)*STORM);c=mix(c,dk*(.85+.3*f),clamp(STORM*1.1,0.,1.)*vis);}
  vec4 cl=texture2D(C,p);cl.a=smoothstep(.04,.4,cl.a);
  cl.rgb=mix(cl.rgb,cl.rgb*SKYHOR*1.7,SKYK*.75*(1.-NIGHT));                      // dawn / dusk: clouds lit warm from below
  c=mix(c,cl.rgb,cl.a*vis);   // alpha levels: drop the faint leftover sky round each cut-out                            // clouds: behind trees, in front of hills
  vec2 rp=vec2(p.x,clamp(WTOP-(p.y-WTOP)*.9,0.,1.));vec4 cr=texture2D(C,rp+wo);cr.a=smoothstep(.04,.4,cr.a);  // faint cloud reflection in water
  // cloud reflection off (12-17: stretched into vertical streaks in the pond); the photo's own reflection stays
  c*=1.-NIGHT*.45*dp*(1.-skm)*(1.-.4*MOONL);                                  // night: near things fall into shadow
  vec3 rf=texture2D(B,vec2(p.x,clamp(WTOP-(p.y-WTOP)*.4,0.,1.))+nr(p*1.7)*.03).rgb;
  c=mix(c,mix(SKY,rf,.5)*.85,pd*.7);
  gl_FragColor=vec4(c,1.);
 }else{
  float surf=wa+pd;vec2 q=vec2(p.x*ASP*70.,p.y*200.);
  // 12-17: the first glitter re-rolled per frame (1 px noise cells moving fast) = strobing band. Now larger cells
  // drifting slowly (SPARK = speed from tune.json), so each glint fades in and out over a fraction of a second.
  float sp=pow(n(q+vec2(T*SPARK*(.25+.6*WIND),T*.07)+nr(p)*4.),6.-2.*WIND)*2.*GLINT;
  float spr=.03+.12*WIND+.05*RAIN,dx=(p.x-SUN.x)*ASP;
  float col=exp(-dx*dx/(spr*spr))*exp(-pow((p.y-SUN.y)/.2,2.));
  vec3 L=mix(vec3(1.,.96,.88),vec3(1.,.62,.32),SUN.w)*SUN.z*surf*col*(.12+sp);
  float mx=(p.x-MOON.x)*ASP,mc=exp(-mx*mx/(spr*spr*.5))*exp(-pow((p.y-MOON.y)/.22,2.));
  L+=vec3(.8,.86,1.)*MOON.z*surf*mc*sp*1.4;
  vec2 d=(vec2((p.x-MOON.x)*ASP,p.y-MOON.y)+nr(p)*.15)/.024;float r=length(d);
  if(r<1.){float f=abs(MOON.w),s=sign(MOON.w),lit=step((1.-2.*f)*sqrt(max(0.,1.-d.y*d.y)),d.x*s);
   L+=vec3(.86,.89,.96)*lit*MOON.z*wa*(1.-smoothstep(.8,1.,r))*.9;}
  // 12-17 moon in the sky (real position + phase), halo, silver cloud edges, moonlight on far things
  vec4 sk=texture2D(S,p);vec4 cl=texture2D(C,p);cl.a=smoothstep(.04,.4,cl.a);float occ=sk.r*(1.-cl.a*.92)*(1.-STORM*.9);
  vec2 md=vec2((p.x-MS.x)*ASP,p.y-MS.y)/MS.z;float mr=length(md);
  if(mr<1.){vec4 mt=texture2D(M,md*.5+.5);float f=abs(MS.w),s=sign(MS.w);
   float lit=smoothstep(-.05,.05,md.x*s-(1.-2.*f)*sqrt(max(0.,1.-md.y*md.y)));
   L+=mt.rgb*mt.a*(lit+.04)*occ*MSV*1.2;}
  L+=vec3(.5,.56,.72)*exp(-mr*.8)*.22*MOONL*sk.r*(1.-cl.a*.5)+vec3(.6,.65,.8)*cl.a*exp(-mr*.45)*.3*MOONL;
  L+=vec3(.03,.035,.06)*MOONL*NIGHT*(1.-sk.b)*1.5;
  // sun burst: disc + halo + star rays + low-sun anamorphic streak + lens ghosts toward the frame centre
  if(SB.z>.001){vec2 sd=vec2((p.x-SB.x)*ASP,p.y-SB.y);float r=length(sd);
   float sv=(texture2D(S,SB.xy).r+texture2D(S,SB.xy+vec2(.02,0.)).r+texture2D(S,SB.xy-vec2(.02,0.)).r+texture2D(S,SB.xy-vec2(0.,.03)).r)*.25;
   sv*=1.-texture2D(C,SB.xy).a*.85;
   vec3 wc=mix(vec3(1.,.95,.85),vec3(1.,.58,.28),SB.w);float an=atan(sd.y,sd.x);
   float core=exp(-r*r/.0007)*1.6*occ;
   float glow=exp(-r/.09)*.45+exp(-r/.3)*.12;
   float rays=(pow(abs(cos(an*6.+.3)),40.)*exp(-r/.22)*.55+pow(abs(cos(an*9.+1.1)),70.)*exp(-r/.12)*.3)*(.4+.6*SB.w);
   float streak=exp(-abs(sd.y)*140.)*exp(-abs(sd.x)/.5)*.55*SB.w;
   vec2 dir=vec2(.5,.55)-SB.xy;vec3 gh=vec3(0.);
   for(int k=1;k<4;k++){vec2 gp=SB.xy+dir*float(k)*.6;float gr=length(vec2((p.x-gp.x)*ASP,p.y-gp.y));float rad=.025+.018*float(k);
    gh+=vec3(.5+.2*float(k),.6,.9-.15*float(k))*(smoothstep(rad,rad*.7,gr)*.05+smoothstep(rad*.15,0.,abs(gr-rad))*.04);}
   L+=(wc*(core+(glow+rays+streak)*sv)+gh*sv*SB.w)*SB.z;}
  gl_FragColor=vec4(L,1.);
 }}`;
  function mkGL(cv) {
    const gl = cv.getContext("webgl", { premultipliedAlpha: true, alpha: true, antialias: false });
    if (!gl) return null;
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o);
      if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
    const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(pr); gl.useProgram(pr);
    const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(pr, "a"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const U = {}; for (const k of ["B", "F", "Wt", "V0", "V1", "S", "C", "M", "HZ", "STORM", "SKYK", "MSV", "MOONL", "NIGHT", "SKYTOP", "SKYHOR", "MS", "SB", "GLINT", "SPARK", "VCLAMP", "VMIX", "SWAY", "RIP", "T", "WIND", "RAIN", "WET", "FROZEN", "ASP", "WTOP", "MODE", "SUN", "MOON", "TI", "NT", "SKY"])
      U[k] = gl.getUniformLocation(pr, k);
    gl.uniform1i(U.B, 0); gl.uniform1i(U.F, 1); gl.uniform1i(U.Wt, 2); gl.uniform1i(U.V0, 3); gl.uniform1i(U.V1, 4); gl.uniform1i(U.S, 5); gl.uniform1i(U.C, 6); gl.uniform1i(U.M, 7);
    const tex = [0, 1, 2, 3, 4, 5, 6, 7].map(i => { const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]])
        gl.texParameteri(gl.TEXTURE_2D, k, v);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); return t; });
    const put = (i, img) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, tex[i]);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img); };
    return { gl, U, put };
  }
  let G = [];
  try { G = [mkGL(glb), mkGL(gll)].filter(Boolean); } catch (err) { console.warn("sky.js: no WebGL effects", err); }
  if (G.length < 2) { glb.remove(); gll.remove(); G = []; }

  const load = src => new Promise(ok => { if (!src) return ok(null); const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = src; });
  let skyCol = [.7, .75, .8], ready = false;
  async function textures() {
    const [b, f, w, sp, mo] = await Promise.all([load(still.currentSrc || still.src), load(sc.foliage), load(sc.water), load(sc.skypack), load("moon.png")]);
    if (!b) return;
    const c = document.createElement("canvas"); c.width = 32; c.height = 4;      // sky colour = top band average
    const x = c.getContext("2d"); x.drawImage(b, 0, 0, b.width, b.height * .12, 0, 0, 32, 4);
    const px = x.getImageData(0, 0, 32, 4).data; let s = [0, 0, 0];
    for (let i = 0; i < px.length; i += 4) { s[0] += px[i]; s[1] += px[i + 1]; s[2] += px[i + 2]; }
    skyCol = s.map(v => v / (px.length / 4) / 255);
    const blank = document.createElement("canvas"); blank.width = blank.height = 1;
    for (const g of G) { g.put(0, b); g.put(1, f || blank); g.put(2, w || blank); g.put(5, sp || blank); g.put(7, mo || blank); }
    ready = true;
  }
  if (G.length) { still.addEventListener("load", textures); if (still.complete && still.src) textures(); }

  // live-tune (12-17 Jason: "fix on the fly ... without a re-render"): tune.json next to the page, read every minute.
  // Edit it on the NUC, refresh the page: no video, no GPU, nothing rebuilt.
  const TUNE = { glint: 1, sparkle_speed: 1, video_clamp: .07, video_mix: 1, sway: 1, ripple: 1 };
  async function tune() {
    try { const r = await fetch("tune.json", { cache: "no-cache" }); if (r.ok) Object.assign(TUNE, await r.json()); } catch (e) { /* defaults */ }
  }
  tune(); setInterval(tune, 60000);
  if (G.length) stage.classList.add("gl-video");                // the <video> patches keep playing, drawn via WebGL
  function tileRects() {                    // the playing water videos, as 0..1 rects (water there is left to the video)
    return [...stage.querySelectorAll("video.patch")].slice(0, 4).map(v =>
      [parseFloat(v.style.left) / 100, parseFloat(v.style.top) / 100, parseFloat(v.style.width) / 100, parseFloat(v.style.height) / 100]);
  }
  const WTOP = .265;                        // top of the water in this picture (masks/ivy-pond-water.png)
  function lights(d) {
    const day = days(d.valueOf()), s = pos(sunC(day), day, sky.lat, sky.lng), m = pos(moonC(day), day, sky.lat, sky.lng);
    const ph = moonPhase(day), clear = Math.pow(1 - sky.cloud, 1.5);
    const face = az => Math.max(0, Math.cos(az));                  // behind the viewer = no glint
    const x = az => .5 + Math.max(-1, Math.min(1, az / (Math.PI / 2))) * .4;
    const y = alt => WTOP + .03 + Math.min(1, Math.max(0, alt) / 1.0) * .35;
    const sunUp = Math.min(1, Math.max(0, (s.alt + .02) / .17));
    sky.sunUp = sunUp * clear;
    const moonUp = Math.min(1, Math.max(0, m.alt / .1)) * (1 - sunUp);
    // sky positions: altitude 0 = the scene's horizon row (lowest sky), 35 deg = near the top of the frame
    const hz = sc.horizon || .1, ys = alt => hz - (alt / .61) * (hz - .02);
    const storm = window.gardenClouds ? window.gardenClouds.storm : 0, deg = s.alt / rad;
    const low = 1 - Math.min(1, Math.max(0, (deg - 3) / 12));                 // 1 near the horizon, 0 above 15 deg
    const sbz = Math.min(1, Math.max(0, (deg + 2.5) / 2.5)) * clear * (1 - storm) * face(s.az) * (.55 + .45 * low);
    const night = 1 - Math.min(1, Math.max(0, (deg + 12) / 10));
    const mup = Math.min(1, Math.max(0, (m.alt + .03) / .06));
    const sky0 = [[15, [.35, .5, .8], [.75, .82, .9], 0], [5, [.33, .45, .75], [1, .66, .38], .5], [0, [.25, .3, .55], [1, .5, .32], .65],
                  [-6, [.1, .12, .3], [.6, .3, .35], .75], [-12, [.02, .03, .08], [.06, .08, .16], .8]];
    let a = sky0[0], b2 = sky0[0];
    for (let i = 0; i < sky0.length - 1; i++) if (deg <= sky0[i][0] && deg >= sky0[i + 1][0]) { a = sky0[i]; b2 = sky0[i + 1]; }
    if (deg < -12) a = b2 = sky0[4];
    const t = a === b2 ? 0 : (a[0] - deg) / (a[0] - b2[0]), mix = (u, v) => u.map((x, i) => x + (v[i] - x) * t);
    return { s, m, ph, HZ: hz, STORM: storm, NIGHT: night, SKYTOP: mix(a[1], b2[1]), SKYHOR: mix(a[2], b2[2]),
      SKYK: (a[3] + (b2[3] - a[3]) * t) * (1 - .7 * storm),
      MS: [x(m.az), ys(m.alt), .045, (ph.waxing ? 1 : -1) * Math.max(.02, ph.f)],
      MSV: mup * face(m.az) * (1 - .75 * sunUp), MOONL: mup * ph.f * clear * (1 - sunUp),
      SB: [x(s.az), ys(s.alt), sbz, low],
      SUN: [x(s.az), y(s.alt), sunUp * clear * face(s.az) * (1 - .8 * sky.rain), 1 - Math.min(1, Math.max(0, (s.alt - .05) / .45))],
      MOON: [x(m.az), y(m.alt), moonUp * clear * face(m.az) * (.25 + .75 * ph.f) * (1 - .8 * sky.rain), (ph.waxing ? 1 : -1) * Math.max(.02, ph.f)] };
  }
  function autoTime(L) {                    // live: Time follows the real sun
    if (sky.hour != null || !sky.live) return;
    const a = L.s.alt / rad, t = a < -6 ? "night" : a < 9 ? (now().getHours() < 12 ? "morning" : "evening") : "day";
    window.gardenSet("time", t);
  }
  function fit(cv) {
    const k = Math.min(1.5, devicePixelRatio || 1), w = Math.round(cv.clientWidth * k), hh = Math.round(cv.clientHeight * k);
    if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
  }
  let cloudsDirty = false;
  function draw(T, L) {
    const frozen = body.dataset.season === "winter" || body.dataset.weather === "snow" ? 1 : 0;
    const vids = [...stage.querySelectorAll("video.patch")];
    const rects = tileRects(), flat = new Float32Array(16); rects.forEach((r, i) => flat.set(r, i * 4));
    G.forEach(({ gl, U }, mode) => {
      const cv = gl.canvas; fit(cv); gl.viewport(0, 0, cv.width, cv.height);
      gl.uniform1f(U.T, T); gl.uniform1f(U.WIND, calm ? 0 : sky.wind); gl.uniform1f(U.RAIN, calm ? 0 : sky.rain);
      gl.uniform1f(U.WET, sky.wet); gl.uniform1f(U.FROZEN, frozen); gl.uniform1f(U.ASP, sc.w / sc.h);
      gl.uniform1f(U.WTOP, WTOP); gl.uniform1f(U.MODE, mode); gl.uniform4fv(U.SUN, L.SUN); gl.uniform4fv(U.MOON, L.MOON);
      gl.uniform4fv(U.TI, flat); gl.uniform1i(U.NT, rects.length); gl.uniform3fv(U.SKY, skyCol);
      gl.uniform1f(U.GLINT, TUNE.glint); gl.uniform1f(U.SPARK, TUNE.sparkle_speed); gl.uniform1f(U.VCLAMP, TUNE.video_clamp);
      gl.uniform1f(U.HZ, L.HZ); gl.uniform1f(U.STORM, L.STORM); gl.uniform1f(U.SKYK, L.SKYK); gl.uniform1f(U.MSV, L.MSV);
      gl.uniform1f(U.MOONL, L.MOONL); gl.uniform1f(U.NIGHT, L.NIGHT); gl.uniform3fv(U.SKYTOP, L.SKYTOP); gl.uniform3fv(U.SKYHOR, L.SKYHOR);
      gl.uniform4fv(U.MS, L.MS); gl.uniform4fv(U.SB, L.SB);
      if (cloudsDirty && window.gardenClouds) G.forEach(g2 => g2.put(6, window.gardenClouds.canvas));
      gl.uniform1f(U.VMIX, TUNE.video_mix); gl.uniform1f(U.SWAY, TUNE.sway); gl.uniform1f(U.RIP, TUNE.ripple);
      if (mode === 0) vids.slice(0, 2).forEach((vd, i) => { if (vd.readyState >= 2) G[0].put(3 + i, vd); });
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    });
  }
  const WIND_WORD = w => w < .12 ? "still" : w < .35 ? "light air" : w < .6 ? "breezy" : w < .8 ? "windy, plants swaying" : "gusty, heavy sway";
  function report(L) {
    if (!out) return;
    const wet = sky.wet < .03 ? "dry" : `wet ${Math.round(sky.wet * 100)} %` + (sky.rain > .1 ? ", soaking" : ", drying");
    const sunDeg = Math.round(L.s.alt / rad), mph = sky.mph != null ? ` (${Math.round(sky.mph)} mph)` : "";
    const moon = `moon ${Math.round(L.ph.f * 100)} % ${L.ph.waxing ? "waxing" : "waning"} ${PHASE(L.ph.f)}` + (L.m.alt > 0 ? ", up" : ", below horizon");
    out.textContent = (sky.ff ? `Fast-forward: ${Math.round(sky.ff.t)} weather min. ` : sky.live ? "Live. " : "Pinned. ") +
      `Wind: ${WIND_WORD(sky.wind)}${mph}. Rain ${Math.round(sky.rain * 100)} %. Ground ${wet}. ` +
      `Sun ${sunDeg}° ${sunDeg > 0 ? "up" : "down"}, ${moon}.`;
  }

  let lastCloud = 0, last = performance.now(), lastSave = 0, lastRep = 0, lastDraw = 0;
  function tick(ts) {
    const dt = Math.min(.5, (ts - last) / 1000); last = ts;
    step(dt * sky.speed); ffTick(dt * sky.speed);
    const L = lights(now());
    if (ts - lastRep > 1000) { report(L); autoTime(L); lastRep = ts; }
    if (ts - lastSave > 15000) { save(); lastSave = ts; }
    const gap = calm ? 3000 : 33;                                   // ~30 fps; reduced motion: a still redraw
    if (window.gardenClouds && ts - lastCloud > (calm ? 3000 : 100)) {    // clouds repaint at 10 fps (slow drift)
      window.gardenClouds.update(calm ? 0 : (ts - lastCloud) / 1000 * sky.speed, sky, body.dataset.weather, body.dataset.time, sc.horizon || .1);
      lastCloud = ts; cloudsDirty = true;
    }
    // night tint follows the moon: new moon = dark (.88), full moon high in a clear sky = lighter (.6)
    body.style.setProperty("--night", (.88 - .28 * L.MOONL).toFixed(3));
    if (ready && G.length && ts - lastDraw >= gap) { draw(calm ? 0 : ts / 1000, L); cloudsDirty = false; lastDraw = ts; }
    requestAnimationFrame(tick);
  }
  feed(); setInterval(feed, 10 * 60000);
  requestAnimationFrame(tick);
}
// live.js fetches manifest.json first, then sets window.gardenScene and fires "garden:ready"
if (window.gardenScene) gardenSkyStart(); else addEventListener("garden:ready", gardenSkyStart, { once: true });
