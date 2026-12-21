"""1092 P2-OPS-autopilot-prompt-todo-next-py-still (2026-12-09). Run on the NUC.
todo_next.py read ~/nuc-homelab/TODO-ALL.md, retired 12-01, and crashed (FileNotFoundError). Kept 30 days as the
plan says, but its main() now hands off to the ticket system when TODO-ALL.md is gone:
first -> tickets.py next --skip autopilot-skip.txt [--json]; questions -> tickets.py questions; anything else -> a
one-line pointer and exit 2. Backup: todo_next.py.bak-1092-20261209."""
import pathlib, shutil
p = pathlib.Path.home() / "learning-src/todo_next.py"
shutil.copy2(p, p.with_name("todo_next.py.bak-1092-20261209"))
s = p.read_text()
old = '''    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]
'''
assert s.count(old) == 1
new = old + '''    # 2026-12-09 (ticket 1092): TODO-ALL.md and T-numbers were retired 12-01 for the ticket system; this script
    # crashed on the missing file. Hand off to tickets.py instead (verified: `first --json` prints the same JSON as
    # `tickets.py next --skip autopilot-skip.txt --json`). Delete this script after 2027-01-08.
    if not (pathlib.Path.home() / "nuc-homelab/TODO-ALL.md").exists():
        import subprocess
        hl = pathlib.Path.home() / "nuc-homelab"
        cmd = {"first": ["next", "--skip", str(hl / "autopilot-skip.txt")] + (["--json"] if as_json else []),
               "questions": ["questions"]}.get(args[0] if args else "")
        if cmd is None:
            sys.exit("todo_next.py is retired (TODO-ALL.md is gone): use ~/nuc-homelab/bin/tickets.py next|show|prompt|questions")
        return subprocess.run([sys.executable, str(hl / "bin/tickets.py")] + cmd).returncode
'''
s = s.replace(old, new)
if "\nimport pathlib" not in s and "import pathlib" not in s.split("def ")[0]:
    s = s.replace("\nimport json", "\nimport json\nimport pathlib", 1)
p.write_text(s)
print("patched")
