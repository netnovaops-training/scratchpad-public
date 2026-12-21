"""screen.js follow-up: correct RIFF size in the silent WAV, and the unlock pause() must not stop a real sound."""
import sys
p = sys.argv[1]; s = open(p).read()
a = r'''t = "RIFF\0\0\0\0WAVE'''
assert s.count(a) == 1, "riff"; s = s.replace(a, r'''t = "RIFF\x26\0\0\0WAVE''')
b = '''for (let i = 0; i < 8; i++) { const a = new Audio(url); a.play().then(() => a.pause()).catch(() => {}); players.push({ a, src: null, busy: false }); }'''
assert s.count(b) == 1, "loop"
s = s.replace(b, '''for (let i = 0; i < 8; i++) { const p = { a: new Audio(url), src: null, busy: false }; players.push(p);
      p.a.play().then(() => { if (!p.busy) p.a.pause(); }).catch(() => {}); }   // not if a sound already took this player''')
open(p, "w").write(s); print("ok")
