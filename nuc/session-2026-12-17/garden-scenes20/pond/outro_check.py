"""12-17 intro/outro check (Jason: "all the other animations need an intro and outro ... longer outro that exits
them"). Counts live bugs / raindrops / flakes every second across weather and season changes: they should rise and
fall over seconds, never jump between 0 and full in one step."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1000, "height": 700})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8731/index.html?scene=ivy-pond"); pg.wait_for_timeout(2500)
    pg.click("button[data-k=time][data-v=day]")
    cnt = "(() => { const f = living.fx, on = a => a.filter(x => x.on).length; return `bugs ${on(f.bugs)} rain ${on(f.drops)} snow ${on(f.flakes)} flies ${f.lvl.flies.toFixed(2)}`; })()"
    for label, k, v, secs in (("calm (bugs in)", "weather", "calm", 8), ("rain (bugs out, rain in)", "weather", "rain", 10),
                              ("sun (rain out)", "weather", "sun", 8), ("winter (snow in)", "season", "winter", 6), ("summer (snow out)", "season", "summer", 8)):
        pg.click(f"button[data-k={k}][data-v={v}]"); seq = []
        for _ in range(secs): pg.wait_for_timeout(1000); seq.append(pg.evaluate(cnt))
        print(label + ":\n   " + "\n   ".join(seq[::2]))
    print("errors:", errs); br.close()
