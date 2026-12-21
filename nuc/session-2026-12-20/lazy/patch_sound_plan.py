"""screen.js 12-20 (Jason): lake sounds by time of day with random variety, and bees at the beehive.
- live clock gets "morning" (no location: 6-10 am; with location: 2.5 h after sunrise)
- garden profile: morning = dawn chorus (3, random), day = birds (3, random) over breeze or a distant river,
  evening = summer countryside / crickets, night = 3 cricket/insect beds (random) + owl layer
- a bed slot can be a list: one is picked at random, and each loop's cross-fade picks another one
- bees only where the hive is: hum panned to the hive, plus a fly-by now and then (clear daytime only)
Usage: python3 patch_sound_plan.py <path/to/screen.js>"""
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b, n=1):
    global s
    assert s.count(a) == n, ("count", s.count(a), a[:80]); s = s.replace(a, b)
# morning on the live clock
rep('''time: h < 6 || h >= 20 ? "night" : h >= 17 ? "evening" : "day"''',
    '''time: h < 6 || h >= 20 ? "night" : h < 10 ? "morning" : h >= 17 ? "evening" : "day"''', 2)
rep('''&daily=sunset,precipitation_sum''', '''&daily=sunrise,sunset,precipitation_sum''')
rep('''      const time = !c.is_day ? "night" : (sunset - now < 90 * 60e3 && sunset > now ? "evening" : "day");''',
    '''      const sunrise = new Date(j.daily.sunrise[di]);   // 12-20 morning = 2.5 h after sunrise (dawn chorus sounds)
      const time = !c.is_day ? "night" : now - sunrise < 150 * 60e3 && now > sunrise ? "morning" : (sunset - now < 90 * 60e3 && sunset > now ? "evening" : "day");''')
# garden profile
rep('''    garden: { clear: [["breeze_calm", "birds_morning"], ["bees", "cicadas"]],   // 12-18 wilderness only
      night: [["crickets_night"], ["breeze_calm"]],''',
'''    // 12-20 Jason: sounds by time of day; a [list] in a bed slot = one at random, another at each loop (Epidemic
    // Sound drops, converted to stereo + matched loudness). Bees are not here: they play at the hive (hiveBees).
    garden: { clear: [[["breeze_calm", "river_calm"], ["birds_morning", "countryside_summer", "park_birds"]], ["cicadas"]],
      morning: [["breeze_calm", ["dawn_chorus", "dawn_chorus_wind", "dawn_birdsong"]], ["birds_morning"]],
      evening: [["breeze_calm", ["countryside_summer", "night_crickets_wind"]], ["cicadas"]],
      night: [[["crickets_night", "night_insects", "night_crickets_wind"]], ["breeze_calm", "night_owl"]],''')
rep('''    if (sc.time === "night" && t.night) return t.night;
    return t.clear;''', '''    if (sc.time === "night" && t.night) return t.night;
    if ((sc.time === "morning" || sc.time === "evening") && t[sc.time]) return t[sc.time];
    return t.clear;''')
# pooled voices
rep('''  async function voice(name, gain, pan, cutoff) {
    let cur = await stream(name, true); if (!cur) return null;''',
'''  const other = (pool, not) => { const c = pool.filter((x) => x !== not); return pick(c.length ? c : pool); };
  async function voice(names, gain, pan, cutoff) {
    const pool = [].concat(names); let name = pick(pool);
    let cur = await stream(name, true); if (!cur) return null;''')
rep('''      wait = true; const nx = await stream(name, false); wait = false;''',
    '''      const nn = other(pool, name); wait = true; const nx = await stream(nn, nn !== name); wait = false;   // another clip: from a random point
      name = nn;''')
# bees at the hive
rep('''  async function startBeds() {''',
'''  // 12-20 Jason: bees belong to the beehive. The hang add-on puts a hive on a branch in about one load in three;
  // the hum is panned to where it hangs. Clear daytime only (no bees at night or in rain).
  function hivePan() {
    try { const d = frame.contentDocument, h = d && [...d.querySelectorAll("img")].find((i) => /\\/hive-/.test(i.src) && i.getBoundingClientRect().width);
      if (!h) return null; const r = h.getBoundingClientRect();
      return Math.max(-0.9, Math.min(0.9, ((r.left + r.width / 2) / d.documentElement.clientWidth) * 2 - 1)); } catch (e) { return null; }
  }
  const beeTime = () => { const sc = scene(); return (S.theme || "garden") === "garden" && sc.wx === "clear" && sc.time !== "night"; };
  async function startBeds() {''')
rep('''      fade(v, 0.55, 8); beds.push(v); }   // 12-18 the files are stereo now (sounds-st)
  }''', '''      fade(v, 0.55, 8); beds.push(v); }   // 12-18 the files are stereo now (sounds-st)
    const hp = beeTime() ? hivePan() : null;
    if (hp != null) { const v = await voice(["bees", "bee_hum"], 0.22, hp, 7000);
      if (v && beds === mine) { fade(v, 0.22, 10); beds.push(v); } else if (v) v.stop(); }
  }''')
rep('''    const [, names] = profile(); const pool = names.filter((x) => x !== "train_distant"); if (!pool.length) return;   // 12-18 train: own schedule''',
    '''    const [, names] = profile(); const pool = names.filter((x) => x !== "train_distant")   // 12-18 train: own schedule
      .concat(beeTime() && hivePan() != null ? ["bee_flyby"] : []); if (!pool.length) return;   // 12-20 a bee passes now and then''')
rep('''const MOVERS = new Set(["train_distant", "mower_distant", "whacker_distant", "horns_distant", "seagulls", "dog_distant"]);''',
    '''const MOVERS = new Set(["train_distant", "mower_distant", "whacker_distant", "horns_distant", "seagulls", "dog_distant", "bee_flyby"]);''')
open(p, "w").write(s); print("ok")
