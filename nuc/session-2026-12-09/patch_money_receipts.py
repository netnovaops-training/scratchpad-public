"""Wire receipts.mjs's queued messages (out/receipt-messages.json: return windows closing, receipts with no bank
charge) into the daily money email. Ticket P2-API-bank-charge-return-window-closing-messages, Jason 12-09 "Yes".
money_mail.py gets --extra FILE: those messages ride along (not urgent); after a real send it removes ONLY the ones it
sent (receipts.mjs runs every 15 min and may append meanwhile). --dry and the test mode never clear anything.
money_daily.sh passes the file. Backups in ~/archive/2026-12-09/."""
import pathlib, shutil

H = pathlib.Path.home()
NL = chr(10)
mail = H / "money-autopilot/money_mail.py"
sh = H / "money-autopilot/money_daily.sh"
for p in (mail, sh):
    shutil.copy2(p, H / "archive/2026-12-09" / (p.name + ".bak-receipts"))

s = mail.read_text()


def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)


rep('Usage: python3 money_mail.py ~/money-autopilot/out/messages.json [--dry]"""',
    'Usage: python3 money_mail.py ~/money-autopilot/out/messages.json [--extra out/receipt-messages.json] [--dry]' + NL
    + '12-09: --extra = receipts.mjs\'s queue (return windows, receipts with no bank charge), never read by anything before."""')
rep('msgs = data["messages"]' + NL,
    'msgs = data["messages"]' + NL
    + '# --extra: [{title, body}, ...] queued by receipts.mjs. Kept until a real send succeeds, then only those items go.' + NL
    + 'extra_f = Path(sys.argv[sys.argv.index("--extra") + 1]) if "--extra" in sys.argv else None' + NL
    + 'extra = json.loads(extra_f.read_text() or "[]") if extra_f and extra_f.exists() else []' + NL
    + 'msgs = msgs + [{"title": m["title"], "body": m["body"], "urgent": False} for m in extra]' + NL)
rep('print(data["date"], "sent", len(msgs), "message(s)")',
    'if extra:' + NL
    + '    now = json.loads(extra_f.read_text() or "[]")' + NL
    + '    left = [m for m in now if m not in extra]   # anything receipts.mjs added during the send stays queued' + NL
    + '    tmp = extra_f.with_suffix(".tmp"); tmp.write_text(json.dumps(left)); tmp.replace(extra_f)' + NL
    + 'print(data["date"], "sent", len(msgs), "message(s)", f"({len(extra)} from receipts)" if extra else "")')
mail.write_text(s)

t = sh.read_text()
a = 'python3 "$HOME/money-autopilot/money_mail.py" "$HOME/money-autopilot/out/messages.json"'
assert t.count(a) == 1
sh.write_text(t.replace(a, a + ' --extra "$HOME/money-autopilot/out/receipt-messages.json"'))
print("patched")
