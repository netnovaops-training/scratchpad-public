"""test_journal_email.py (2026-11-28): journal_email + coach with a fake request and a fake model, all files in temp.
Checks: plain diary (first version) still works; GET writes nothing; morning page shows Hermes' goals, ticked;
morning POST keeps only the offered goals (+ own goal), stores in_the_way, writes the note; night page lists the
chosen goals; night POST records done/part/no + blocked + easier; a forged goal name is not accepted as offered;
empty -> 400; too big -> 413; the size rule grows after good days and shrinks after hard ones; a broken model
answer falls back to fixed goals. Last line ALL PASS / SOME FAILED."""
import io
import json
import pathlib
import sys
import tempfile
import urllib.parse

sys.path.insert(0, str(pathlib.Path.home() / "learning-src"))
import coach  # noqa: E402
import journal_email as j  # noqa: E402

T = pathlib.Path(tempfile.mkdtemp())
j.OPEN, coach.DIR = T / "open", T / "coach"
fails = 0
answer = {"text": '{"goals": ["Walk 15 minutes", "Call Mom"], "watch": "Evening tiredness: walk before dinner."}'}
coach.ask = lambda system, user, max_tokens=400: answer["text"]


def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += not ok


class Req:
    def __init__(self, path, body=b""):
        self.path, self.rfile, self.headers = path, io.BytesIO(body), {"Content-Length": str(len(body))}


got = {}


def send(req, code, body):
    got["code"], got["body"] = code, body.decode()


def post(fields):
    j.handle(Req("/tok/journal", urllib.parse.urlencode(fields, doseq=True).encode()), "POST", send)


def note():
    ns = list(j.OPEN.glob("*.md"))
    return (len(ns), ns[0].read_text().partition("\n")[2]) if ns else (0, "")


today = j._today().isoformat()
j.handle(Req(f"/tok/journal?m=4&d={today}"), "GET", send)
check("plain diary page, mood pre-chosen", got["code"] == 200 and "value='4' checked" in got["body"])
check("GET writes nothing", note()[0] == 0)
post({"mood": "4", "t": "Walked by the river.", "d": today})
check("plain diary saves", got["code"] == 200 and note()[1] == "Mood: 4/5 (Good)\n\nWalked by the river.")

j.handle(Req(f"/tok/journal?s=am&d={today}"), "GET", send)
check("morning page shows Hermes' goals, ticked", "Walk 15 minutes" in got["body"] and "value='Call Mom' checked" in got["body"])
check("morning page shows the watch line", "Evening tiredness" in got["body"])
post({"s": "am", "d": today, "mood": "3", "g": ["Walk 15 minutes", "Hack the server"], "own": "Cook dinner", "way": "Rain"})
day = coach.load_day(today)
check("morning keeps only offered goals + own", day.get("chosen") == ["Walk 15 minutes", "Cook dinner"])
check("morning stores in_the_way", day.get("am", {}).get("in_the_way") == "Rain")
check("morning note written", "Morning" in note()[1] and "- Cook dinner" in note()[1] and "In the way: Rain" in note()[1])

j.handle(Req(f"/tok/journal?s=pm&d={today}"), "GET", send)
check("night page lists chosen goals", "Walk 15 minutes" in got["body"] and "Cook dinner" in got["body"] and "Call Mom" not in got["body"])
post({"s": "pm", "d": today, "gname0": "Walk 15 minutes", "r0": "done", "gname1": "Cook dinner", "r1": "part",
      "blocked": "Tired", "easier": "The walk"})
pm = coach.load_day(today).get("pm", {})
check("night records results", pm.get("results") == {"Walk 15 minutes": "done", "Cook dinner": "part"})
check("night records blocked + easier", pm.get("blocked") == "Tired" and pm.get("easier") == "The walk")
check("night note written", "Night" in note()[1] and "Cook dinner: Partly" in note()[1] and note()[0] == 1)

post({"s": "pm", "d": today})
check("empty -> 400", got["code"] == 400)
j.handle(Req("/tok/journal", b"t=" + b"x" * 30000), "POST", send)
check("too big -> 413", got["code"] == 413)

# size rule: 3 good days -> grows; 3 hard days -> shrinks
import datetime  # noqa: E402
base = datetime.date.fromisoformat(today)
for i in range(1, 4):
    coach.save_day((base - datetime.timedelta(days=i)).isoformat(), {"chosen": ["a", "b"], "pm": {"results": {"a": "done", "b": "done"}}})
answer["text"] = '{"boundaries": ["no calls after 9"], "obstacles": ["tired evenings"], "helps": ["mornings"], "push_next": "one more step"}'
p = coach.nightly_update(today)
check("good days -> size grows", p["size"] == 3 and p["boundaries"] == ["no calls after 9"])
for i in range(1, 6):
    coach.save_day((base - datetime.timedelta(days=i)).isoformat(), {"chosen": ["a"], "pm": {"results": {"a": "no"}}})
coach.save_day(today, {"chosen": ["a"], "pm": {"results": {"a": "no"}}})
p = coach.nightly_update(today)
check("hard days -> size shrinks", p["size"] == 2)
answer["text"] = "not json at all"
tomorrow = (base + datetime.timedelta(days=1)).isoformat()
check("bad model answer -> fixed goals", coach.morning_plan(tomorrow)["suggested"] == coach.FALLBACK_GOALS[:2])
print("ALL PASS" if not fails else "SOME FAILED")
