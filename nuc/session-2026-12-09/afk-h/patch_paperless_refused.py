"""AFK h 2026-12-09: paperless_load.py remembers files Paperless refuses by type and stops re-sending them.

Evidence: the 12-09 load_all.sh run had 9 FAIL lines, all HTTP 400 "File type application/javascript not
supported" (Markdown notes whose text Paperless's type sniffer reads as code). They would fail again every
night (02:40) and show up in quiet_failures as real errors. Their contents and the folder are unchanged.

After this: a refused file's title + size go into ~/.paperless-refused.json; next run skips it (counted as
skipped, one "refused before" line per run). A changed file (new size) is tried again.
Run on the NUC:  python3 patch_paperless_refused.py [path]   (backup <file>.bak-refused-20261209 when patching ~)
"""
import shutil
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "paperless_load.py")
s = p.read_text()


def sub(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


sub("""    sent = skipped = failed = 0
    for p in files:""", """    sent = skipped = failed = 0
    # 12-09: files Paperless refused by type ("File type ... not supported"), keyed by title, with the size
    # they had. Re-sent only when the size changes; before this the same 9 failed every night.
    refused_file = Path(os.environ.get("PAPERLESS_REFUSED", str(Path.home() / ".paperless-refused.json")))
    try:
        refused = json.loads(refused_file.read_text())
    except (OSError, ValueError):
        refused = {}
    known_refused = 0
    for p in files:""")
sub("""        title = f"{source}/{p.relative_to(folder).as_posix()}"
""", """        title = f"{source}/{p.relative_to(folder).as_posix()}"
        if refused.get(title) == p.stat().st_size:
            skipped += 1
            known_refused += 1
            continue
""")
sub("""        except RuntimeError as e:
            failed += 1
            print("FAIL", title, e)""", """        except RuntimeError as e:
            if "not supported" in str(e) and not dry:
                refused[title] = p.stat().st_size
            failed += 1
            print("FAIL", title, e)""")
sub("""    print(f"{source}: {len(files)} files, uploaded {sent}, skipped {skipped}, failed {failed}" + (" (dry run)" if dry else ""))""",
    """    if not dry and refused:
        refused_file.write_text(json.dumps(refused, indent=1, sort_keys=True))
    if known_refused:
        print(f"{source}: {known_refused} file(s) Paperless refused before (type not supported), not re-sent; list: {refused_file}")
    print(f"{source}: {len(files)} files, uploaded {sent}, skipped {skipped}, failed {failed}" + (" (dry run)" if dry else ""))""")
if p.resolve() == (Path.home() / "paperless_load.py").resolve():
    shutil.copy2(p, p.with_name(p.name + ".bak-refused-20261209"))
p.write_text(s)
print("patched", p)
