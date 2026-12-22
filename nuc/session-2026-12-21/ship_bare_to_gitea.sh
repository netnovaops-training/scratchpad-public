#!/usr/bin/env bash
# ship_bare_to_gitea.sh LOCAL_BARE GITEA_REPO: copies a local bare repo holding refs/wip/* to the NUC and pushes those
# refs to Gitea from there (http://127.0.0.1:3000, NUC credential helper). Used when the public /git URL answers
# HTTP 413 (request too big) for a large first push. Verifies every ref sha, then deletes the NUC temp copy.
set -euo pipefail
b=$1; r=$2; n=$(basename "$b")
tar -C "$(dirname "$b")" -cf - "$n" | ssh nuc "set -e; mkdir -p /tmp/wipx; tar -C /tmp/wipx -xf -; cd /tmp/wipx/$n; U=http://127.0.0.1:3000/Jason/$r.git
git push -q --force \$U 'refs/wip/*:refs/wip/*' 2>&1 | tail -2
a=\$(git for-each-ref --format='%(objectname) %(refname)' refs/wip | sort)
c=\$(for x in \$(git for-each-ref --format='%(refname)' refs/wip); do git ls-remote \$U \$x; done | awk '{print \$1\" \"\$2}' | sort)
if [ -n \"\$a\" ] && [ \"\$a\" = \"\$c\" ]; then echo \"OK $n -> $r (\$(echo \"\$a\" | wc -l) refs)\"; else echo \"MISMATCH $n -> $r\"; fi
cd /; /bin/rm -rf /tmp/wipx"
