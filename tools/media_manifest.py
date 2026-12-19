"""Media manifest: copy git-tracked media to a store, write a manifest, restore it.

Ticket P2-BAK-media-out-repos-d-working-copy, Plan steps 2+3:
  2) the repo keeps only a manifest (path, bytes, sha256); the media itself lives
     in a working copy on D: (D:/Media/<repo-name>/<same relative path>), which
     the NAS master and Kopia/Google Drive copy later;
  3) a fetch command restores the media into a fresh checkout from the store.

This tool never deletes or untracks anything. `snapshot` only COPIES into the
store (skips files already there with the same hash) and writes the manifest;
removing media from git is Plan step 4 and needs Jason's yes.

Usage:
    py -3 -I media_manifest.py snapshot REPO --store D:/Media/scratchpad
           [--prefix nuc/session-] [--manifest FILE]
    py -3 -I media_manifest.py fetch MANIFEST --store D:/Media/scratchpad --to DIR
    py -3 -I media_manifest.py verify MANIFEST --root DIR

Manifest = JSON {"repo", "time", "store", "files": [{"path","bytes","sha256"}]}.
The store is a plain path mirror (not content-addressed) so Jason can browse it
and Kopia snapshots read like the repo.

Outcome notes:
- 2026-12-09 22:xx autopilot, first version. Media extensions are imported
  from media_inventory.py (step 1) so both tools agree on what "media" is.
- CONFIRMED 2026-12-09: snapshot --prefix nuc/session- copied 3759 files
  (452.5 MB) to D:/Media/scratchpad; second run copied 0 (idempotent); verify
  of store and repo 0 bad; fetch into an empty temp folder + verify 0 bad;
  one byte appended to a restored file -> verify exit 1 naming that file,
  fetch repaired it -> 0 bad. Nothing removed from git.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from media_inventory import MEDIA_EXT  # noqa: E402  same list as step 1


def sha256(path):
    """Return the hex sha256 of a file, read in 1 MiB blocks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def tracked_media(repo, prefix):
    """Return sorted repo-relative media paths git tracks, under `prefix`."""
    out = subprocess.run(["git", "-C", repo, "ls-files", "-z"],
                         capture_output=True, check=True).stdout.decode("utf-8", "replace")
    return sorted(p for p in out.split("\0") if p and p.startswith(prefix)
                  and os.path.splitext(p)[1].lower() in MEDIA_EXT)


def copy_verified(src, dst, want):
    """Copy src to dst (via a .part file) and check the copy hashes to `want`."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    shutil.copy2(src, tmp)
    got = sha256(tmp)
    if got != want:
        os.replace(tmp, dst + ".bad")  # kept for a look, never silently used
        raise RuntimeError(f"hash mismatch after copy: {dst}")
    os.replace(tmp, dst)


def snapshot(a):
    """Copy every tracked media file into the store and write the manifest."""
    files, copied, same, missing = [], 0, 0, []
    for rel in tracked_media(a.repo, a.prefix):
        src = os.path.join(a.repo, rel)
        if not os.path.isfile(src):
            missing.append(rel)
            continue
        digest = sha256(src)
        dst = os.path.join(a.store, rel)
        if os.path.isfile(dst) and sha256(dst) == digest:
            same += 1
        else:
            if os.path.exists(dst):
                # Store copy differs: keep the old one beside it, never overwrite.
                os.replace(dst, dst + ".old-" + datetime.date.today().isoformat())
            copy_verified(src, dst, digest)
            copied += 1
        files.append({"path": rel, "bytes": os.path.getsize(src), "sha256": digest})
    man = {"repo": os.path.abspath(a.repo), "prefix": a.prefix, "store": os.path.abspath(a.store),
           "time": datetime.datetime.now().isoformat(timespec="seconds"), "files": files}
    out = a.manifest or os.path.join(a.repo, "media-manifest.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(man, f, indent=1)
        f.write("\n")
    mb = sum(x["bytes"] for x in files) / 1e6
    print(f"snapshot: {len(files)} files {mb:.1f} MB, copied {copied}, already in store {same}, "
          f"missing on disk {len(missing)}; manifest {out}")
    return 0


def fetch(a):
    """Restore every manifest file from the store into --to, verifying hashes."""
    man = json.load(open(a.manifest, encoding="utf-8"))
    bad = 0
    for x in man["files"]:
        src = os.path.join(a.store, x["path"])
        dst = os.path.join(a.to, x["path"])
        if os.path.isfile(dst) and sha256(dst) == x["sha256"]:
            continue
        try:
            copy_verified(src, dst, x["sha256"])
        except (OSError, RuntimeError) as e:
            bad += 1
            print(f"FAIL {x['path']}: {type(e).__name__}", file=sys.stderr)
    print(f"fetch: {len(man['files'])} files, failed {bad}")
    return 1 if bad else 0


def verify(a):
    """Check every manifest file under --root exists with the right hash."""
    man = json.load(open(a.manifest, encoding="utf-8"))
    bad = [x["path"] for x in man["files"]
           if not os.path.isfile(os.path.join(a.root, x["path"]))
           or sha256(os.path.join(a.root, x["path"])) != x["sha256"]]
    print(f"verify: {len(man['files'])} files, bad {len(bad)}")
    for p in bad[:20]:
        print("BAD", p)
    return 1 if bad else 0


def main():
    """Parse the sub-command and run it."""
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("repo")
    s.add_argument("--store", required=True)
    s.add_argument("--prefix", default="")
    s.add_argument("--manifest")
    f = sub.add_parser("fetch")
    f.add_argument("manifest")
    f.add_argument("--store", required=True)
    f.add_argument("--to", required=True)
    v = sub.add_parser("verify")
    v.add_argument("manifest")
    v.add_argument("--root", required=True)
    a = ap.parse_args()
    return {"snapshot": snapshot, "fetch": fetch, "verify": verify}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
