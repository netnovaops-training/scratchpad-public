#!/usr/bin/env bash
# after_step.sh - TRANSFER.md "After" step, done early on 2026-12-08 (Jason: "move them out now, keep a backup").
#  1. archive ~/learning-src (rollback = copy it back + restart)
#  2. old-only page module progress_page.py -> ~/learning-src/old/ (todo_api imports it as old.progress_page;
#     /tickets/old/ keeps working). case_page / work_stats / memo_js / done_page stay: the app and /done still use them.
#  3. beta_preview.py -> tickets_app.py (todo_api, sec_findings, badge_score comments); old copy kept in old/
#  4. restart the ticket server. Tests are run separately; any failure -> rollback.
set -eu
S=/home/user/learning-src
A=/home/user/archive/2026-12-08/learning-src-before-after-step
[ -e "$S/tickets_app.py" ] && { echo "already done"; exit 0; }
mkdir -p "$A"
cp -a "$S/." "$A/"
mkdir -p "$S/old"
printf '%s\n' '"""old/ - ticket pages retired from the main app on 2026-12-08 (TRANSFER.md "After"). Still served at /tickets/old/."""' > "$S/old/__init__.py"
mv "$S/progress_page.py" "$S/old/progress_page.py"
python3 - <<'PY'
import pathlib
S = pathlib.Path("/home/user/learning-src")
B = pathlib.Path("/home/user/nuc-homelab/bin")
def ed(p, pairs):
    s = p.read_text()
    for a, b, n in pairs:
        assert s.count(a) == n, (p.name, a, s.count(a))
        s = s.replace(a, b)
    p.write_text(s)
ed(S / "todo_api.py", [("    import progress_page          #", "    from old import progress_page   # 12-08 moved to old/;", 1),
                        ("beta_preview", "tickets_app", 8)])
bp = (S / "beta_preview.py").read_text()
(S / "tickets_app.py").write_text(bp.replace('"""beta_preview.py - serve', '"""tickets_app.py (was beta_preview.py until 2026-12-08) - serve', 1))
ed(B / "sec_findings.py", [("import beta_preview\n", "import tickets_app\n", 1),
                           ("beta_preview.ticket_json", "tickets_app.ticket_json", 1)])
ed(B / "badge_score.py", [("beta_preview", "tickets_app", 2)])
print("edited")
PY
mv "$S/beta_preview.py" "$S/old/beta_preview.py"
P=$(ss -ltnp | grep "127.0.0.1:8788 " | grep -o "pid=[0-9]*" | cut -d= -f2)
kill "$P"; sleep 1
(cd "$S" && setsid nohup ./todo_api_ensure.sh </dev/null >/dev/null 2>&1 &)
sleep 3
ss -ltn | grep -c "127.0.0.1:8788 "
echo "done; archive $A"
