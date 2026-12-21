"""Whole-branch walk: tabs, filter, deep links, back/forward, reload; dark + light, reduced motion. Prints problems."""
from playwright.sync_api import sync_playwright
probs = []
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for scheme in ("dark", "light"):
        p = b.new_page(viewport={"width": 390, "height": 844}, color_scheme=scheme, reduced_motion="reduce")
        p.on("pageerror", lambda e: probs.append(f"{scheme} pageerror {str(e)[:120]}"))
        p.on("response", lambda r: r.status >= 400 and probs.append(f"{scheme} {r.status} {r.url[-60:]}"))
        p.goto("http://127.0.0.1:8770/"); p.evaluate("localStorage.clear()"); p.reload(); p.wait_for_timeout(2500)
        counts = {}
        for tab in ("Open", "Closed", "In Progress", "Blocked", "All"):
            p.click(f'[data-tab="{tab}"]'); p.wait_for_timeout(300)
            counts[tab] = (p.inner_text(f'[data-tab="{tab}"]').split()[-1].lstrip("progress").lstrip("ed"), p.inner_text("#count"))
        print(scheme, counts)
        p.click('[data-tab="Open"]'); p.fill("#q", "gitea"); p.wait_for_timeout(500); print(scheme, "search gitea:", p.inner_text("#count"))
        p.fill("#q", ""); p.wait_for_timeout(300)
        p.goto("http://127.0.0.1:8770/#t/447"); p.wait_for_timeout(2000)
        if "447" not in p.inner_text(".no"): probs.append(f"{scheme} deep link 447 not open")
        p.goto("http://127.0.0.1:8770/#t/1165"); p.wait_for_timeout(2000)
        p.go_back(); p.wait_for_timeout(1500)
        if "447" not in p.inner_text(".no"): probs.append(f"{scheme} back did not return to 447")
        p.go_forward(); p.wait_for_timeout(1500)
        if "1165" not in p.inner_text(".no"): probs.append(f"{scheme} forward did not reach 1165")
        p.reload(); p.wait_for_timeout(2500)
        if "1165" not in p.inner_text(".no"): probs.append(f"{scheme} reload lost the ticket")
        p.click("[data-close]"); p.wait_for_timeout(800)
        if p.url.endswith("1165"): probs.append(f"{scheme} close did not leave the ticket")
        p.screenshot(path=f"journey-{scheme}.png"); p.close()
    b.close()
print("problems:", probs or "none")
