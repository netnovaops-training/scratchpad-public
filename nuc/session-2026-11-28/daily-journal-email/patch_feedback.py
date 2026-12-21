"""2026-11-28: route /email/<jason's token>/journal to journal_email.py (the daily email's diary). Run on the NUC."""
import pathlib

p = pathlib.Path.home() / "learning-src" / "email_feedback.py"
s = p.read_text()
old = '''    action = parts[1] if len(parts) == 2 else ""
    if not who or action not in WORDS:'''
new = '''    action = parts[1] if len(parts) == 2 else ""
    if who == "jason" and action == "journal":   # 2026-11-28: the daily email's mood + diary (journal_email.py)
        import journal_email
        return journal_email.handle(req, method, _send)
    if not who or action not in WORDS:'''
assert s.count(old) == 1
if "journal_email" not in s:
    p.write_text(s.replace(old, new))
print("email_feedback: journal route added")
