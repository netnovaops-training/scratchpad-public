#!/bin/bash
# Build the project-base export on the PC (Git Bash). Ticket P1-BAK-export-whole-project-base-media-private.
# Jason 2026-12-13: whole project base, no media -> private GitHub snapshot + encrypted Google Drive copy.
# Usage: bash export_project_base.sh [--docs] [OUT]
#   default OUT D:/export/project-base (GitHub copy: text/code/config only)
#   --docs adds office documents (pdf/docx/...) -> only for the encrypted Drive copy, never GitHub.
# Every machine filters its own files with export_filter.py (no media, no secrets files, no build junk, <5 MB).
# Gitea repos: HEAD of the default branch only (no history), via git archive inside the Gitea container.
set -euo pipefail
DOCS=""; [ "${1:-}" = "--docs" ] && { DOCS="--docs"; shift; }
OUT="${1:-D:/export/project-base-$(date +%Y%m%d)}"
F="D:/scratchpad/tools/export_filter.py"
NUC="server@100.64.0.10"
PI=(-J "$NUC" -p 850 jason@100.64.0.11)
mkdir -p "$OUT"

local_copy() {   # $1 source root, $2 dest subdir
  python -I - "$1" "$OUT/$2" "$F" $DOCS <<'EOF'
import os, shutil, subprocess, sys
src, dst, flt = sys.argv[1:4]
rels = subprocess.run([sys.executable, "-I", flt, src] + sys.argv[4:], capture_output=True, check=True).stdout.split(b"\0")
n = 0
for r in rels:
    if not r:
        continue
    r = os.fsdecode(r); d = os.path.join(dst, r)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    shutil.copyfile(os.path.join(src, r), d); n += 1
print(f"{src} -> {dst}: {n} files")
EOF
}

remote_copy() {   # $1 ssh target args (array name), $2 remote root, $3 dest subdir
  local -n T=$1
  mkdir -p "$OUT/$3"
  ssh "${T[@]}" "cat > /tmp/export_filter.py" < "$F"
  ssh "${T[@]}" "cd $2 && python3 /tmp/export_filter.py . $DOCS | tar --null --ignore-failed-read -T - -chf - 2>/dev/null" | tar --force-local -xf - -C "$OUT/$3"
  echo "$2 -> $OUT/$3: $(find "$OUT/$3" -type f | wc -l) files"
}

local_copy "C:/Jasons New Site/www" pc/www
local_copy "D:/scratchpad" pc/scratchpad
local_copy "C:/Users/USER/Projects" pc/Projects

NUCT=("$NUC")
remote_copy NUCT "~/nuc-homelab" nuc/nuc-homelab
remote_copy NUCT "~/career-plan" nuc/career-plan
mkdir -p "$OUT/nuc/music-sort"
ssh "$NUC" 'cd ~/music-sort && tar -cf - *.py *.sh *.yaml beetsplug/*.py canon.json 2>/dev/null' | tar --force-local -xf - -C "$OUT/nuc/music-sort"
remote_copy PI "~/stack/" pi/stack

mkdir -p "$OUT/gitea"
ssh "$NUC" 'docker exec -u git nuc-homelab-gitea-1 sh -c '"'"'cd /data/git/repositories && for r in */*.git; do
  git --git-dir="$r" rev-parse -q --verify HEAD >/dev/null 2>&1 || continue
  git --git-dir="$r" archive --format=tar --prefix="${r%.git}/" HEAD; done'"'"' ' \
  | tar --force-local -xif - -C "$OUT/gitea" || echo "gitea: some symlinks skipped (Windows)"
# the same filter for the Gitea checkouts (drop media/secrets/junk that live in the repos)
python -I - "$OUT/gitea" "$F" $DOCS <<'EOF'
import os, subprocess, sys
root, flt = sys.argv[1:3]
keep = {os.path.normpath(os.fsdecode(r)) for r in subprocess.run([sys.executable, "-I", flt, root] + sys.argv[3:],
        capture_output=True, check=True).stdout.split(b"\0") if r}
gone = 0
for d, _, fs in os.walk(root, topdown=False):
    for f in fs:
        p = os.path.join(d, f)
        if os.path.normpath(os.path.relpath(p, root)) not in keep:
            os.remove(p); gone += 1
    if not os.listdir(d) and d != root:
        os.rmdir(d)
print(f"gitea: removed {gone} filtered files")
EOF
echo "TOTAL $(find "$OUT" -type f | wc -l) files, $(du -sh "$OUT" | cut -f1)"
