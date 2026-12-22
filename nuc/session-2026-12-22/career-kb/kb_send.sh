#!/bin/bash
# kb_send.sh jason|mom "message" (PC): copy the builders' files to the NUC repo, publish, pull back. jobs/ market/ packs/ belong to the NUC and are never sent (12-22: an old copy wiped the scores).
set -euo pipefail
cd "$(dirname "$0")"; who=$1; repo=career-kb; [ "$who" = mom ] && repo=career-kb-mom
tar -C "out/$who" --exclude=./jobs --exclude=./market --exclude=./packs -cf - . | ssh -p 850 server@100.64.0.10 "tar -C ~/$repo -xf - && bash ~/career-kb-tools/kb_publish.sh $repo '${2//\'/}'"
git -C "/c/Projects/$repo" pull -q --ff-only && echo "PC copy: $(git -C /c/Projects/$repo log --oneline -1)"
