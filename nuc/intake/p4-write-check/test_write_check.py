"""test_write_check.py - proof that /intake (Telegram + mail) now runs the drop page's write-grant check
(P2-DB-novashare-finish-phase-4-boilerplate-others, Jason yes 2026-11-23), through ONE shared helper.

Run INSIDE the intake image with this folder mounted (scanner, model and auth service faked):

    docker run --rm -v DIR:/t -w /t --entrypoint python IMAGE test_write_check.py

Variables: ROOT (throw-away folder), fails (FAIL count), LEVELS ((email, grant) -> level the fake auth returns),
asked (every (email, grant) the fake auth was asked about).
"""
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(tempfile.mkdtemp())
for d in ("unsorted", "stage", "tmp", "quarantine", "pending", "recipes"):
    (ROOT / d).mkdir()
os.environ.update({
    "INTAKE_KEY": "k-test", "INTAKE_TOKEN": "t-test", "INTAKE_UNSORTED": str(ROOT / "unsorted"),
    "INTAKE_LOG": str(ROOT / "unsorted" / "log"), "INTAKE_STAGE": str(ROOT / "stage"), "TMPDIR": str(ROOT / "tmp"),
    "INTAKE_QUARANTINE": str(ROOT / "quarantine"), "LLM_BASE": "http://10.255.255.1", "INTAKE_LLM_TIMEOUT": "1",
    "AUTH_LEVELS_URL": "http://10.255.255.1/a", "GOTENBERG_URL": "http://10.255.255.1:3000", "INTAKE_RESERVE_MB": "1",
})
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import app  # noqa: E402
import classify as classify_mod  # noqa: E402
import portal  # noqa: E402

fails = 0
LEVELS: dict = {}
asked: list = []


def check(name, ok):
    global fails
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name)


def fake_level(email, grant):
    asked.append((email, grant))
    return LEVELS.get((email, grant))


app.level_for = fake_level
classify_mod.PENDING_ROOT = str(ROOT / "pending")
# No drop.toml in the test container, so LIBRARIES fails closed (empty) and no kind has a grant. First run
# 2026-12-10 forgot this: 6 FAIL, every recipe filed unchecked because GRANT_FOR_KIND was {}. Give recipe its
# default grant (dropconfig.DEFAULT_LIBRARIES) so the check has something to check.
classify_mod.GRANT_FOR_KIND["recipe"] = "recipe"
# Two people in "drop.toml": robin has two addresses, kid has none on file for the second test.
portal.WHO.clear()
portal.WHO.update({"robin@example.com": "robin", "robin.alt@example.com": "robin", "kid@example.com": "kid"})
RECIPE_DEST = str(ROOT / "recipes")


def fake_classify(path, name, caption, who):
    return {"kind": "recipe", "person": who, "dest": RECIPE_DEST, "unpack": False, "why": "looks like a recipe"}


app.classify = fake_classify


def intake(who, text):
    f = pathlib.Path(tempfile.mkdtemp(dir=ROOT / "tmp")) / "soup.txt"
    f.write_text(text)
    return app._intake_sync(f, "soup.txt", len(text), who, "12345", "telegram", None)


# 1. Before the change this filed straight into the shared recipes folder. Now: no grant -> held.
r = intake("kid", "kid soup")
check("telegram, no grant -> held in pending/kid/recipe, not the shared library",
      r.get("held") is True and r["path"].startswith(str(ROOT / "pending" / "kid" / "recipe")))
check("held note names the person, never an email", "kid has no access to recipe" in r["why"] and "@" not in r["why"])

# 2. view only -> held, and the note says view
LEVELS[("kid@example.com", "recipe")] = "view"
r = intake("kid", "kid soup 2")
check("telegram, view grant -> held, level view", r.get("held") is True and r["level"] == "view")

# 3. full on the SECOND of two addresses -> filed (one person, best level wins)
# _emails_of sorts, and "robin.alt@" sorts before "robin@" ('.' < '@'), so "full" goes on robin@ (looked up SECOND).
# First run put it on robin.alt@: the lookup stopped at the first "full" (correct), and this test wrongly failed.
LEVELS[("robin@example.com", "recipe")] = "full"
asked.clear()
r = intake("robin", "robin soup")
check("telegram, full on one of two addresses -> filed into the shared library",
      not r.get("held") and r["path"].startswith(RECIPE_DEST))
check("both of robin's addresses were looked up", {e for e, _ in asked} == {"robin@example.com", "robin.alt@example.com"})

# 4. a sender whose person has no address in drop.toml -> held (fails closed), auth never asked
asked.clear()
r = intake("stranger-id", "who soup")
check("person with no address in drop.toml -> held, auth not asked", r.get("held") is True and not asked)

# 5. drop page unchanged: full -> filed, none -> held (same helper)
LEVELS[("kid@example.com", "recipe")] = "full"
f = pathlib.Path(tempfile.mkdtemp(dir=ROOT / "tmp")) / "soup.txt"
f.write_text("drop soup")
r = app.route_file(f, "soup.txt", 9, "kid@example.com")
check("drop page, full -> filed as before", not r.get("held") and r["path"].startswith(RECIPE_DEST))
LEVELS.clear()
f = pathlib.Path(tempfile.mkdtemp(dir=ROOT / "tmp")) / "soup.txt"
f.write_text("drop soup 2")
r = app.route_file(f, "soup.txt", 11, "kid@example.com")
check("drop page, no grant -> held as before", r.get("held") is True and r["level"] == "none")

# 6. a kind with no grant (unknown -> unsorted) is never held by either door
app.classify = lambda *a: {"kind": "unknown", "person": a[3], "dest": None, "unpack": False, "why": "no idea"}
r = intake("kid", "mystery")
check("unknown kind -> unsorted, no grant check", not r.get("held") and "/unsorted/" in r["path"])

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
