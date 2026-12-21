"""test_pd_jobs_mail.py (2026-12-03): offline tests for pd_jobs_mail.to_job / body_text. No Gmail, no pat.

Run: python test_pd_jobs_mail.py   (prints PASS lines; exits non-zero on the first failure)
Outcome 2026-12-03: all cases pass on the PC (Python 3); see the ticket Review line.
"""
import pd_jobs_mail as m

POSTING = "Front desk clerk, 20 hours a week. Duties: greet visitors, answer phones, file papers. Apply by 12-20."


def eml(frm, to, subject, body, html=False, mid="<a1@x>"):
    """Build one raw message (bytes)."""
    ctype = "text/html" if html else "text/plain"
    return (f"From: {frm}\r\nTo: {to}\r\nSubject: {subject}\r\nMessage-ID: {mid}\r\n"
            f"MIME-Version: 1.0\r\nContent-Type: {ctype}; charset=utf-8\r\n\r\n{body}\r\n").encode()


def check(name, got, want):
    """Fail loudly with the case name."""
    assert got == want, f"{name}: got {got!r}, want {want!r}"
    print("PASS", name)


_, _, j = m.to_job(eml("Jason <user3@example.com>", "user19@example.com", "Fwd: Clerk job", POSTING))
check("jason plain: posted as job", (j["title"], j["kind"], j["text"]), ("Clerk job", "job", POSTING))

_, _, j = m.to_job(eml("user5@example.com", "user19@example.com", "RE: fw: Driver", POSTING))
check("mom allowed, prefixes stripped", j["title"], "Driver")

_, s, j = m.to_job(eml("spam@evil.test", "user19@example.com", "Win", POSTING))
check("stranger skipped", (s, j), ("spam@evil.test", None))

_, _, j = m.to_job(eml("user3@example.com", "user3@example.com", "Not jobs", POSTING))
check("not to +jobs skipped", j, None)

_, _, j = m.to_job(eml("user3@example.com", "user19@example.com", "Short", "hi"))
check("too short skipped", j, None)

h = "<html><style>p{x}</style><script>evil()</script><p>Cook &amp; prep</p><br>Full time, nights and weekends.</html>"
_, _, j = m.to_job(eml("user3@example.com", "user19@example.com", "Cook", h, html=True))
check("html stripped, no script/style", ("evil" in j["text"], "p{x}" in j["text"], "Cook & prep" in j["text"]),
      (False, False, True))

big = POSTING * 1000
_, _, j = m.to_job(eml("user3@example.com", "user19@example.com", "Big", big))
check("capped at MAX_TEXT", len(j["text"]), m.MAX_TEXT)

raw = eml("user3@example.com", "user19@example.com", "No id", POSTING).replace(b"Message-ID: <a1@x>\r\n", b"")
check("stable id without Message-ID", m.to_job(raw)[0], m.to_job(raw)[0])
print("ALL PASS")
