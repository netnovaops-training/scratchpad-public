"""Calendar 3-day check (12-17): fake events via a routed cal/events answer (no real calendar touched)."""
import os, json, datetime as dt
from playwright.sync_api import sync_playwright
t = dt.date.today()
def ev(d, h, title): return {"title": title, "start": f"{(t + dt.timedelta(days=d)).isoformat()}T{h:02d}:00:00", "allDay": False}
EV = [ev(0, 8 + i, f"Today {i+1}") for i in range(6)] + [ev(1, 9, "Tomorrow A"), ev(1, 14, "Tomorrow B"), ev(2, 10, "Day 3"), ev(5, 10, "Too far")]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto("https://example.com/auth/?next=/home/"); pg.click("details.pw-fallback summary")
    pg.fill("input[type=email]", os.environ["CRAWL_EMAIL"]); pg.fill("input[type=password]", os.environ["CRAWL_PASSWORD"])
    pg.keyboard.press("Enter"); pg.wait_for_timeout(4000)
    pg.route("**/home/cal/events", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"events": EV})))
    pg.goto("https://example.com/home/")
    key = pg.evaluate("Object.keys(localStorage).find(k => k.includes('cal'))")
    pg.evaluate("fetch('me.json').then(r => r.json()).then(d => localStorage.setItem('home.cal.' + (d.who || 'me'), 'https://calendar.google.com/calendar/ical/test/basic.ics'))")
    pg.goto("https://example.com/home/", wait_until="load"); pg.wait_for_timeout(5000)
    print(pg.evaluate("[...document.querySelectorAll('.cal-day')].map(d => d.querySelector('h4').textContent + ': ' + [...d.querySelectorAll('li')].map(l => l.textContent.replace(/\\s+/g,' ')).join(' | '))"))
    el = pg.query_selector(".cal-day"); 
    if el: el.evaluate("e => e.closest('.card').scrollIntoView({block:'center'})"); pg.wait_for_timeout(800); pg.screenshot(path="cal3.png")
    b.close()
