"""How-to video for Print Dammit (G9, 12-21 AFK; Jason: "very slowly walk her through with words how each feature
works ... sections ... taps ... install as an app on a simulated phone ... sharing ... scanning ... printing").
DRAFT for Jason's OK; nothing is sent to Mom or Zanetta.

One slow take on a phone-size screen (412 x 900, recorded at 2x), signed in through a TEMPORARY Mom device link
(made on msdee, never printed, switched off at the end). Each part starts with a title card, then big captions and
a tap circle on every tap. Nothing is printed, sent, saved or uploaded: Print / Send / Use this photo are pointed
at, never pressed. Colours follow the page address: / = Mom (purple), /casey = Zanetta (pink), /jason = Jason.
  python walkthrough.py mom|casey|jason      -> video/out/<who>-raw.webm + step pictures for the PDF
Then make_mp4.ps1 / ffmpeg turns it into H.264 MP4 (see README).
"""
import os
import io
import json
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

WHO = sys.argv[1] if len(sys.argv) > 1 else "mom"
PATH = {"mom": "/", "casey": "/casey", "jason": "/jason"}[WHO]
NAME = {"mom": "Mom", "casey": "Zanetta", "jason": "Jason"}[WHO]
DEV = {"mom": "mom", "casey": "z", "jason": "jason"}[WHO]   # 12-21 Jason: "my version with my docs", Casey with hers
Q = sys.argv[2] if len(sys.argv) > 2 else {"mom": "va", "casey": "cook", "jason": "resume"}[WHO]
SITE = "https://msdee.example.com"
OUT = Path(__file__).with_name("out"); OUT.mkdir(exist_ok=True)
SHOTS = OUT / f"{WHO}-steps"; SHOTS.mkdir(exist_ok=True)
CAM = OUT / "flyer.mjpeg"
DEMO = "Video demo (temp)"
steps = []   # (picture file, caption) for the PDF

# a fake camera picture: a VA class flyer on a table
im = Image.new("RGB", (1280, 720), (70, 52, 40)); dr = ImageDraw.Draw(im)
dr.rectangle((490, 141, 790, 521), fill=(246, 246, 240)); f = ImageFont.truetype("arial.ttf", 22)
for i, t in enumerate(["VA North Las Vegas", "Monthly Class", "Healthy Cooking", "3rd Tuesday 10am-noon", "Room 1B"]):
    dr.text((505, 160 + i * 40), t, fill=(25, 25, 25), font=f)
b = io.BytesIO(); im.save(b, "JPEG", quality=90); CAM.write_bytes(b.getvalue() * 30)

OVERLAY = """
(() => {
  if (document.getElementById('vcap')) return;
  const s = document.createElement('style'); s.textContent = `
  #vcap{position:fixed;left:10px;right:10px;bottom:14px;z-index:2147483647;background:rgba(20,10,30,.88);color:#fff;
    font:700 25px/1.3 system-ui,sans-serif;padding:14px 16px;border-radius:16px;text-align:center;pointer-events:none}
  #vcap[hidden]{display:none}
  #vcard{position:fixed;inset:0;z-index:2147483647;display:flex;flex-direction:column;align-items:center;justify-content:center;
    gap:14px;background:var(--bolt,#7a4fb3);color:#fff;font:800 34px/1.25 system-ui,sans-serif;text-align:center;padding:30px}
  #vcard small{font-size:22px;font-weight:600;opacity:.9}#vcard[hidden]{display:none}
  .vtap{position:fixed;z-index:2147483647;width:64px;height:64px;margin:-32px 0 0 -32px;border-radius:50%;
    border:6px solid #ffd54a;background:rgba(255,213,74,.35);pointer-events:none}
  #vmock{position:fixed;inset:0;z-index:2147483646;pointer-events:none}`;
  document.head.append(s);
  for (const id of ['vcap','vcard']) { const d = document.createElement('div'); d.id = id; d.hidden = true; document.documentElement.append(d); }
  window.vSay = t => { const c = document.getElementById('vcap'); c.textContent = t; c.hidden = !t; };
  window.vCard = (t, sub) => { const c = document.getElementById('vcard'); c.innerHTML = t ? t + (sub ? '<small>' + sub + '</small>' : '') : ''; c.hidden = !t; };
  window.vTap = (x, y) => { const d = document.createElement('div'); d.className = 'vtap'; d.style.left = x + 'px'; d.style.top = y + 'px';
    document.documentElement.append(d); setTimeout(() => d.remove(), 2200); };
})();
"""


def ssh(cmd):
    return subprocess.run(["ssh", "pat", cmd], capture_output=True, text=True, timeout=120)


def main():
    r = ssh(f"docker exec printdammit python3 /app/devices.py new '{DEMO}' {DEV}")
    link = r.stdout.strip()
    if r.returncode or "/d/" not in link:
        sys.exit("could not make the demo link")
    try:
        run(link)
    finally:   # the demo link never outlives the recording (12-21 fix: the old one-liner failed silently)
        off = ("import devices; rows=devices._load(); [r.update(off=1) for r in rows if r['name']=='" + DEMO + "']; "
               "devices._save(rows); print(sum(1 for r in rows if r['name']=='" + DEMO + "' and not r.get('off')))")
        r = ssh(f'docker exec printdammit python3 -c "{off}"')
        clean = ("import json,pathlib; p=pathlib.Path('/data/queue.json'); q=json.loads(p.read_text()); "
                 "k=[x for x in q if x['name']!='Sample VA class flyer.jpg']; "
                 "[f.unlink() for x in q if x not in k for f in pathlib.Path('/data/files').glob(x['id']+'*')]; "
                 "t=p.with_suffix('.tmp'); t.write_text(json.dumps(k)); t.replace(p); print(len(q)-len(k))")
        print("sample flyers removed:", ssh(f'docker exec printdammit python3 -c "{clean}"').stdout.strip())   # also after a stopped run
        print("demo links still on:", r.stdout.strip(), r.stderr.strip()[-200:])
        if r.stdout.strip() != "0":
            print("WARNING: demo link may still be on; switch it off in the Devices card")


def run(link):
    with sync_playwright() as p:
        br = p.chromium.launch(args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                     f"--use-file-for-fake-video-capture={CAM}"])
        ctx = br.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=2, is_mobile=True,
                             has_touch=True, permissions=["camera"],
                             record_video_dir=str(OUT), record_video_size={"width": 412, "height": 900})   # = viewport (bigger only fills a corner)
        pg = ctx.new_page(); errs = []
        t0 = time.monotonic()   # the recording starts with the page: caption times in the video = now - t0
        def at(): return round(time.monotonic() - t0, 1)
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.goto(link, wait_until="load")                      # device link -> cookie -> Mom's page
        if PATH != "/":
            pg.goto(SITE + PATH, wait_until="load")
        pg.wait_for_timeout(2500); pg.evaluate(OVERLAY)

        SLOW = float(os.environ.get("PD_SLOW", "1"))   # PD_SLOW=0.15 = quick rehearsal
        #  # recorded at normal pace; howto_refresh.sh slows the finished MP4 x2 with ffmpeg (12-21)
        def wait(s): pg.wait_for_timeout(int(s * SLOW * 1000))
        def say(t, s=4.5, shot=True):
            ts = at(); pg.evaluate("t => vSay(t)", t); wait(s)
            if t and not shot:
                steps.append(("", t, ts))
            if shot and t:
                f = SHOTS / f"{len(steps):02d}.png"; pg.evaluate("vSay('')"); pg.screenshot(path=str(f)); pg.evaluate("t => vSay(t)", t)
                steps.append((f.name, t, ts))
        num = [0]
        def card(_n, t, sub=""):   # parts number themselves, so a new part can go anywhere
            num[0] += 1; n = num[0]
            ts = at(); pg.evaluate("([t, s]) => { vSay(''); vCard(t, s); }", [f"Part {n}<br>{t}", sub]); wait(3.2); pg.evaluate("vCard('')")
            steps.append(("", f"Part {n}: {t}", ts))
        def tap(sel, click=True):
            el = pg.locator(sel).first; el.scroll_into_view_if_needed(); wait(.6)
            bx = el.bounding_box(); pg.evaluate("([x, y]) => vTap(x, y)", [bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2]); wait(.9)
            if click: el.click()
            wait(1.2)
        def again(): pg.evaluate(OVERLAY)

        pg.evaluate("([t, s]) => vCard(t, s)", [f"Print Dammit<br>{NAME}'s how-to", f"Made for {NAME}, with {NAME}'s own papers. Slow, one step at a time."]); wait(4); pg.evaluate("vCard('')")

        # 1. install (simulated: the browser's own menu can't be filmed)
        card(1, "Put it on your phone", "Like an app, signed in for good")
        say("Open the link Jason sent you. You are signed in. No password.")
        pg.evaluate("""() => { const m = document.createElement('div'); m.id = 'vmock'; m.innerHTML = `
          <div style="position:absolute;top:8px;right:8px;width:250px;background:#fff;color:#222;border-radius:12px;box-shadow:0 8px 30px rgba(0,0,0,.35);font:500 20px system-ui;padding:6px 0">
          <div style="padding:12px 18px">New tab</div><div style="padding:12px 18px">Bookmarks</div><div style="padding:12px 18px">History</div>
          <div id="vinst" style="padding:12px 18px;background:#ece4f7;font-weight:800">&#8853; Install app</div><div style="padding:12px 18px">Settings</div></div>
          <div style="position:absolute;top:10px;right:270px;font:800 30px system-ui;color:#222">&#8942;</div>`; document.documentElement.append(m); }""")
        say("Tap the 3 dots at the top right of Chrome.", 4)
        bx = pg.locator("#vinst").bounding_box(); pg.evaluate("([x, y]) => vTap(x, y)", [bx["x"] + 120, bx["y"] + 22]); wait(1)
        say("Then tap Install app (or Add to Home screen).", 4.5)
        pg.evaluate("""() => { document.getElementById('vmock').innerHTML = `<div style="position:absolute;inset:0;background:rgba(0,0,0,.45)"></div>
          <div style="position:absolute;left:30px;right:30px;top:300px;background:#fff;color:#222;border-radius:16px;padding:22px;font:600 22px system-ui">
          Install app?<div style="margin:14px 0;font-weight:800">&#128424; Print Dammit</div>
          <div style="display:flex;justify-content:flex-end;gap:24px"><span>Cancel</span><span id="vok" style="color:#6a3fb0;font-weight:800">Install</span></div></div>`; }""")
        bx = pg.locator("#vok").bounding_box(); pg.evaluate("([x, y]) => vTap(x, y)", [bx["x"] + 30, bx["y"] + 12]); wait(1)
        say("Tap Install. Now Print Dammit is on your home screen. Tap it like any app.", 5)
        pg.evaluate("() => document.getElementById('vmock').remove()")
        say("Clear your browser? The app still opens. Lost your link? Go to msdee.example.com/link. Jason OKs it and a new one comes to your email.", 6)

        # notifications (12-21 Jason: "installing notifications"); the browser's own prompt is simulated
        card(0, "Turn on notes", "Know when a paper comes, or toner runs low")
        al = pg.locator("#alertsbtn")
        if al.count() and al.first.is_visible():
            tap("#alertsbtn", click=False)
            say("At the top, under Finish setting up, tap Turn on printer alerts.", 4.5)
        else:
            say("At the top of your page, under Finish setting up, tap Turn on printer alerts.", 4.5)
        pg.evaluate("""() => { const m = document.createElement('div'); m.id = 'vmock'; m.innerHTML = `<div style="position:absolute;inset:0;background:rgba(0,0,0,.45)"></div>
          <div style="position:absolute;left:30px;right:30px;top:280px;background:#fff;color:#222;border-radius:16px;padding:22px;font:600 22px system-ui">
          msdee.example.com wants to show notifications<div style="display:flex;justify-content:flex-end;gap:24px;margin-top:18px"><span>Block</span><span id="vallow" style="color:#6a3fb0;font-weight:800">Allow</span></div></div>`; document.documentElement.append(m); }""")
        bx = pg.locator("#vallow").bounding_box(); pg.evaluate("([x, y]) => vTap(x, y)", [bx["x"] + 25, bx["y"] + 12]); wait(1)
        say("Tap Allow. Now your phone tells you when family sends you a paper or asks for a scan, and when the printer needs paper or toner.", 6.5)
        pg.evaluate("() => document.getElementById('vmock').remove()")

        # 2. find
        card(2, "Find any paper", "Type a word, see your papers")
        tap("#findq"); pg.locator("#findq").press_sequentially(Q, delay=600)
        say(f"Tap the search box and type a word, like {Q}.", 3.5)
        pg.keyboard.press("Enter"); pg.wait_for_selector(".hit", timeout=60000); wait(1)
        say("Your papers show up, with the words you looked for.", 4.5)
        tap(".hit"); pg.wait_for_selector("#viewer[open] .print", timeout=60000); again()
        say("Tap a paper to see it big. Scroll down for the other pages.", 4.5)

        # 3. print
        card(3, "Print it, from anywhere", "Home printer, even when you are away")
        tap("#viewer .print", click=False)
        say("Tap Print. It prints on the printer at home, even if you are across town or overseas.", 5.5)

        # 4. share
        card(4, "Share it", "With family, or by text, Messenger or email")
        tap("#viewer .share"); pg.wait_for_selector("#sharesheet[open]", timeout=10000)
        say("Tap Share. Tick who should get it. They get it at the top of their page and by email.", 5.5)
        tap("#sharesheet input[type=checkbox]")
        tap("#sharesheet .sout input", click=False)
        say("Someone outside the family? Type their email under Email it to someone else. They can write back to you.", 6)
        tap("#sharesheet [data-s=apps]", click=False)
        say("Or tap Text, Messenger, email… to pick an app. Then you can share to the next one too.", 5.5)
        tap("#sharesheet [data-s=close]")

        # 5. fix the words
        card(5, "Fix the words", "Change a paper, keep the original")
        tap("#viewer .fixw"); pg.wait_for_selector("#editor[open] textarea", timeout=60000)
        say("Tap Fix the words. Change any word, or remove a part with the X.", 5)
        say("Tap Save a new copy. Your original paper stays as it was.", 4.5)
        tap("#editor .cancel"); tap("#viewer .back")
        if pg.locator("#viewer[open]").count():
            pg.keyboard.press("Escape"); wait(.8)

        # 6. scan
        card(6, "Scan a paper", "On the printer glass or feeder")
        pg.goto(SITE + PATH, wait_until="load"); wait(2); again()
        tap("#scanbtn"); pg.wait_for_selector("#scanbox:not([hidden])", timeout=10000)
        say("Tap Scan a paper. Put the paper face down on the glass, then tap From the glass.", 5.5)
        say("When it is done you can Share it, Download it or Print a copy.", 4.5)
        tap("#scanclose")

        # notes (12-22): camera is not opened on film, only shown
        card(7, "Scan to notes", "Get the links, phone numbers and dates off a paper")
        tap("#notes .ntscan", click=False)
        say("Tap Scan to notes and hold your phone over the page. It reads the words for you.", 6)
        say("Then tap a link to open it, or a phone number to call. You can copy, share or download the note. Only you can see your notes.", 7.5)

        # 7. photo
        card(7, "Take a photo of a paper", "For flyers and letters away from the printer")
        tap("#camchip"); pg.wait_for_selector("#scan2[open]", timeout=10000); again()   # 12-22: the scanner is #scan2 (cam.js), not the old #snap
        say("Tap Scan with camera. Hold the phone flat over the paper.", 3.5, shot=False)
        try: pg.wait_for_selector("#scan2 .s2done:not([hidden])", timeout=20000)
        except Exception: pg.locator("#scan2 .s2take").click(); pg.wait_for_selector("#scan2 .s2done:not([hidden]), #scan2 .s2corner:not([hidden])", timeout=20000)
        if pg.locator("#scan2 .s2corner:not([hidden])").count(): pg.locator("#scan2 .s2cok").click(); wait(1)
        say("Hold still and it takes the picture by itself. Or tap Take it now.", 4.5)
        say("Can you read the words? Tap Use this page. More pages? Add another one after.", 5)
        tap("#scan2 .s2again", click=False); pg.evaluate("document.getElementById('scan2').close()"); wait(1)

        # make it shorter (12-21 Jason: "how it can help them with condensing information")
        card(0, "Make it shorter", "Long paper? Get just what you need")
        # a sample flyer is added for this part only and removed right after (nothing is printed)
        import base64
        fb = io.BytesIO(); im.crop((470, 120, 810, 540)).save(fb, "JPEG", quality=90)
        demo = pg.evaluate("""async b64 => { const b = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
          const r = await fetch('/api/upload', {method:'PUT', headers:{'X-Requested-With':'printdammit','X-Filename':'Sample VA class flyer.jpg'}, body:b});
          return (await r.json()).id || ''; }""", base64.b64encode(fb.getvalue()).decode())
        pg.reload(wait_until="load"); wait(4); again()
        q = pg.locator("#queue .action")
        if q.count():
            pg.locator("#queue .extras > summary").first.scroll_into_view_if_needed(); wait(.6)   # 12-22: the choices sit under "More"
            say("Every paper you add or scan waits here. Tap More to see what it can do.", 5)
            tap("#queue .extras > summary")
            q.first.select_option("short"); wait(1)
            say("Just what I need makes it short. Top 5 gives the 5 most important things. One-page quick glance fits it on one page.", 7)
            q.first.select_option("todo"); wait(1)
            say("What do I really need to do? lists only the things you have to do, with the dates.", 5.5)
            tap("#queue .nicer:not(.summary)", click=False)
            say("Tap Make it. A new, shorter copy shows up in a minute. Your original stays as it was.", 5.5)
        else:
            say("Every paper you add or scan waits on your page. Pick Just what I need, Top 5 or One-page quick glance, then tap Make it.", 7)
            say("A new, shorter copy shows up in a minute. Your original stays as it was.", 4.5)

        if demo:
            pg.evaluate("""id => fetch('/api/delete', {method:'POST', headers:{'X-Requested-With':'printdammit','Content-Type':'application/json'}, body: JSON.stringify({id})})""", demo)
            pg.reload(wait_until="load"); wait(2); again()

        # 8. ask for a scan
        card(8, "Ask someone to scan", "Need a paper from home?")
        tap("#askscan summary"); pg.locator("#askwhat").press_sequentially("my blue folder", delay=120)
        if not pg.locator("#askto input").count():   # 12-22: missing once in a full-pace run, never in rehearsals; say what the page looked like, reload once
            print("ask card empty:", pg.evaluate("[location.pathname, document.readyState, document.getElementById('askto')?.outerHTML.slice(0,120)]"), errs)
            pg.reload(wait_until="load"); wait(3); again(); tap("#askscan summary"); pg.locator("#askwhat").fill("my blue folder")
        tap("#askto input")
        say("Say what you need and tick who to ask. It shows at the top of their page.", 5.5)

        # 9. sent to you
        card(9, "Sent to you", "Papers and asks from family")
        pg.evaluate("scrollTo(0,0)"); wait(1)
        say("Papers your family sends you show at the very top, under Sent to you. Tap Done when you have it.", 6)

        ts = at(); pg.evaluate("([t, s]) => vCard(t, s)", ["That's it!", "Questions? Ask Jason."]); wait(4)
        steps.append(("", "That's it! Questions? Ask Jason.", ts))
        print("errors:", errs)
        ctx.close(); vid = pg.video.path(); br.close()
    Path(vid).replace(OUT / f"{WHO}-raw.webm")
    (OUT / f"{WHO}-steps.json").write_text(json.dumps(steps, indent=1))
    print("video:", OUT / f"{WHO}-raw.webm", "steps:", len(steps))


if __name__ == "__main__":
    main()
