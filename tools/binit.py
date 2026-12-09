#!/usr/bin/env python3
"""binit.py - Jason's bin: removed things go to the system trash and a log says what, from where, when and why.

Jason 2026-12-07: "Make it like a regular trash bin: files are not removed after 30 days. They are sent there and a
log of the files and contents and its original location is kept and date and time. So that when I finally flush the
bin, I can do it once and know if anything is not supposed to be in there." This REPLACES the 30-day, then 14-day,
archive timer (~/archive/30day, D:\\archive\\30day). Nothing here ever deletes on a timer; only `flush` empties the
bin, and only after Jason types FLUSH.

    binit.py add PATH... --why "reason"   list every file (manifest) + secret check, then move it to the trash:
                                          Linux = freedesktop trash (trash-put; trash-restore brings it back),
                                          PC    = Windows Recycle Bin (right-click > Restore brings it back)
    binit.py import [--why "reason"]      log what is already in the trash but not in the log yet
    binit.py review                       what is in the bin now: one line per item, secrets flagged, total size
    binit.py flush                        JASON ONLY: prints the review, asks for FLUSH, empties the bin, marks the log

Files it keeps (in ARCHIVE = ~/archive on Linux, D:\\archive on the PC):
    BIN-LOG.md        the page to read before flushing (rebuilt from the jsonl on every change)
    bin-log.jsonl     one JSON record per binned item (the tool's own record)
    bin-manifests/    one .tsv per item: relative path, bytes, modified, secret kinds found, note
Secret check: file names that are keys/env files, plus D:\\scratchpad\\tools\\secret_scan.py's value patterns
(kinds only, never a value). Folders like .git, node_modules, target and build are counted, not listed file by file.

Verified 2026-12-07: NUC import logged 233 trash items (233 manifests, none overwritten), add moved 3 folders
and trash-list showed them; Pi import 18. PC: the canary check refused (Recycle Bin does not work from Claude's
session) and left the test file in place. Timers off the same day: NUC + Pi cron `trash-empty 30`, Windows
Storage Sense Recycle Bin days (StoragePolicy 256 = 0, never).
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

WIN = os.name == "nt"
ARCHIVE = Path(r"D:\archive") if WIN else Path.home() / "archive"
LOG_MD, LOG_J, MAN = ARCHIVE / "BIN-LOG.md", ARCHIVE / "bin-log.jsonl", ARCHIVE / "bin-manifests"
TRASH = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "Trash"
SKIP = {".git", "node_modules", "target", "build", ".gradle", "__pycache__", ".venv", "venv", "site-packages",
        "intermediates", ".crates.io"}
KEYNAME = re.compile(r"(?i)(^id_(rsa|ed25519|ecdsa|dsa)$|\.(pem|key|p12|pfx|kdbx|keystore|jks)$|^\.env(\..*)?$|\.env$)")


def _load_scanner():
    """Return secret_scan.py as a module (next to this file, or the PC tools folder), or None if neither exists."""
    for p in (Path(__file__).with_name("secret_scan.py"), Path(r"D:\scratchpad\tools\secret_scan.py")):
        if p.exists():
            spec = importlib.util.spec_from_file_location("secret_scan", p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    return None


SS = _load_scanner()


def now() -> str:
    """Local date and time, to the second, as the log shows it."""
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def human(n: int) -> str:
    """Bytes as a short size (12.3 MB)."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


def _describe(p: Path, rel: str) -> list:
    """One manifest row for one file: [relative path, bytes, modified, secret kinds, note]."""
    st = p.lstat()
    kinds = []
    if KEYNAME.search(p.name):
        kinds.append("key or env file")
    if SS and p.is_file() and (p.suffix.lower() in SS.TEXT_EXT or p.name.startswith(".env")):
        try:
            kinds += sorted(SS.scan(p))
        except Exception as e:  # a scan error must not stop the bin; note it instead
            kinds.append(f"scan failed: {type(e).__name__}")
    mod = dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
    return [rel, st.st_size, mod, ";".join(kinds), ""]


def manifest(root: Path) -> list[list]:
    """Every file under root (or root itself), with SKIP folders summarised as one row each."""
    if root.name.endswith(".tar.zst") and root.is_file() and not WIN:
        # trash-squeeze.sh (NUC/Pi) packs old trash folders as .tar.zst: list what is inside, not just the pack
        out = subprocess.run(["tar", "--zstd", "-tvf", str(root)], capture_output=True, text=True, errors="replace")
        rows = [_describe(root, root.name)]
        rows[0][4] = "packed by trash-squeeze; contents below (not secret-scanned)"
        for line in out.stdout.splitlines():
            parts = line.split(None, 5)
            if len(parts) == 6 and not parts[0].startswith("d"):
                rows.append([parts[5], 0, f"{parts[3]} {parts[4]}", "", f"inside pack, {parts[2]} bytes"])
        return rows
    if not root.is_dir() or root.is_symlink():
        return [_describe(root, root.name)]
    rows = []
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        keep = []
        for n in dirnames:
            if n not in SKIP:
                keep.append(n)
                continue
            count = size = 0
            for dp, _, fs in os.walk(d / n):
                for f in fs:
                    try:
                        size += (Path(dp) / f).lstat().st_size
                        count += 1
                    except OSError:
                        pass
            rows.append([str((d / n).relative_to(root)) + "/", size, "", "", f"{count} files, counted not listed"])
        dirnames[:] = keep
        for f in filenames:
            p = d / f
            try:
                rows.append(_describe(p, str(p.relative_to(root))))
            except OSError as e:
                rows.append([str(p.relative_to(root)), 0, "", "", f"unreadable: {e.strerror}"])
    return rows


def trash_items() -> list[dict]:
    """What the system trash holds now: [{trash_name, from, binned, location}]."""
    if WIN:
        ps = ("$rb=(New-Object -ComObject Shell.Application).Namespace(10); $o=@(); foreach($i in $rb.Items()){"
              "$d=$i.ExtendedProperty('System.Recycle.DateDeleted'); "
              "$o+=[pscustomobject]@{trash_name=(Split-Path $i.Path -Leaf); name=$i.Name; "
              "from=$i.ExtendedProperty('System.Recycle.DeletedFrom'); "
              "binned=$(if($d){([datetime]$d).ToString('yyyy-MM-dd HH:mm:ss')}else{''}); location=$i.Path}}; "
              "ConvertTo-Json -Compress -InputObject $o")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                             encoding="utf-8", errors="replace").stdout.strip()
        items = json.loads(out) if out else []
        for i in items:
            i["from"] = str(Path(i["from"]) / i["name"]) if i.get("from") else i["name"]
        return items
    items = []
    for info in sorted((TRASH / "info").glob("*.trashinfo")):
        txt = info.read_text("utf-8", "replace")
        path = re.search(r"(?m)^Path=(.*)$", txt)
        when = re.search(r"(?m)^DeletionDate=(.*)$", txt)
        name = info.name[: -len(".trashinfo")]
        items.append({"trash_name": name, "from": unquote(path.group(1)) if path else "?",
                      "binned": when.group(1).replace("T", " ") if when else "", "location": str(TRASH / "files" / name)})
    return items


def _same(entry_name: str, trash_name: str) -> bool:
    """True if a log entry's trash name is this trash item (trash-squeeze.sh adds .tar.zst / .zst on the NUC)."""
    return trash_name in (entry_name, entry_name + ".tar.zst", entry_name + ".zst")


def load() -> list[dict]:
    """All log records, oldest first."""
    if not LOG_J.exists():
        return []
    return [json.loads(l) for l in LOG_J.read_text("utf-8").splitlines() if l.strip()]


def save(entries: list[dict]) -> None:
    """Write the jsonl and rebuild BIN-LOG.md from it."""
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    LOG_J.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries), "utf-8")
    entries.sort(key=lambda e: e["binned"])
    inbin = [e for e in entries if e["status"] == "in bin"]
    lines = [f"# Bin log ({platform.node()})", "",
             "Everything removed goes to the system trash and is logged here. Nothing is removed on a timer.",
             "Before flushing: read **In the bin now**, open a manifest if unsure, restore anything that should stay.",
             f"Restore: {'Recycle Bin > right-click > Restore' if WIN else 'trash-restore <original path>'}. "
             f"Flush (Jason only): `{'py' if WIN else 'python3'} binit.py flush`.", "",
             f"## In the bin now: {len(inbin)} items, {human(sum(e['bytes'] for e in inbin))}", "",
             "| Binned | Original location | Files | Size | Secrets | Why | Manifest |", "|---|---|---|---|---|---|---|"]
    for e in inbin:
        sec = f"**{e['secrets']} flagged**" if e["secrets"] else "none"
        lines.append(f"| {e['binned']} | `{e['from']}` | {e['files']} | {human(e['bytes'])} | {sec} | "
                     f"{e['why'].replace('|', '/')} | {Path(e['manifest']).name} |")
    gone = [e for e in entries if e["status"] != "in bin"]
    if gone:
        lines += ["", "## No longer in the bin", "", "| Binned | Original location | Size | What happened |",
                  "|---|---|---|---|"]
        lines += [f"| {e['binned']} | `{e['from']}` | {human(e['bytes'])} | {e['status']} |" for e in gone]
    LOG_MD.write_text("\n".join(lines) + "\n", "utf-8")


def record(src_label: str, walk_root: Path, why: str, binned: str, trash_name: str) -> dict:
    """Write the manifest for one item and return its log record."""
    MAN.mkdir(parents=True, exist_ok=True)
    rows = manifest(walk_root)
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(src_label).name)[:60] or "item"
    stamp = re.sub(r"[^0-9]", "", binned)[:14] or dt.datetime.now().strftime("%Y%m%d%H%M%S")
    mpath = MAN / f"{stamp}-{safe}.tsv"
    n = 2
    while mpath.exists():  # same name binned in the same second (autopilot locks): never overwrite a manifest
        mpath = MAN / f"{stamp}-{safe}-{n}.tsv"
        n += 1
    with mpath.open("w", encoding="utf-8") as f:
        f.write(f"# from\t{src_label}\n# binned\t{binned}\n# why\t{why}\n")
        f.write("path\tbytes\tmodified\tsecrets\tnote\n")
        for r in rows:
            f.write("\t".join(str(c) for c in r) + "\n")
    files = sum(int(r[4].split()[0]) if r[4].endswith("counted not listed") else 1 for r in rows)
    packed = [int(r[4].split()[2]) for r in rows if r[4].startswith("inside pack")]
    if packed:  # a .tar.zst: count the files inside, and keep bytes = the pack's real size on disk
        files = len(packed)
    flagged = [r[0] for r in rows if r[3]]
    top = sorted({r[0].replace("\\", "/").split("/")[0] for r in rows})[:15]
    return {"binned": binned, "from": src_label, "host": platform.node(), "why": why, "files": files,
            "bytes": sum(int(r[1]) for r in rows), "secrets": len(flagged), "secret_files": flagged[:30],
            "top": top, "manifest": str(mpath), "trash_name": trash_name, "status": "in bin"}


def _recycle(target: Path) -> None:
    """Windows: ask the shell to move target to the Recycle Bin."""
    kind = "DeleteDirectory" if target.is_dir() else "DeleteFile"
    ps = (f"Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::{kind}"
          "($env:BIN_TARGET,'OnlyErrorDialogs','SendToRecycleBin')")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, env={**os.environ, "BIN_TARGET": str(target)})


def _bin_works_here(p: Path) -> bool:
    """Windows: recycle a tiny canary file next to p and check it really landed in the Recycle Bin.

    2026-12-07 03:20, the lesson this exists for: from Claude Code's session the same VB SendToRecycleBin call
    returned success but the files did NOT reach the D: Recycle Bin; they were deleted for good (D: archive
    2026-11-17..12-02, about 4.9 GB). A 4-byte test file did the same. So never trust the call: prove it first.
    The canary's own Recycle Bin entry ($R and $I files) is removed afterwards so it does not clutter the bin.
    """
    canary = p.parent / f".binit-canary-{os.getpid()}.txt"
    canary.write_text("binit canary\n", "utf-8")
    before = {i["trash_name"] for i in trash_items()}
    _recycle(canary)
    # match on the stem: Explorer hides known extensions, so the bin may list the canary without ".txt"
    hit = [i for i in trash_items() if i["trash_name"] not in before and canary.stem in i["from"]]
    for i in hit:
        r = Path(i["location"])
        for f in (r, r.with_name("$I" + r.name[2:])):
            try:
                f.unlink()
            except OSError:
                pass
    return bool(hit)


def _move_to_trash(p: Path) -> None:
    """Send p to the system trash; raise if it is still there afterwards."""
    if WIN:
        if not _bin_works_here(p):
            raise RuntimeError("the Recycle Bin is not working from this session (a test file was deleted for good, "
                               "not recycled). Nothing was moved. Run binit.py from your own terminal instead.")
        for f in ([p] if p.is_file() else p.rglob("*")):
            try:
                if f.is_file() and not os.access(f, os.W_OK):
                    os.chmod(f, 0o666)  # a read-only file (git objects) made the Recycle Bin refuse, 2026-12-07
            except OSError:
                pass
        _recycle(p)
    else:
        subprocess.run(["trash-put", "--", str(p)], check=True)
    if p.exists() or p.is_symlink():
        raise RuntimeError(f"still there after moving to the bin: {p}")


def cmd_add(paths: list[str], why: str) -> int:
    """Manifest, then trash, then log each path. Stops at the first failure (nothing half-logged)."""
    entries = load()
    for raw in paths:
        p = Path(raw).expanduser().absolute()
        if not (p.exists() or p.is_symlink()):
            print(f"not found: {p}")
            return 1
        rec = record(str(p), p, why, now(), "")
        before = {i["trash_name"] for i in trash_items()}
        _move_to_trash(p)
        new = [i for i in trash_items() if i["trash_name"] not in before]
        mine = [i for i in new if Path(i["from"]).name == p.name] or new
        rec["trash_name"] = mine[-1]["trash_name"] if mine else ""
        entries.append(rec)
        save(entries)
        flag = f", {rec['secrets']} files with SECRETS (see manifest)" if rec["secrets"] else ""
        print(f"binned {p} ({rec['files']} files, {human(rec['bytes'])}{flag})")
    return 0


def cmd_import(why: str) -> int:
    """Log trash items the log does not know (binned by hand, by the old rm wrapper, or before this tool)."""
    entries = load()
    known = [e["trash_name"] for e in entries if e["status"] == "in bin" and e["trash_name"]]
    n = 0
    for i in trash_items():
        if any(_same(k, i["trash_name"]) for k in known):
            continue
        entries.append(record(i["from"], Path(i["location"]), why, i["binned"] or now(), i["trash_name"]))
        n += 1
    save(entries)
    print(f"imported {n} items already in the bin")
    return 0


def refresh(entries: list[dict]) -> list[dict]:
    """Mark log records whose item has left the trash (restored, or emptied outside this tool)."""
    names = [i["trash_name"] for i in trash_items()]
    for e in entries:
        if e["status"] == "in bin" and e["trash_name"] and not any(_same(e["trash_name"], n) for n in names):
            e["status"] = f"left the bin by {now()[:10]} (restored, or emptied outside binit)"
    return entries


def cmd_review() -> int:
    """Print what is in the bin now and anything in the trash that is not logged."""
    entries = refresh(load())
    save(entries)  # also sorts oldest first
    inbin = [e for e in entries if e["status"] == "in bin"]
    print(f"In the bin: {len(inbin)} items, {human(sum(e['bytes'] for e in inbin))}  (full page: {LOG_MD})")
    for e in inbin:
        sec = f"  SECRETS x{e['secrets']}" if e["secrets"] else ""
        print(f"  {e['binned']}  {e['from']}  [{e['files']} files, {human(e['bytes'])}]{sec}  - {e['why']}")
    known = [e["trash_name"] for e in inbin]
    loose = [i for i in trash_items() if not any(_same(k, i["trash_name"]) for k in known)]
    if loose:
        print(f"NOT LOGGED ({len(loose)}): run `binit.py import` first")
        for i in loose[:20]:
            print(f"  {i['binned']}  {i['from']}")
    return 0


def cmd_flush() -> int:
    """Jason only: show the review, ask for FLUSH, empty the system trash, mark every record flushed."""
    cmd_review()
    if not sys.stdin.isatty():
        print("flush needs a person at the keyboard: run it yourself in a terminal")
        return 1
    if input("Type FLUSH to empty the bin for good: ").strip() != "FLUSH":
        print("nothing flushed")
        return 1
    if WIN:
        subprocess.run(["powershell", "-NoProfile", "-Command", "Clear-RecycleBin -Force"], check=True)
    else:
        subprocess.run(["trash-empty", "-f"], check=True)
    entries = load()
    for e in entries:
        if e["status"] == "in bin":
            e["status"] = f"flushed {now()}"
    save(entries)
    print("bin emptied; the log keeps the record")
    return 0


def main() -> int:
    """Command line entry point."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("paths", nargs="+")
    a.add_argument("--why", required=True)
    i = sub.add_parser("import")
    i.add_argument("--why", default="already in the bin before the log existed")
    sub.add_parser("review")
    sub.add_parser("flush")
    args = ap.parse_args()
    if args.cmd == "add":
        return cmd_add(args.paths, args.why)
    if args.cmd == "import":
        return cmd_import(args.why)
    if args.cmd == "review":
        return cmd_review()
    return cmd_flush()


if __name__ == "__main__":
    sys.exit(main())
