/* living-shader.js - Living Scenes WebGL shaders (12-17; split out of living-sky.js). One fragment shader, two modes:
   MODE 0 (.glb, under the tints): the still redrawn with sway, gust waves, water ripples + rip() rings, video
   tile deltas, wet ground + puddles, sky recolour, storm deck, clouds, cloud shadows, night shadow, sky reflection.
   MODE 1 (.gll, screen-blended above): sun glitter, moon path / disc / halo, sun burst, ivy sheen, bank caustics.
   Uniforms are set in living-sky.js draw(). Outcome: moved unchanged 12-17, then extended (see the 12-17 notes). */
window.LivingShader = (() => {
  const VS = "attribute vec2 a;varying vec2 v;void main(){v=vec2(a.x*.5+.5,.5-a.y*.5);gl_Position=vec4(a,0.,1.);}";
  const FS = `#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
varying vec2 v;
uniform sampler2D B,F,Wt,V0,V1,S,C,M,G;uniform float SKR,FLASH,GAL,HZ,STORM,SKYK,MSV,MOONL,NIGHT;uniform vec3 SKYTOP,SKYHOR;uniform vec4 MS,SB;uniform float SUP,CLOUD,T,WIND,RAIN,WET,FROZEN,ASP,WTOP,MODE,GLINT,SPARK,VCLAMP,VMIX,SWAY,RIP;uniform vec4 SUN,MOON,TI[4],RG[8];uniform int NR;uniform int NT;uniform vec3 SKY;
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
 return d*e.x*e.y*ws*VMIX*smoothstep(.44,.48,p.y);}   // 12-18 not over the new reflection band (rows < ~380): the clips hold the OLD trees' reflection
float fbm(vec2 p){return n(p)*.5+n(p*2.03)*.25+n(p*4.1)*.125+.0625;}
// 12-17 Jason "the water animation looks ... like a video game": ripples were white outlines drawn on top of
// everything. Now they live in the water: each ring bends the reflection (refraction offset) and adds a soft
// light/dark swell, no lines. RG = rings from living.js (x, y, radius in picture heights, strength); rain = one
// tiny ring per cell. Returns offset xy + shade z.
vec3 rip(vec2 p){vec3 o=vec3(0.);
 for(int i=0;i<8;i++){if(i>=NR)break;vec4 q=RG[i];vec2 d=vec2((p.x-q.x)*ASP,(p.y-q.y)/.32);float L=length(d);
  float b=(L-q.z)/.007;float env=exp(-b*b*.18)*q.w;float w=sin(b*1.9)*env;o+=vec3(d/(L+1e-4)*w*.0024,w);}
 if(RAIN>.02){vec2 rq=vec2(p.x*ASP*34.,p.y*90.),ci=floor(rq);float h=fract(sin(dot(ci,vec2(12.9898,78.233)))*43758.5);
  float ph2=fract(T*(1.1+h)+h*7.);vec2 dv=(fract(rq)-.5-vec2(h-.5,fract(h*13.)-.5)*.5)*vec2(1.,.45);float rr=length(dv)*2.;
  float b=(rr-ph2*.9)/.07;float w=sin(b*2.2)*exp(-b*b*.25)*(1.-ph2)*step(h,.3+.6*RAIN)*RAIN;
  o+=vec3(dv/(rr+1e-4)*w*.0012,w*.6);}
 return o;}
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
  // 12-17 Jason "the breeze does nothing": base sway up ~1.6x and gusts now roll across the picture as a visible
  // wave (a band of stronger sway + leaves flipping lighter) every few seconds; more and faster with wind.
  float gust=pow(.5+.5*sin(p.x*3.2-p.y*1.5-T*(.5+1.6*WIND)+n(p*3.)*1.5),4.)*(.25+1.6*WIND);
  float amp=SWAY*(1.6+5.5*WIND+8.*WIND*WIND)*mix(1.,.6,WIND*WIND)*mix(1.6,.6,p.y)*(1.+1.4*min(gust,.6))/1536.;   // 12-18: capped (a hurricane melted the bank flowers: up to ~30 px)
  float ph=T*(1.1+1.6*WIND)+p.x*5.+n(p*vec2(8.,6.))*2.5,fl=T*(3.+4.*WIND)+n(p*vec2(70.,50.))*6.28;
  vec2 so=(vec2(sin(ph),cos(ph*1.3)*.3)*.75+vec2(sin(fl),cos(fl*1.7))*.35)*amp*g, wo=nr(p)*(.0012+.004*WIND+.005*RAIN)*8.*RIP*(1.-tiles(p)*smoothstep(.44,.48,p.y));   // a video drives the water inside a tile
  vec3 rp3=rip(p)*wa;wo+=rp3.xy;
  vec3 cs=texture2D(B,p+so).rgb,cw=texture2D(B,p+wo).rgb;
  vec3 c=mix(c0,cs,max(fo,texture2D(F,p+so).a)*(1.-wa*.7));   // outline moves too
  c*=1.+.06*gust*fo*(1.-FROZEN);                                // gust band: leaves flip their pale undersides
  c=mix(c,cw,wa*texture2D(Wt,p+wo).a);
  c*=1.+.045*rp3.z;                                              // ripple swell: lit side / shaded side   // 12-17 fix: this line had been swallowed by the comment above = still water
  if(NT>0)c+=vdelta(V0,TI[0],p,c0);
  if(NT>1)c+=vdelta(V1,TI[1],p,c0);
  c*=1.-wet*(.3*gr*(1.-nearW)+.12*fo);
  // 12-17 cloud shadows: soft dark patches drift over land and water with the wind on part-cloudy days, so motion
  // shows even where the picture has little sky. Strongest at mid cloud, none at night or under full overcast.
  float cov=CLOUD*(1.-CLOUD)*4.*(1.-NIGHT);
  if(cov>.01){float sh=smoothstep(.45,.7,fbm(vec2(p.x*ASP*1.6-T*.018*(1.+3.*WIND),p.y*3.2+T*.004)));
   c*=1.-.24*sh*cov*(1.-texture2D(S,p).r);}
  // (rain rings moved into rip(): they bend the water instead of drawing bright circles)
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
  cl.rgb=mix(cl.rgb,cl.rgb*SKYHOR*1.7,SKYK*.75*(1.-NIGHT));
  cl.rgb*=1.-NIGHT*(.68-.3*MOONL);   // 12-18 clouds were bright white at night                      // dawn / dusk: clouds lit warm from below
  // 12-18 clear nights at a remote lake show the Milky Way (G = galaxy-<season>.webp, sky band only)
  if(GAL>.01){vec3 gx=texture2D(G,vec2(p.x,clamp(p.y/max(HZ,.05),0.,1.))).rgb;c+=gx*GAL*1.5*skd*(1.-fr*.7);}
  c=mix(c,cl.rgb,cl.a*vis);   // alpha levels: drop the faint leftover sky round each cut-out                            // clouds: behind trees, in front of hills
  vec2 rp=vec2(p.x,clamp(WTOP-(p.y-WTOP)*.9,0.,1.));vec4 cr=texture2D(C,rp+wo);cr.a=smoothstep(.04,.4,cr.a);  // faint cloud reflection in water
  // cloud reflection off (12-17: stretched into vertical streaks in the pond); the photo's own reflection stays
  c*=1.-NIGHT*.2*dp*(1.-skm)*(1.-.4*MOONL);   /* 12-18 lighter night: was .45 */                                  // night: near things fall into shadow
  vec3 rf=texture2D(B,vec2(p.x,clamp(WTOP-(p.y-WTOP)*.4,0.,1.))+nr(p*1.7)*.03).rgb;
  c=mix(c,mix(SKY,rf,.5)*.85,pd*.7);
  // 12-17 Jason "bank and sky stronger" + "both": where the pond shows the sky (bright, grey-blue parts of the
  // reflection, never the tree reflections) it now mirrors the LIVE sky: sunset colour, night blue and the moving
  // clouds (mirrored about the far bank, rippled). Strongest across the back ~25 % of the water (grazing angle).
  float bk=1.-smoothstep(WTOP,WTOP+.25*(1.-WTOP),p.y);
  float lumw=dot(c,vec3(.333)),satw=max(c.r,max(c.g,c.b))-min(c.r,min(c.g,c.b));
  float skyw=wa*smoothstep(.38,.62,lumw)*(1.-smoothstep(.12,.26,satw))*(.45+.55*bk);
  if(skyw>.01){float my=clamp(HZ*(1.-clamp((p.y-WTOP)/(.3*(1.-WTOP)),0.,1.)),.0,HZ);vec2 mp=vec2(p.x,my)+wo*vec2(1.,3.);
   vec4 cm=(texture2D(C,mp)+texture2D(C,mp+vec2(.005,0.))+texture2D(C,mp-vec2(.005,0.)))/3.;cm.a=smoothstep(.04,.4,cm.a)*bk;
   vec3 sr=mix(mix(SKYTOP,SKYHOR,clamp(my/max(HZ,.05),0.,1.)),cm.rgb*(1.-.5*NIGHT),cm.a*.75);
   c=mix(c,sr*(.7+.5*lumw),skyw*(.25+.5*SKYK));}
  // 12-18 the Milky Way mirrored in the back of the pond on clear nights (same mirror line as the clouds)
  if(GAL>.01){float gy=clamp(HZ*(1.-clamp((p.y-WTOP)/(.3*(1.-WTOP)),0.,1.)),0.,HZ);c+=texture2D(G,vec2(p.x,clamp(gy/max(HZ,.05),0.,1.))+wo*vec2(1.,3.)).rgb*GAL*.55*wa*bk;}
  // 12-18 depth pieces (Jason: "cut it in sections"): the depth map (S.b, 0 far .. 1 near) lights far / mid / near
  // apart - far trees take the hour's sky haze (amber dusk, navy night, slate storm), near lilies and path catch warm
  // light at a low sun, and lightning lights the far side more than the near
  {float far=(1.-smoothstep(0.,.45,dp))*(1.-skm),near=smoothstep(.5,.9,dp);
   vec3 hzc=mix(mix(SKYHOR,SKYTOP,.3),vec3(.42,.45,.52),STORM*.6);
   c=mix(c,hzc*(.6+.4*dot(c,vec3(.333))),far*far*(.10+.14*SKYK+.10*STORM)*(1.-.5*NIGHT));
   c*=1.+SKYK*(1.-NIGHT)*.10*near*vec3(1.,.82,.55);
   c+=vec3(.72,.78,1.)*FLASH*(.08+.30*far)*(1.-skm);}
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
  // 12-18: not on the photo rows the sky painter covers (SKR = their bottom, 0 = none): it lit them but not the strip above (a step at the join)
  float nsk=SKR>0.?smoothstep(SKR-.005,SKR+.01,p.y):1.;
  L+=(vec3(.5,.56,.72)*exp(-mr*.8)*.22*MOONL*sk.r*(1.-cl.a*.5)+vec3(.6,.65,.8)*cl.a*exp(-mr*.45)*.3*MOONL)*nsk;
  L+=vec3(.03,.035,.06)*MOONL*NIGHT*(1.-sk.b)*1.5*nsk;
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
  // 12-17 Jason "reflect back the lilies up front": ivy pads are glossy, so they catch the sky (cool by day, warm
  // at sunset, silver under the moon), more on far pads (grazing angle), shimmering a little as they rock.
  float pad=fo*max(nearW,wa)*step(WTOP,p.y);
  if(pad>.01){float fr=mix(.2,.06,clamp((p.y-WTOP)/(1.-WTOP),0.,1.));
   float shm=.55+.45*n(vec2(p.x*ASP*60.,p.y*140.)+T*vec2(.15,.05)*(1.+2.*WIND));
   vec3 skc=mix(SKYHOR,SKYTOP,.35)*(1.-NIGHT)+vec3(.5,.56,.72)*MOONL*NIGHT;
   L+=skc*pad*fr*shm*smoothstep(.25,.6,dot(c0,vec3(.333)));}
  // "... the ground level of the banks": sunlight bounced off the rippling water dances on the banks and reeds
  // right beside it (caustics), only with the sun out; warm at a low sun.
  float bank=nearW*(1.-wa)*(1.-sk.r)*step(WTOP-.02,p.y);
  if(bank>.01&&SUP>.02){vec2 cq=vec2(p.x*ASP*26.,p.y*60.);
   float c1=n(cq+vec2(T*.35,T*.12)),c2=n(cq*1.7-vec2(T*.27,-T*.2));
   L+=mix(vec3(1.,.97,.88),vec3(1.,.7,.45),SUN.w)*pow(1.-abs(c1-c2),12.)*bank*SUP*.22;}
  gl_FragColor=vec4(L,1.);
 }}`;
  return { VS, FS };
})();
