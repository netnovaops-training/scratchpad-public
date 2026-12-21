"""screen.js: streamed voices loop by cross-fading (3 s) into a fresh player near the end. <audio loop> left a
~20-40 ms dropout at the wrap (measured 12-20, breeze_calm, analyser level 0 at 0.00 s)."""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, ("not found once", a[:70]); s = s.replace(a, b)
rep('''  function stream(name, loop) {   // -> a playing player (not yet connected = silent) or null (missing file, failed load)''',
    '''  function stream(name, rand) {   // -> a playing player (not yet connected = silent) or null (missing file, failed load)''')
rep('''p.busy = true; const a = p.a; a.loop = loop; a.preload = "auto";''', '''p.busy = true; const a = p.a; a.loop = false; a.preload = "auto";''')
rep('''if (loop) a.currentTime = rnd(0, a.duration);''', '''if (rand) a.currentTime = rnd(0, a.duration - 8);''')
rep('''  async function voice(name, gain, pan, cutoff) {
    const p = await stream(name, true); if (!p) return null;
    const g = ctx.createGain(); g.gain.value = 0; const pn = ctx.createStereoPanner(); pn.pan.value = pan;
    const f = ctx.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = cutoff;
    p.src.connect(f).connect(pn).connect(g).connect(master);
    return { g, target: gain, stop: () => free(p) };
  }''',
'''  // 12-20 loops itself: near the end a fresh player of the same clip fades in over 3 s while this one fades out
  // (<audio loop> left a 20-40 ms dropout at the wrap, the old unpacked clips had none)
  async function voice(name, gain, pan, cutoff) {
    let cur = await stream(name, true); if (!cur) return null;
    const g = ctx.createGain(); g.gain.value = 0; const pn = ctx.createStereoPanner(); pn.pan.value = pan;
    const f = ctx.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = cutoff;
    f.connect(pn).connect(g).connect(master);
    const join = (p, v) => { p.g = ctx.createGain(); p.g.gain.value = v; p.src.connect(p.g).connect(f); };
    join(cur, 1);
    let wait = false, done = false;
    const tick = setInterval(async () => {
      if (done || wait || cur.a.currentTime < cur.a.duration - 4) return;
      wait = true; const nx = await stream(name, false); wait = false;
      if (!nx) return; if (done) return free(nx);
      join(nx, 0); const t = ctx.currentTime, old = cur; cur = nx;
      nx.g.gain.setValueAtTime(0, t); nx.g.gain.linearRampToValueAtTime(1, t + 3);
      old.g.gain.setValueAtTime(1, t); old.g.gain.linearRampToValueAtTime(0, t + 3);
      setTimeout(() => free(old), 3500);
    }, 500);
    return { g, target: gain, stop: () => { done = true; clearInterval(tick); free(cur); } };
  }''')
open(p, "w").write(s); print("ok")
