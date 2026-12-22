#!/usr/bin/env bash
# wip_push.sh DIR REMOTE_URL DEVICE
# Saves EVERYTHING in one git copy to REMOTE under refs/wip/DEVICE/SLUG/ without touching the working tree,
# the real index or HEAD: unsaved edits + untracked files (a snapshot commit on top of HEAD), every local branch,
# every stash entry. Then reads the refs back from REMOTE and prints OK only if every pushed sha is there.
# Skipped from the snapshot (listed as SKIPPED, kept on disk): files over 50 MB, secret-looking names (.env, keys).
# Ignored files (.gitignore) are never in git; new-folder moves copy them separately.
# refs/wip/* is outside refs/heads and refs/tags, so the GitHub->Gitea mirror (--prune on heads/tags) never deletes it.
# PC: run inside `pass-cli run --env-file gitea-token.env` (GITEA_TOKEN -> Basic auth header, never printed).
# Written 2026-12-21 for P1-OPS-one-universal-project-folder-per-device.
# Also prints "SNAP <sha>" (the snapshot commit). Settings from `work`: WIP_SKIPLIST=FILE gets the skipped names,
# NUL-separated; WIP_LOCAL=1 makes the snapshot and stops before the push (no network).
# Dated saves (2026-12-22): each NEW unsaved state is also pushed as refs/wip/DEVICE/SLUG/at/<date-time>. WAS: only .../head,
# force-pushed, so the next 4-hour save replaced the only copy of an edit lost by accident. Never pruned here.
set -euo pipefail
d=$1; url=$2; dev=$3
slug=$(printf '%s' "$d" | sed -E 's#^(/c/|[Cc]:/)Users/USER/##; s#^/home/[^/]+/##; s#^/([a-z])/#\1-#; s#^([A-Za-z]):/#\1-#; s#[^A-Za-z0-9._-]+#-#g; s#^-+##')
ns="refs/wip/$dev/$slug"
cd "$d"
if [ -n "${GITEA_TOKEN:-}" ]; then
  export GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=http.extraHeader GIT_CONFIG_KEY_1=credential.helper GIT_CONFIG_VALUE_1=
  GIT_CONFIG_VALUE_0="Authorization: Basic $(printf 'Jason:%s' "$GITEA_TOKEN" | base64 -w0)"; export GIT_CONFIG_VALUE_0
fi
export GIT_TERMINAL_PROMPT=0
git config user.email >/dev/null 2>&1 || export GIT_AUTHOR_NAME="wip snapshot" GIT_AUTHOR_EMAIL="wip@$dev.local" GIT_COMMITTER_NAME="wip snapshot" GIT_COMMITTER_EMAIL="wip@$dev.local"
head=$(git rev-parse -q --verify HEAD^{commit} || true)
[ -z "${WIP_SKIPLIST:-}" ] || : > "$WIP_SKIPLIST"
tmpidx=$(mktemp); trap 'rm -f "$tmpidx"' EXIT
gi=$(git rev-parse --git-path index)
# cp -p (2026-12-22): git trusts a file whose size and whole-second time match the index unless the index is just as old. A
# plain cp made the copy newer, so a same-size edit in the same second as the last commit was left out of the save
# (test_work.sh 1f-1h failed on the NUC because of it, passed on the slower PC).
if [ -f "$gi" ]; then cp -p "$gi" "$tmpidx"; else rm -f "$tmpidx"; fi
export GIT_INDEX_FILE=$tmpidx
git add -A 2>/dev/null
total=0
while IFS= read -r -d '' f; do
  [ -f "$f" ] || continue
  sz=$(wc -c < "$f" | tr -d ' ')
  case "/$f" in */.env|*/.env.*|*.pem|*.key|*/id_rsa*|*/id_ed25519*|*credentials.json|*/secrets/*) s=1;; *) s=0;; esac
  if [ "$sz" -gt 52428800 ] || [ "$s" = 1 ]; then
    if [ -n "$head" ]; then git reset -q "$head" -- "$f"; else git rm -q --cached -- "$f"; fi
    echo "SKIPPED $f ($sz bytes)"
    [ -z "${WIP_SKIPLIST:-}" ] || printf '%s\0' "$f" >> "$WIP_SKIPLIST"
  else total=$((total+sz)); fi
done < <(if [ -n "$head" ]; then git diff --cached --name-only -z "$head"; else git ls-files -z; fi)
if [ "$total" -gt 2147483648 ]; then echo "ABORT $d: snapshot would add $total bytes (>2 GB)"; exit 3; fi
tree=$(git write-tree)
unset GIT_INDEX_FILE
# An unchanged folder reuses its last snapshot (refs/worktree/wip-last, local only), so it adds no second dated save.
last=$(git rev-parse -q --verify refs/worktree/wip-last || true); dated=1
if [ -n "$head" ] && [ "$tree" = "$(git rev-parse "$head^{tree}")" ]; then snap=$head; dated=
elif [ -n "$last" ] && [ "$tree" = "$(git rev-parse "$last^{tree}")" ] && [ "$head" = "$(git rev-parse -q --verify "$last^" || true)" ]; then snap=$last
else snap=$(git commit-tree "$tree" ${head:+-p "$head"} -m "wip snapshot: $dev $d $(date -Is)"); git update-ref refs/worktree/wip-last "$snap"; fi
echo "SNAP $snap"
[ -z "${WIP_LOCAL:-}" ] || exit 0
specs=("$snap:$ns/head")
[ -z "$dated" ] || specs+=("$snap:$ns/at/$(git log -1 --format=%cd --date=format:%Y-%m-%d-%H%M%S "$snap")")
while IFS= read -r b; do specs+=("refs/heads/$b:$ns/branches/$b"); done < <(git for-each-ref --format='%(refname:short)' refs/heads)
i=0; while IFS= read -r s; do specs+=("$s:$ns/stash/$i"); i=$((i+1)); done < <(git stash list --format=%H 2>/dev/null || true)
git push --quiet --force "$url" "${specs[@]}" 2>&1 | grep -vE '^\s*$|^remote: *$' | tail -3 || true
want=$(for s in "${specs[@]}"; do printf '%s %s\n' "$(git rev-parse "${s%%:*}")" "${s#*:}"; done | sort)
have=$(git ls-remote "$url" "$ns/*" | awk '{print $1" "$2}' | sort)
# Every ref we pushed must be on REMOTE with the same sha. Extra refs there are fine (2026-12-21): the old check was
# want = have, so one ref kept from earlier (refs/wip/pc/d-scratchpad-public/old/2026-12-21-0638) made each save say
# "SAVE FAILED" although all pushed refs had landed; a deleted local branch or dropped stash would do the same.
# Extras are never deleted here: they may be the only copy. Confirmed by test_wip_push.sh (old script fails 2 cases).
missing=$(comm -23 <(echo "$want" | LC_ALL=C sort) <(echo "$have" | LC_ALL=C sort))
if [ -z "$missing" ]; then echo "OK $d -> ${url##*/} $ns ($(echo "$want" | wc -l) refs, +$total bytes unsaved)"
else echo "MISMATCH $d, not on the remote:"; echo "$missing" | head -5; exit 2; fi
