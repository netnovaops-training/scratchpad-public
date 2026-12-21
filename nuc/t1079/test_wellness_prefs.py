"""test_wellness_prefs.py (T1079 step 1, 2026-11-28): wellness_prefs + the email_feedback route, fake request, temp files.

Checks: GET shows the form and writes nothing; defaults = Friday / morning / the person's tz from family-emails;
POST saves fixed choices only (mode 600, no extra keys); a bad choice, a forged tz and an own time that is not HH:MM
give 400 with a plain error and save nothing; too big -> 413; GET after save shows the saved choice checked;
two people do not overwrite each other; the token route reaches the page, a wrong token gives 404.
Last line ALL PASS / SOME FAILED.
"""
import io
import json
import pathlib
import stat
import sys
import tempfile
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wellness_prefs as w  # noqa: E402

T = pathlib.Path(tempfile.mkdtemp())
w.HERE, w.PREFS, w.FAMILY = T, T / "wellness-prefs.json", T / "family-emails.json"
w.FAMILY.write_text(json.dumps({"mom": {"tz": "America/Los_Angeles"}, "casey": {"tz": "Mars/Base"}}))
fails = 0


def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += not ok


class Req:
    def __init__(self, body=b"", path="/"):
        self.headers = {"Content-Length": str(len(body))}
        self.rfile = io.BytesIO(body)
        self.path = path


got = {}


def send(req, code, body):
    got["code"], got["body"] = code, body.decode()


def post(person, **f):
    w.handle(Req(urllib.parse.urlencode(f).encode()), "POST", send, person)
    return got["code"], got["body"]


w.handle(Req(), "GET", send, "mom")
check("GET 200 with the form", got["code"] == 200 and "<form method=post>" in got["body"])
check("GET wrote nothing", not w.PREFS.exists())
check("default: Friday only checked", "value=friday checked" in got["body"])
check("default: 8 AM to noon checked", "value=morning checked" in got["body"])
check("default tz from family-emails (Mom = Pacific)", "value='America/Los_Angeles' selected" in got["body"])
w.handle(Req(), "GET", send, "casey")
check("unknown tz in family-emails falls back to New York", "value='America/New_York' selected" in got["body"])
check("page says Jason sees a summary only", "only a summary" in got["body"])
check("page has lang, legends, labelled radios", "<html lang=en>" in got["body"]
      and got["body"].count("<legend>") == 3 and "<label class=r><input type=radio" in got["body"])

code, _ = post("mom", freq="mwf", when="evening", tz="America/Los_Angeles", own="", extra="x" * 30)
data = json.loads(w.PREFS.read_text())
check("POST 200 saved", code == 200 and data["mom"]["freq"] == "mwf" and data["mom"]["when"] == "evening")
check("only fixed keys stored", set(data["mom"]) == {"freq", "when", "own", "tz", "at"})
check("file is mode 600", stat.S_IMODE(w.PREFS.stat().st_mode) == 0o600)

before = w.PREFS.read_text()
code, body = post("mom", freq="hourly", when="evening", tz="America/Los_Angeles")
check("bad freq -> 400 + plain error, nothing saved", code == 400 and "Please pick" in body
      and w.PREFS.read_text() == before)
code, body = post("mom", freq="daily", when="morning", tz="Evil/<script>")
check("forged tz -> 400, not echoed", code == 400 and "<script>" not in body and w.PREFS.read_text() == before)
code, body = post("mom", freq="daily", when="own", own="7pm", tz="UTC")
check("own time not HH:MM -> 400", code == 400 and "for example 07:30" in body and w.PREFS.read_text() == before)
code, body = post("mom", freq="daily", when="own", own="07:30", tz="UTC")
check("own time 07:30 saved", code == 200 and json.loads(w.PREFS.read_text())["mom"]["own"] == "07:30")
check("saved page says it plainly", "Every day, at 07:30, UTC time." in body)

w.handle(Req(b"x" * 3000), "POST", send, "mom")
check("too big -> 413", got["code"] == 413)
w.handle(Req(), "GET", send, "mom")
check("GET after save shows saved choice", "value=daily checked" in got["body"] and "value=own checked" in got["body"]
      and "value='07:30'" in got["body"] and "Your choice is saved" in got["body"])

post("casey", freq="never", when="never", tz="UTC")
data = json.loads(w.PREFS.read_text())
check("two people kept apart", data["mom"]["own"] == "07:30" and data["casey"]["freq"] == "never")
check("no temp files left", not list(T.glob(".wellness-*.tmp")))

# the token route in email_feedback (only when that module sits next to this one)
try:
    import email_feedback as ef
except ImportError:
    ef = None
if ef:
    ef.TOKENS = T / "email-tokens.json"
    tok = ef.tokens()["mom"]
    ef._send = send
    # Caddy's handle_path /email/* strips "/email" (Caddyfile.nuc:778), so email_feedback sees /<token>/<action>.
    # First run used "/email/<token>/wellness" and failed the route check: the test was wrong, not the route.
    ef.handle(Req(path=f"/{tok}/wellness"), "GET")
    check("route: /email/<token>/wellness shows the form", got["code"] == 200 and "Your wellness emails" in got["body"])
    ef.handle(Req(path="/not-a-token/wellness"), "GET")
    check("route: wrong token -> 404", got["code"] == 404)

print("ALL PASS" if not fails else f"SOME FAILED ({fails})")
sys.exit(1 if fails else 0)
