"""screen.js: the hive hum is its own voice, checked on each layer tick (the hive can appear after Start; weather or
night or sounds-off fades it out)."""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, ("count", s.count(a), a[:80]); s = s.replace(a, b)
rep('''    const hp = beeTime() ? hivePan() : null;
    if (hp != null) { const v = await voice(["bees", "bee_hum"], 0.22, hp, 7000);
      if (v && beds === mine) { fade(v, 0.22, 10); beds.push(v); } else if (v) v.stop(); }
  }''', '''    hiveTick();
  }
  let hiveV = null;
  async function hiveTick() {
    const hp = S.amb && ctx && beeTime() ? hivePan() : null;
    if (hp == null) { if (hiveV && hiveV !== 1) { const v = hiveV; fade(v, 0, 6); setTimeout(v.stop, 6500); } if (hiveV !== 1) hiveV = null; return; }
    if (hiveV) return;
    hiveV = 1; const v = await voice(["bees", "bee_hum"], 0.22, hp, 7000);   // 1 = loading
    hiveV = v; if (v) fade(v, 0.22, 10);
  }''')
rep('''    if (!S.amb || !ctx || layers >= 2 || document.hidden) return;
    const [, names] = profile();''', '''    hiveTick();
    if (!S.amb || !ctx || layers >= 2 || document.hidden) return;
    const [, names] = profile();''')
open(p, "w").write(s); print("ok")
