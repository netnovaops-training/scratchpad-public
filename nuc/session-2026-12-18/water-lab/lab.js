/* 12-18 live-water lab: no pre-rendered water. Each frame the land (sky + shore + sprites) is drawn on a 2D canvas;
   a WebGL pass mirrors it below the shoreline and bends the mirror with moving ripple normals (wind, rain rings),
   darker and bluer toward the viewer. Any sprite placed on the land gets its reflection for free. */
(() => {
  "use strict";
  const cv = document.getElementById("v"), gl = cv.getContext("webgl", { premultipliedAlpha: false });
  const land = document.createElement("canvas"), lx = land.getContext("2d");
  const wind = document.getElementById("wind"), rain = document.getElementById("rain");
  const SHORE = .46;                                   // waterline as a share of height
  const load = (s) => new Promise((ok) => { const i = new Image(); i.onload = () => ok(i); i.src = s; });
  const sprites = [   // x, baseline y (share), height (share), sway stiffness
    { src: "treeline2-s51.webp", x: .5, y: SHORE + .005, h: .34, k: .25, w: 1.0 },
    { src: "oak2-s11.webp", x: .2, y: SHORE + .01, h: .44, k: .5 },
    { src: "willow2-s37.webp", x: .8, y: SHORE + .012, h: .4, k: .9 },
  ];
  function sky(W, H) {
    const g = lx.createLinearGradient(0, 0, 0, H * SHORE);
    g.addColorStop(0, "#5f86c4"); g.addColorStop(.7, "#b9cde6"); g.addColorStop(1, "#e9d9bf");
    lx.fillStyle = g; lx.fillRect(0, 0, W, H * SHORE + 2);
  }
  function drawLand(t, W, H) {
    lx.clearRect(0, 0, W, H); sky(W, H);
    const wv = +wind.value;
    for (const s of sprites) {
      if (!s.img) continue;
      const h = s.h * H, w = s.w ? s.w * W : h * s.img.width / s.img.height, bx = s.x * W, by = s.y * H;
      const lean = Math.sin(t * (1.1 + s.k) + s.x * 7) * (.006 + .04 * wv * wv) * s.k + .02 * wv * s.k;   // crown leans, base fixed
      lx.save(); lx.translate(bx, by); lx.transform(1, 0, -lean, 1, 0, 0); lx.drawImage(s.img, -w / 2, -h, w, h); lx.restore();
    }
  }
  const VS = "attribute vec2 p;varying vec2 uv;void main(){uv=p*.5+.5;uv.y=1.-uv.y;gl_Position=vec4(p,0,1);}";
  const FS = `precision mediump float;varying vec2 uv;uniform sampler2D L;uniform float T,S,WIND,RAIN,ASP;
  float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5);}
  float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
  void main(){
    if(uv.y<S){gl_FragColor=texture2D(L,uv);return;}
    float d=(uv.y-S)/(1.-S);                                   // 0 at the shore, 1 at the viewer
    vec2 q=vec2(uv.x*ASP,uv.y)*mix(90.,18.,d);                 // ripples look smaller far away
    float sp=.4+2.2*WIND;
    vec2 nr=vec2(n(q+vec2(T*sp,0.))-n(q-vec2(T*sp*.7,1.3)),n(q*1.3+vec2(0.,T*sp*.6))-n(q*.8-vec2(2.1,T*sp)))*(.004+.02*WIND)*(.4+d);
    for(int i=0;i<6;i++){ if(RAIN<.02)break; vec2 c=vec2(h(vec2(float(i),floor(T*.9+float(i)*.37))),S+h(vec2(floor(T*.9+float(i)*.37),float(i)))*(1.-S));
      float ph=fract(T*.9+float(i)*.37),r=length(vec2((uv.x-c.x)*ASP,(uv.y-c.y)*2.4));
      nr+=normalize(vec2((uv.x-c.x)*ASP,uv.y-c.y)+1e-4)*sin(r*260.-ph*30.)*exp(-r*40.)*(1.-ph)*.012*RAIN; }
    vec2 ru=vec2(uv.x,2.*S-uv.y)+nr;                           // mirror across the waterline, bent by the ripples
    ru.y=clamp(ru.y,0.,S-.001);
    vec3 refl=texture2D(L,ru).rgb;
    vec3 deep=vec3(.06,.12,.16);
    float fres=.55+.4*(1.-d);                                  // shallow view = more mirror
    vec3 col=mix(deep,refl*vec3(.86,.92,.96),fres);
    col+=vec3(1.)*pow(max(0.,nr.x*40.),3.)*.12;                // small glints on the ripple crests
    col=mix(col,col*.82,smoothstep(.0,.04,d)*smoothstep(.04,0.,d)*0.+(1.-smoothstep(0.,.012,d))*.35);   // dark seam at the shore
    gl_FragColor=vec4(col,1.);
  }`;
  const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw gl.getShaderInfoLog(o); return o; };
  const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(pr); gl.useProgram(pr);
  const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const ap = gl.getAttribLocation(pr, "p"); gl.enableVertexAttribArray(ap); gl.vertexAttribPointer(ap, 2, gl.FLOAT, false, 0, 0);
  const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  const U = (n) => gl.getUniformLocation(pr, n);
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  function size() { const d = Math.min(devicePixelRatio || 1, 1.5); cv.width = land.width = Math.round(innerWidth * d); cv.height = land.height = Math.round(innerHeight * d); gl.viewport(0, 0, cv.width, cv.height); }
  addEventListener("resize", size); size();
  let last = 0;
  function frame(ms) {
    requestAnimationFrame(frame);
    if (ms - last < 33) return; last = ms;                      // 30 fps is plenty for water
    const t = reduce ? 0 : ms / 1000;
    drawLand(t, land.width, land.height);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, land);
    gl.uniform1f(U("T"), t); gl.uniform1f(U("S"), SHORE); gl.uniform1f(U("WIND"), +wind.value); gl.uniform1f(U("RAIN"), +rain.value);
    gl.uniform1f(U("ASP"), cv.width / cv.height); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }
  Promise.all(sprites.map((s) => load(s.src).then((i) => { s.img = i; }))).then(() => requestAnimationFrame(frame));
})();
