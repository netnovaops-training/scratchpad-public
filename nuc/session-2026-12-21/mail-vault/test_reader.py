"""Checks the read-only guard and the keep/drop rules with no network."""
import email, email.policy, sqlite3, reader

class Fake(reader.ReadOnlyIMAP):
    def __init__(self): self.sent = []
    def _quote(self, s): return '"' + s + '"'
def super_cmd(self, name, *args): self.sent.append(name); return "OK", [b""]
reader.imaplib.IMAP4_SSL._simple_command = super_cmd
f = Fake(); ok = 0
for cmd, args in [("STORE", ("1", "+FLAGS", "\\Seen")), ("EXPUNGE", ()), ("SELECT", ("INBOX",)), ("MOVE", ("1", "Trash")),
                  ("APPEND", ("INBOX",)), ("UID", ("STORE", "1", "+FLAGS", "\\Deleted")), ("UID", ("COPY", "1", "x")),
                  ("FETCH", ("1", "(BODY[])")), ("FETCH", ("1", "(RFC822)")), ("UID", ("FETCH", "1", "(BODY[TEXT])"))]:
    try: f._simple_command(cmd, *args); print("FAIL allowed", cmd, args)
    except PermissionError: ok += 1
for cmd, args in [("UID", ("FETCH", "1", "(UID RFC822.SIZE BODY.PEEK[HEADER])")), ("UID", ("FETCH", "1", "(BODY.PEEK[])")),
                  ("UID", ("SEARCH", None, "SINCE", "01-Jan-2023")), ("NOOP", ())]:
    try: f._simple_command(cmd, *args); ok += 1
    except PermissionError as e: print("FAIL refused", cmd, e)
f.untagged_responses = {}; f.is_readonly = False
try: f.examine("INBOX")
except Exception: pass
ok += f.sent[-1] == "EXAMINE"
print("guard:", ok, "/ 15")

c = reader.db(":memory:"); c.execute("insert into mine values('hr@aliantegaming.com')"); c.execute("insert into ref values('<a1@x>')")
AR = "Authentication-Results: mx.google.com; dkim=pass header.i=@x; spf=pass; dmarc=pass\n"
def h(frm, subj, extra="", ar=AR): return email.message_from_string(f"From: {frm}\nSubject: {subj}\n{ar}{extra}\n\nhi", policy=email.policy.default)
cases = [(h("VA <noreply@va.gov>", "Your appointment"), True), (h("Clinic <x@va-gov.com>", "Appointment"), False),
         (h("Prince <p@mail.ru>", "Claim your inheritance of 4 million"), False), (h("VA <noreply@va.gov>", "Appt", ar=""), False),
         (h("HR <hr@aliantegaming.com>", "Interview Tuesday"), True), (h("HR <hr@aliantegaming.com>", "Happy birthday"), False),
         (h("Bob <user24@example.com>", "Re: hi", "In-Reply-To: <a1@x>\n"), True), (h("Shop <deals@store.com>", "Sale"), False),
         (h("CSN <reg@csn.edu>", "Enrollment"), True)]
good = sum(reader.decide(m, c, "user25@example.com")[0] == want for m, want in cases)
for m, want in cases:
    k, why = reader.decide(m, c, "user25@example.com")
    if k != want: print("FAIL", m["From"], m["Subject"], k, why)
print("rules:", good, "/", len(cases))
