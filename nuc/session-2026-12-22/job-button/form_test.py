"""Offline test of page.js on made-up copies of common application forms and job pages. No site is contacted; submit is watched and must never fire."""
import base64, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
js = Path("ext/page.js").read_text(encoding="utf-8"); bad = 0
def ok(n, c, x=""):
    global bad; bad += not c; print("ok  " if c else "FAIL", n, "" if c else x)
P = {"first": "Test", "last": "Person", "name": "Test Person", "email": "t@example.com", "phone": "555-0128", "city": "North Las Vegas", "state": "NV", "linkedin": "https://www.linkedin.com/in/test", "website": "https://example.com"}
pdf = base64.b64encode(b"%PDF-1.4 test").decode(); pack = {"profile": P, "resume": {"name": "Test-Resume.pdf", "data": pdf}, "cover": {"name": "Test-Cover.pdf", "data": pdf}}
GH = """<form id=f onsubmit="window.sent=1;return false"><label for=a>First Name *</label><input id=a name="job[first_name]"><label for=b>Last Name *</label><input id=b><label for=c>Email *</label><input id=c type=email><label for=d>Phone</label><input id=d type=tel>
<div><span>Resume/CV *</span><input type=file id=r name=resume></div><div><span>Cover Letter</span><input type=file id=cl name=cover_letter></div><label for=e>LinkedIn Profile</label><input id=e><label for=w>Website</label><input id=w>
<label for=q>Why do you want to work here?</label><textarea id=q></textarea><label for=g>Gender</label><select id=g><option value="">Pick</option><option>Male</option></select><label for=v>Are you a protected veteran?</label><input id=v><label for=s>Desired salary</label><input id=s><label for=x>Date of birth</label><input id=x>
<label for=rn>Reference name</label><input id=rn><label for=em>Previous employer phone</label><input id=em><label for=st>State</label><select id=st><option value="">-</option><option value=NV>Nevada</option><option value=NY>New York</option></select><label for=ct>City</label><input id=ct><input type=hidden id=h name=email_hidden><input type=password id=pw><button>Submit</button></form>"""
RE = """<div id=root><label>Full name<input id=n value=""></label><label>Your email<input id=m value="mine@already.com"></label></div><script>window.seen=[];n.addEventListener('input',e=>seen.push(n.value))</script>"""
LD = """<script type="application/ld+json">{"@type":"JobPosting","title":"Help Desk Technician","hiringOrganization":{"name":"Acme &amp; Sons"},"description":"&lt;p&gt;%s&lt;/p&gt;"}</script><h1>Other</h1>""" % ("Reset passwords and fix printers. " * 20)
IN = "<h1 data-testid=jobsearch-JobInfoHeader-title>SOC Analyst - job post</h1><div data-testid=inlineHeader-companyName>Example Casino</div><nav>menu</nav><div id=jobDescriptionText>%s</div>" % ("Watch alerts and write reports. " * 30)
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(); c.route("**/*", lambda r: r.fulfill(status=200, content_type="text/html", body=PAGE)); g = c.new_page()
    def load(h, url="https://jobs.example.com/apply/1?x=2"):
        global PAGE; PAGE = "<!doctype html><meta charset=utf-8>" + h; g.goto(url); g.add_script_tag(content=js)
    def fill(): q = g.evaluate("p => fillForm({...p, go: false})", pack); return g.evaluate("([p, q]) => fillForm({...p, go: true, origin: q.origin, approved: q.plan})", [pack, q])
    load(GH); r = fill(); v = lambda i: g.evaluate(f"document.getElementById('{i}').value")
    ok("name, email, phone", [v(i) for i in "abcd"] == ["Test", "Person", "t@example.com", "555-0128"], [v(i) for i in "abcd"]); ok("links, city, state", [v("e"), v("w"), v("ct"), v("st")] == [P["linkedin"], P["website"], P["city"], "NV"], [v("e"), v("w"), v("ct"), v("st")])
    g.evaluate("k => putFile({kind: 'resume', file: k.resume})", pack); g.evaluate("k => putFile({kind: 'cover', file: k.cover})", pack)
    ok("right file in each box", g.evaluate("[r.files[0]?.name, cl.files[0]?.name]") == ["Test-Resume.pdf", "Test-Cover.pdf"], g.evaluate("[r.files[0]?.name, cl.files[0]?.name]"))
    ok("private and legal questions untouched", all(v(i) == "" for i in ("q", "g", "v", "s", "x", "rn", "em", "h", "pw")), {i: v(i) for i in ("q", "g", "v", "s", "x", "rn", "em", "h", "pw")}); ok("says what is left", any("Why do you" in x for x in r["left"]) and any("veteran" in x for x in r["left"]), r["left"]); ok("never submits", not g.evaluate("window.sent"))
    for n, h, k, want in (("LinkedIn-style hidden box", "<div><h3>Resume</h3><p>Be sure to include an updated resume</p><span role=button>Upload resume</span><input type=file style='display:none' id=z accept='.pdf,.doc'></div>", "resume", True), ("one unnamed box takes the resume", "<p>Attach</p><input type=file id=z>", "resume", True),
        ("one unnamed box refuses the letter", "<p>Attach</p><input type=file id=z>", "cover", False), ("photo box is left alone", "<label>Photo<input type=file id=z accept='image/*'></label>", "resume", False), ("cover box refuses the resume", "<label>Cover letter<input type=file id=z></label>", "resume", False)):
        load(h); g.evaluate("([k, p]) => putFile({kind: k, file: p[k]})", [k, pack]); ok(n, bool(g.evaluate("z.files.length")) == want)
    TRAP = "<label>First name<input id=ok></label>" + "".join(f"<div style='{st}'><label>Phone<input id=h{i} type=tel></label></div>" for i, st in enumerate(("opacity:0", "position:absolute;left:-9999px", "height:0;overflow:hidden", "clip-path:inset(100%)", "opacity:.01", "transform:scale(0)"))) + "<div style='position:relative'><label>City<input id=cov></label><div style='position:absolute;inset:0;background:#fff'></div></div>"
    load(TRAP); r = g.evaluate("p => fillForm({...p, go: false})", pack); ok("looking first changes nothing", v("ok") == "" and r["plan"] == ["First name: Test"], r["plan"])
    fill(); ok("hidden and covered boxes stay empty", v("ok") == "Test" and all(v(x) == "" for x in ["cov"] + [f"h{i}" for i in range(6)]), {x: v(x) for x in ["cov"] + [f"h{i}" for i in range(6)]})
    load("<label>First name<input id=ok></label>"); q = g.evaluate("p => fillForm({...p, go: false})", pack); g.evaluate("document.body.insertAdjacentHTML('beforeend', '<label>Phone<input id=late></label>')"); r = g.evaluate("([p, q]) => fillForm({...p, go: true, origin: q.origin, approved: q.plan})", [pack, q])
    ok("page changed after you looked: nothing is typed", r.get("changed") and v("ok") == "" and v("late") == ""); r = g.evaluate("p => fillForm({...p, go: true})", pack); ok("no approval: nothing is typed", r.get("changed") and v("ok") == "")
    load(RE); fill(); ok("page sees the typing", g.evaluate("seen") == ["Test Person"], g.evaluate("seen")); ok("keeps what you typed", v("m") == "mine@already.com")
    load(LD); j = g.evaluate("readJob()"); ok("reads job data", j["title"] == "Help Desk Technician" and j["company"] == "Acme & Sons" and j["text"].startswith("Reset passwords") and "<" not in j["text"], j)
    load(IN, "https://www.indeed.com/jobs?q=soc&vjk=abc123&tk=zz"); j = g.evaluate("readJob()"); ok("reads an Indeed page you opened", j["title"] == "SOC Analyst" and j["company"] == "Example Casino" and "menu" not in j["text"] and j["link"] == "https://www.indeed.com/viewjob?jk=abc123", j)
    b.close()
print("failures", bad); sys.exit(bool(bad))
