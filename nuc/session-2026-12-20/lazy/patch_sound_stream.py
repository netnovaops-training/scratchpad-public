"""screen.js: stream nature sounds through <audio> players instead of unpacking whole clips (decodeAudioData).
Measured on live 12-20: 420 MB before Start -> 1,006 MB a minute after; turning sounds off freed nothing.
Usage: python3 patch_sound_stream.py <path/to/screen.js>"""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, ("not found once", a[:70]); s = s.replace(a, b)
rep('''  let ctx = null, master = null, buffers = {}, beds = [], layers = 0, layerTimer = 0;
  async function buf(name) {
    if (!(IDX.sounds || []).includes(name)) return null;
    // 12-18 audit: a failed clip (dropped request, non-200) used to stay cached as null all night; now it is forgotten
    // so the next startBeds/layerTick fetches it again
    if (!buffers[name]) buffers[name] = fetch(MEDIA + "sounds-st/" + name + ".opus").then((r) => { if (!r.ok) throw r.status; return r.arrayBuffer(); })
      .then((a) => ctx.decodeAudioData(a)).catch(() => { delete buffers[name]; return null; });
    return buffers[name];
  }
  function voice(b, gain, pan, cutoff) {
    const src = ctx.createBufferSource(); src.buffer = b; src.loop = true;
    const g = ctx.createGain(); g.gain.value = 0; const p = ctx.createStereoPanner(); p.pan.value = pan;
    const f = ctx.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = cutoff;
    src.connect(f).connect(p).connect(g).connect(master); src.start(0, rnd(0, b.duration));
    return { src, g, target: gain };
  }''',
'''  // 12-20 streamed: each playing clip is an <audio> player read a bit at a time and fed into the mixer. Was: whole
  // clip unpacked (6 min stereo = ~138 MB) and kept all night; live went 420 -> 1,006 MB in a minute and sounds off
  // freed nothing. Phones only let a player start later if a tap started it first: 8 are started (silent) in Start.
  let ctx = null, master = null, beds = [], layers = 0, layerTimer = 0;
  const players = [];
  function unlockPlayers() {
    const w = new DataView(new ArrayBuffer(46)), t = "RIFF\\0\\0\\0\\0WAVEfmt \\x10\\0\\0\\0\\x01\\0\\x01\\0\\x40\\x1f\\0\\0\\x80\\x3e\\0\\0\\x02\\0\\x10\\0data\\x02\\0\\0\\0";
    for (let i = 0; i < 44; i++) w.setUint8(i, t.charCodeAt(i));   // 1 silent sample, 8 kHz mono WAV (CSP allows blob:)
    const url = URL.createObjectURL(new Blob([w], { type: "audio/wav" }));
    for (let i = 0; i < 8; i++) { const a = new Audio(url); a.play().then(() => a.pause()).catch(() => {}); players.push({ a, src: null, busy: false }); }
  }
  function free(p) { const a = p.a; a.onerror = a.onloadedmetadata = null; a.pause(); a.removeAttribute("src"); a.load(); try { p.src.disconnect(); } catch (e) {} p.busy = false; }
  function stream(name, loop) {   // -> a playing player (not yet connected = silent) or null (missing file, failed load)
    return new Promise((ok) => {
      if (!ctx || !(IDX.sounds || []).includes(name)) return ok(null);
      let p = players.find((x) => !x.busy); if (!p) players.push(p = { a: new Audio(), src: null });
      p.busy = true; const a = p.a; a.loop = loop; a.preload = "auto";
      if (!p.src) p.src = ctx.createMediaElementSource(a);
      a.onerror = () => { free(p); ok(null); };
      a.onloadedmetadata = () => { a.onloadedmetadata = null; if (loop) a.currentTime = rnd(0, a.duration); a.play().then(() => ok(p), a.onerror); };
      a.src = MEDIA + "sounds-st/" + name + ".opus";
    });
  }
  async function voice(name, gain, pan, cutoff) {
    const p = await stream(name, true); if (!p) return null;
    const g = ctx.createGain(); g.gain.value = 0; const pn = ctx.createStereoPanner(); pn.pan.value = pan;
    const f = ctx.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = cutoff;
    p.src.connect(f).connect(pn).connect(g).connect(master);
    return { g, target: gain, stop: () => free(p) };
  }''')
rep('''    const old = beds; beds = [];
    old.forEach((v) => { fade(v, 0, 6); setTimeout(() => { try { v.src.stop(); } catch (e) {} }, 6500); });''',
'''    const old = beds, mine = beds = [];
    old.forEach((v) => { fade(v, 0, 6); setTimeout(v.stop, 6500); });''')
rep('''    for (const n of bedNames) { const b = await buf(n); if (!b) continue;
      const v = voice(b, 0.55, 0, 9000); fade(v, 0.55, 8); beds.push(v); }''',
'''    for (const n of bedNames) { const v = await voice(n, 0.55, 0, 9000); if (!v) continue;
      if (beds !== mine) { v.stop(); continue; }   // 12-20 weather changed while this one loaded: it would play forever
      fade(v, 0.55, 8); beds.push(v); }''')
rep('''    const n = pick(pool); const b = await buf(n); if (!b) return;
    const near = Math.random();                       // 0 = far, 1 = near: quieter, more muffled, panned wider when far
    const v = voice(b, 0.12 + near * 0.3, MOVERS.has(n) ? 0 : rnd(-0.8, 0.8) * (1 - near * 0.5), 900 + near * 5000);   // movers carry their own movement''',
'''    const n = pick(pool);
    const near = Math.random();                       // 0 = far, 1 = near: quieter, more muffled, panned wider when far
    const v = await voice(n, 0.12 + near * 0.3, MOVERS.has(n) ? 0 : rnd(-0.8, 0.8) * (1 - near * 0.5), 900 + near * 5000); if (!v) return;   // movers carry their own movement''')
rep('''setTimeout(() => { try { v.src.stop(); } catch (e) {} layers--; }, down * 1000 + 300);''',
    '''setTimeout(() => { v.stop(); layers--; }, down * 1000 + 300);''')
rep('''    const b = await buf("train_distant"); if (!b) return; trainHour = d.getHours();
    const src = ctx.createBufferSource(); src.buffer = b; const g = ctx.createGain(); g.gain.value = 0.5;''',
'''    const p = await stream("train_distant", false); if (!p) return; trainHour = d.getHours();
    const src = p.src; const g = ctx.createGain(); g.gain.value = 0.5;''')
rep('''    src.start(0, 0, 40);''', '''    setTimeout(() => free(p), 40e3);   // one 40 s pass''')
rep('''    ctx = new (window.AudioContext || window.webkitAudioContext)(); master = ctx.createGain(); master.connect(ctx.destination);
    await idxReady;''', '''    ctx = new (window.AudioContext || window.webkitAudioContext)(); master = ctx.createGain(); master.connect(ctx.destination);
    unlockPlayers();
    await idxReady;''')
rep('''  const quiet = (on) => { if (ctx) (on ? ctx.suspend() : ctx.resume()).catch(() => {});''',
    '''  const quiet = (on) => { if (ctx) (on ? ctx.suspend() : ctx.resume()).catch(() => {}); players.forEach((p) => { if (p.busy) on ? p.a.pause() : p.a.play().catch(() => {}); });''')
assert "buf(" not in s and "buffers" not in s and "src.stop" not in s
open(p, "w").write(s); print("patched", p)
