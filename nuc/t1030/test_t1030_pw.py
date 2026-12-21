"""test_t1030_pw.py - T1030 (2026-11-27 autopilot): /new short by default, rest under "More options".

    ssh server@100.64.0.10 bash ~/sandbox/abyss-links/sb.sh up
    python test_t1030_pw.py OUT_DIR        (opens its own ssh tunnel for 18341)

Checks on a phone viewport (390x844): More options closed at load with the choices in its summary; the hidden
fields are not visible until opened; the summary follows a pick; Stream only + a PDF opens the disclosure,
focuses Stream only and says why next to it; the PIN hint has no '6-digit' and #pinNote is gone; Make is sticky
on a phone and not sticky while the library panel is open; the page is shorter than before (3.4 screens, 11-26).
"""
import pathlib
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"
AB = "http://127.0.0.1:18341"
ADMIN = "pw@example.test"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "t1030-shots")
out.mkdir(parents=True, exist_ok=True)
fails = 0
PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj "
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")


def check(name, cond, extra=""):
    global fails
    fails += not cond
    print(("PASS " if cond else "FAIL ") + name + (("  [" + str(extra) + "]") if extra else ""), flush=True)


tunnel = subprocess.Popen(["ssh", "-N", "-o", "ExitOnForwardFailure=yes", "-L", "18341:127.0.0.1:18341", NUC])
time.sleep(3)
errors = []
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
        c = b.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark", is_mobile=True, has_touch=True,
                          extra_http_headers={"X-Auth-Email": ADMIN})
        p = c.new_page()
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(AB + "/new")
        p.wait_for_selector("#linkType button")
        is_open = p.evaluate("document.getElementById('moreOpts').open")
        summ = p.text_content("#moreSum")
        check("More options is closed at load", not is_open)
        check("its summary shows the one-time choices + Stream only: off",
              "Waits 24 hours" in summ and "Stream only: off" in summ and "Hold to play" in summ, summ)
        check("in view: file, link type, who, PIN, honest line, Make",
              all(p.is_visible(s) for s in ("#drop", "#linkType", "#to", "#pin", "#honest", "#go")))
        check("hidden until opened: hold, part secs, at most, hold to play, stream",
              not any(p.is_visible(s) for s in ("#hold", "#partSecs", "#view", "#holdView", "#stream")))
        check("#pinNote gone, PIN hint says 6 to 8 and the 5 tries",
              p.locator("#pinNote").count() == 0 and "6-digit" not in p.inner_text("body")
              and "5 wrong tries" in p.text_content("label[for=pin]"))
        sizes = p.evaluate("""[...document.querySelectorAll('#make small, #make p.dim')]
            .filter(e => e.offsetParent !== null).map(e => getComputedStyle(e).fontSize)""")
        check("one help-text size on /new", len(set(sizes)) == 1, sorted(set(sizes)))
        h = p.evaluate("document.getElementById('make').getBoundingClientRect().height")
        check("the form is shorter than the 3.4 screens of 11-26 (now < 2.6)", h / 844 < 2.6, round(h / 844, 2))
        p.screenshot(path=str(out / "01-closed.png"), full_page=True)
        pos = p.evaluate("getComputedStyle(document.getElementById('go')).position")
        check("Make is sticky on a phone", pos == "sticky", pos)
        # pick a 1 h wait inside More options -> summary follows
        p.click("#moreOpts summary")
        p.click("#hold button:has-text('1 hour')")
        check("the summary follows a pick (Waits 1 hour)", "Waits 1 hour" in p.text_content("#moreSum"),
              p.text_content("#moreSum"))
        p.check("#stream")
        check("the summary says Stream only: on", "Stream only: on" in p.text_content("#moreSum"))
        # close it, pick a PDF, Make -> it opens again, focuses Stream only, says why next to it
        p.click("#moreOpts summary")
        p.set_input_files("#file", files=[{"name": "doc.pdf", "mimeType": "application/pdf", "buffer": PDF}])
        p.wait_for_timeout(800)
        p.click("#go")
        p.wait_for_timeout(500)
        check("a Stream only error opens More options", p.evaluate("document.getElementById('moreOpts').open"))
        check("... focuses Stream only", p.evaluate("document.activeElement && document.activeElement.id") == "stream")
        check("... and says why next to it", "Stream only works" in p.text_content("#streamMsg"),
              p.text_content("#streamMsg"))
        p.screenshot(path=str(out / "02-stream-error.png"))
        # T1030 finish (t1030b_patch.py): the error is tied to the field for screen readers
        check("... Stream only is aria-invalid + described by #streamMsg",
              p.get_attribute("#stream", "aria-invalid") == "true"
              and p.get_attribute("#stream", "aria-describedby") == "streamMsg")
        p.uncheck("#stream")
        check("unticking clears the inline error", p.text_content("#streamMsg") == "")
        check("... and its aria-invalid", p.get_attribute("#stream", "aria-invalid") is None)
        # T1030 finish: a focused field never hides under the sticky Make (WCAG 2.4.11)
        sp = p.evaluate("getComputedStyle(document.documentElement).scrollPaddingBottom")
        check("phone: html scroll-padding-bottom keeps focus clear of the sticky Make", sp == "84px", sp)
        # put the PIN field right under the sticky Make, then Tab into it from "Who it's for"
        p.focus("#to")
        p.evaluate("""(() => { const a = document.getElementById('pin').getBoundingClientRect();
            window.scrollBy(0, a.top - (innerHeight - 50)); })()""")
        p.wait_for_timeout(200)
        p.keyboard.press("Tab")
        p.wait_for_timeout(400)
        check("Tab from Who lands on PIN", p.evaluate("document.activeElement.id") == "pin",
              p.evaluate("document.activeElement.id"))
        r = p.evaluate("""(() => { const a = document.getElementById('pin').getBoundingClientRect(),
            g = document.getElementById('go').getBoundingClientRect(); return [a.top, a.bottom, g.top]; })()""")
        check("a focused PIN field sits above the sticky Make", r[1] <= r[2], [round(x) for x in r])
        # shareable: the summary shows the end date, a bad date focuses it from a closed disclosure
        p.click("#linkType button:has-text('Shareable')")
        p.wait_for_timeout(300)
        check("shareable summary shows the end date", "Ends " in p.text_content("#moreSum"), p.text_content("#moreSum"))
        p.evaluate("document.getElementById('moreOpts').open = false")
        p.evaluate("""(() => { const e = document.getElementById('endAt'); e.min = ''; e.value = '2020-01-01T10:00';
            e.dispatchEvent(new Event('input')); })()""")
        p.click("#go")
        p.wait_for_timeout(500)
        check("a bad end date opens More options and focuses it",
              p.evaluate("document.getElementById('moreOpts').open")
              and p.evaluate("document.activeElement && document.activeElement.id") == "endAt")
        check("... endAt is aria-invalid + described by #endMsg",
              p.get_attribute("#endAt", "aria-invalid") == "true"
              and p.get_attribute("#endAt", "aria-describedby") == "endMsg")
        p.click("#endPick button >> nth=0")
        p.wait_for_timeout(300)
        check("a valid quick pick clears endAt aria-invalid", p.get_attribute("#endAt", "aria-invalid") is None,
              p.get_attribute("#endAt", "aria-invalid"))
        check("Loading… not Loading... on /new", "Loading..." not in p.content())
        # library panel open -> Make not sticky (only if the library is on in this sandbox)
        if p.is_visible("#libOpen"):
            p.click("#libOpen")
            p.wait_for_timeout(300)
            pos = p.evaluate("getComputedStyle(document.getElementById('go')).position")
            check("Make is not sticky while the library is open", pos == "static", pos)
        else:
            print("SKIP library panel (library off in this sandbox)")
        # desktop: Make not sticky
        p.set_viewport_size({"width": 1000, "height": 900})
        pos = p.evaluate("getComputedStyle(document.getElementById('go')).position")
        check("Make is not sticky on a wide screen", pos == "static", pos)
        b.close()
finally:
    tunnel.terminate()
check("no page errors", not errors, errors[:3])
print("ALL PASS" if not fails else "%d FAIL" % fails)
sys.exit(1 if fails else 0)
