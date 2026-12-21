"""test_friday_features.py (T1079 step 3, 2026-11-28): the passkey + wellness box in the Friday emails.

Temp tokens file (the real email-tokens.json is never read or written), nothing sent, no model.
Checks: full box on/before FULL_UNTIL has the account link, the exact "Add a passkey" label, the person's own
/wellness link on the .com; after FULL_UNTIL only the one small line; a name with no token gives "" (no crash);
Korean text for lang "ko"; the plain-text twin carries both links; two people never get each other's token.
Last line ALL PASS / SOME FAILED.
"""
import datetime
import json
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import email_feedback  # noqa: E402

T = pathlib.Path(tempfile.mkdtemp())
email_feedback.TOKENS = T / "email-tokens.json"
email_feedback.TOKENS.write_text(json.dumps({"jason": "TOKJ", "mom": "TOKM", "robin": "TOKK", "casey": "TOKZ"}))
import friday_features as f  # noqa: E402

fails = 0


def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    fails += not ok


day_in, day_last, day_out = datetime.date(2026, 12, 4), datetime.date(2026, 12, 11), datetime.date(2026, 12, 18)
h = f.html("mom", "#A93F68", "#F4DDE6", "en", day_in)
check("base is the .com", email_feedback.BASE == "https://example.com/email/")
check("full box has account link", 'href="https://example.com/auth/account"' in h)
check("full box names Add a passkey", "Add a passkey" in h)
check("full box has Set up my passkey", "Set up my passkey" in h)
check("full box has own wellness link", 'href="https://example.com/email/TOKM/wellness"' in h)
check("full box has Choose button", "Choose your wellness emails" in h)
check("no other token in mom's box", "TOKJ" not in h and "TOKZ" not in h and "TOKK" not in h)
check("one <tr> row", h.startswith("<tr>") and h.endswith("</tr>") and h.count("<tr>") == 1)
check("no zapto anywhere", "zapto" not in h)
check("last full day still full", "Set up my passkey" in f.html("casey", "#6A4FB0", "#EEE", "en", day_last))
s = f.html("casey", "#6A4FB0", "#EEE", "en", day_out)
check("after FULL_UNTIL: small line only", "passkey" not in s and "TOKZ/wellness" in s and "Change your" in s)
check("unknown person -> empty", f.html("nobody", "#000", "#fff", "en", day_in) == "" and f.text("nobody") == "")
k = f.html("robin", "#2F62A3", "#D7E4F4", "ko", day_in)
check("korean text", "웰니스 메일 고르기" in k and "내 패스키 만들기" in k and "TOKK/wellness" in k)
t = f.text("jason", "en", day_in)
check("text twin has both links", "https://example.com/auth/account" in t and "TOKJ/wellness" in t)
check("text after: one line", f.text("jason", "en", day_out).count("\n") == 1)
check("real tokens file untouched", json.loads(email_feedback.TOKENS.read_text())["mom"] == "TOKM")
print("ALL PASS" if not fails else f"SOME FAILED ({fails})")
