"""12-18 stereo sounds in the screensaver mixer (screen.js, in place on the NUC; idempotent):
- clips from media/sounds-st/ (FFmpeg Haas + pedalboard reverb/chorus beds; pyroomacoustics movers)
- beds: one stereo voice again (the two-copies trick was for the mono files)
- movers keep their own left/right movement: the mixer does not pan them
- train (Jason): never in the random mix; once an hour at 20 past, one pass, left->right or right->left at random"""
import pathlib
f = pathlib.Path("/mnt/vault/media/screensaver/app/screen.js"); t = f.read_text()
def sub(a, b):
    global t; assert t.count(a) == 1, a[:70]; t = t.replace(a, b)
if "sounds-st/" not in t:
    sub('fetch(MEDIA + "sounds/" + name + ".opus")', 'fetch(MEDIA + "sounds-st/" + name + ".opus")')
    sub("      for (const pan of [-0.75, 0.75]) { const v = voice(b, 0.4, pan + rnd(-0.1, 0.1), 9000); fade(v, 0.4, 8); beds.push(v); } }\n",
        "      const v = voice(b, 0.55, 0, 9000); fade(v, 0.55, 8); beds.push(v); }   // 12-18 the files are stereo now (sounds-st)\n")
    sub("    const [, names] = profile(); const n = pick(names); const b = await buf(n); if (!b) return;\n",
        "    const [, names] = profile(); const pool = names.filter((x) => x !== \"train_distant\"); if (!pool.length) return;   // 12-18 train: own schedule\n"
        "    const n = pick(pool); const b = await buf(n); if (!b) return;\n")
    sub("    const v = voice(b, 0.12 + near * 0.3, rnd(-0.8, 0.8) * (1 - near * 0.5), 900 + near * 5000);\n",
        "    const v = voice(b, 0.12 + near * 0.3, MOVERS.has(n) ? 0 : rnd(-0.8, 0.8) * (1 - near * 0.5), 900 + near * 5000);   // movers carry their own movement\n")
    sub("  function setAmbVol() {",
        "  // 12-18 Jason: \"if the train is coming, it needs to go from one speaker to the next\" + \"it can also play in reverse\n"
        "  // ... once an hour on the 20s\": the clip holds 40 s passes (quiet far left -> loud middle -> quiet far right); at\n"
        "  // hh:20 one pass plays, sides swapped half the time (= right to left), only where the scene has a train.\n"
        "  const MOVERS = new Set([\"train_distant\", \"mower_distant\", \"whacker_distant\", \"horns_distant\", \"seagulls\", \"dog_distant\"]);\n"
        "  let trainHour = -1;\n"
        "  async function trainTick() {\n"
        "    const d = new Date(); if (d.getMinutes() !== 20 || trainHour === d.getHours() || !S.amb || !ctx || document.hidden) return;\n"
        "    if (!profile()[1].includes(\"train_distant\") && !profile()[0].includes(\"train_distant\")) return;\n"
        "    const b = await buf(\"train_distant\"); if (!b) return; trainHour = d.getHours();\n"
        "    const src = ctx.createBufferSource(); src.buffer = b; const g = ctx.createGain(); g.gain.value = 0.5;\n"
        "    const sp = ctx.createChannelSplitter(2), mg = ctx.createChannelMerger(2), rev = Math.random() < 0.5;\n"
        "    src.connect(sp); sp.connect(mg, 0, rev ? 1 : 0); sp.connect(mg, 1, rev ? 0 : 1); mg.connect(g).connect(master);\n"
        "    src.start(0, 0, 40);\n"
        "  }\n"
        "  setInterval(trainTick, 15e3);\n"
        "  function setAmbVol() {")
    f.write_text(t)
print("ok")
