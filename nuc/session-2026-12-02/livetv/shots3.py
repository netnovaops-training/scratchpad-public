"""Live TV screenshots via an SSH tunnel to Jellyfin (127.0.0.1:18096), as the temp user shot-temp.
argv: OUTDIR. Password is read from the NUC over ssh into memory; never printed or saved here."""
import json, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
out = sys.argv[1]; B = "http://127.0.0.1:18096"
pw = subprocess.run(["ssh", "server@100.64.0.10", "cat sandbox/t-invite/out/shot-pw"], capture_output=True, text=True).stdout.strip()
hdr = 'MediaBrowser Client="Jellyfin Web", Device="shots", DeviceId="shots-1202", Version="10.11.9"'
req = urllib.request.Request(B + "/Users/AuthenticateByName", data=json.dumps({"Username": "shot-temp", "Pw": pw}).encode(),
                             headers={"Content-Type": "application/json", "Authorization": hdr})
a = json.loads(urllib.request.urlopen(req, timeout=30).read())
sid = json.loads(urllib.request.urlopen(urllib.request.Request(B + "/System/Info/Public"), timeout=30).read())["Id"]
creds = {"Servers": [{"Id": sid, "AccessToken": a["AccessToken"], "UserId": a["User"]["Id"], "ManualAddress": B,
                      "LocalAddress": B, "LastConnectionMode": 2, "DateLastAccessed": int(time.time() * 1000)}]}
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1400, "height": 900}, color_scheme="dark")
    ctx.add_init_script(f"localStorage.setItem('jellyfin_credentials', {json.dumps(json.dumps(creds))});")
    pg = ctx.new_page()
    pg.goto(B + "/web/#/livetv.html?tab=0"); pg.wait_for_timeout(9000)
    pg.screenshot(path=f"{out}/2-programs.png", full_page=True); print("programs")
    pg.goto(B + "/web/#/livetv.html?tab=2"); pg.wait_for_timeout(9000)
    pg.screenshot(path=f"{out}/3-channels.png"); print("channels")
    pg.goto(B + "/web/#/livetv.html?tab=1"); pg.wait_for_timeout(9000)
    pg.screenshot(path=f"{out}/1-guide.png"); print("guide")
    pg.mouse.click(90, 174); pg.wait_for_timeout(2500)
    pg.locator(".dialog label", has_text="Movies").first.click(); pg.wait_for_timeout(800)
    pg.screenshot(path=f"{out}/4-guide-filter.png"); print("filter dialog")
    btn = pg.locator(".dialog button", has_text="Save")
    if btn.count(): btn.first.click()
    else: pg.keyboard.press("Escape")
    pg.wait_for_timeout(7000)
    pg.screenshot(path=f"{out}/5-guide-movies-only.png"); print("movies only")
    # put the guide setting back for this temp user (it is deleted next anyway)
    b.close()
