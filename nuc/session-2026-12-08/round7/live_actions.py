"""live_actions.py - 12-08 live check of the beta's real writes (P2-UI-one-ticket-app-beta part 4/8), through an ssh
tunnel with the owner header (read from the NUC into memory, never printed).
1. New ticket from the page ("Beta write test (safe to close)", P3 DOC) -> opens it.
2. A note with kind "ui" from the page -> History line "(Jason) ..." with the kind.
3. A question is added to the ticket file on the NUC (tickets_lib lock), the page answers it -> "    A: ..." line.
4. The test ticket is closed with tickets.py close + evidence (it was only a test).
Run: py -3.14 live_actions.py"""
import re
import subprocess
import time

from playwright.sync_api import sync_playwright

NUC = "server@100.64.0.10"


def nuc(cmd, inp=None):
    """Run one command on the NUC; stdout."""
    return subprocess.run(["ssh", NUC, cmd], input=inp, capture_output=True, text=True, timeout=60).stdout


admin = nuc(r'grep -oP "^ADMIN\s*=\s*\"\K[^\"]+" ~/learning-src/todo_api.py').strip()
assert admin, "no owner address read"
ok = True


def check(name, cond, info=""):
    """Print PASS/FAIL; any FAIL fails the run."""
    global ok
    ok &= bool(cond)
    print("PASS" if cond else "FAIL", name, "" if cond else info)


tun = subprocess.Popen(["ssh", "-N", "-L", "18788:127.0.0.1:8788", NUC])
tid = name = None
try:
    time.sleep(3)
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": 412, "height": 880}, extra_http_headers={"X-Auth-Email": admin})
        pg.route("**/fonts.g*/**", lambda r: r.abort())
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:18788/beta/index.html")
        pg.wait_for_timeout(2500)
        # 1. new ticket
        pg.click("#newb")
        pg.fill("#n-title", "Beta write test (safe to close)")
        pg.select_option("#n-pri", index=3)
        pg.select_option("#n-cat", "DOC")
        pg.fill("#n-issue", "Made by live_actions.py to test the beta page writes.")
        pg.click("[data-create]")
        pg.wait_for_timeout(4000)
        m = re.fullmatch(r"#t/(\d+)", pg.evaluate("location.hash"))
        check("new ticket created and opened", m and not pg.evaluate("document.querySelector('#tk').hidden"), pg.evaluate("location.hash"))
        tid = m.group(1) if m else None
        name = nuc(f"grep -l '^- \\*\\*ID:\\*\\* {tid}$' ~/nuc-homelab/tickets/*.md | head -1").strip() if tid else ""
        check("ticket file exists with P3-DOC name", "P3-DOC-beta-write-test" in name, name)
        # 2. note
        pg.click("[data-nk=ui]")
        pg.fill("#note", "Note from the beta page test")
        pg.click("[data-note]")
        pg.wait_for_timeout(2500)
        hist = nuc(f"grep -n 'Note from the beta page test' {name}")
        check("note written to History with (Jason)", "(Jason) Note from the beta page test" in hist, hist)
        check("note shows on the page after the re-read", "Note from the beta page test" in pg.inner_text("[data-sec=log]"))
        # 3. question added on the NUC, answered from the page
        add_q = ("cd ~/nuc-homelab/bin && python3 - <<'EOF'\nimport tickets_lib as tl, sys\n"
                 f"p = '{name}'\nwith tl.locked():\n    s = open(p).read()\n"
                 "    s = s.replace('- **Verification Checklist:**', '- **Questions for Jason:**\\n  - Q: Live test question: "
                 "does answering from the beta work?\\n- **Verification Checklist:**', 1)\n    open(p, 'w').write(s)\nprint('q added')\nEOF")
        check("question added to the test ticket", "q added" in nuc(add_q))
        pg.evaluate("location.hash=''")
        pg.wait_for_timeout(500)
        pg.evaluate("D.full = {}")
        pg.evaluate(f"location.hash='t/{tid}'")
        pg.wait_for_timeout(3000)
        pg.fill("#a0", "Yes, answered from the beta page")
        pg.click("[data-answer='0']")
        pg.wait_for_timeout(2500)
        ans = nuc(f"grep -n -A1 'Live test question' {name}")
        check("answer written under the question", "    A: Yes, answered from the beta page" in ans, ans)
        check("page shows it answered after the re-read", pg.locator(".qs li.done").count() == 1)
        check("no page errors", not errs, errs[:3])
        br.close()
finally:
    tun.terminate()
    if name:   # the test ticket is closed either way
        short = name.rsplit("/", 1)[-1][:-3]
        out = nuc(f"cd ~/nuc-homelab && python3 bin/tickets.py close {short} 'Test ticket made by live_actions.py "
                  "(beta part 4/8): new, note, answer from /tickets/beta/ all written; closed by the test.' 2>&1 | tail -1")
        print("closed test ticket:", short, out.strip()[:120])
print("ALL PASS" if ok else "SOME FAILED")
