#!/bin/bash
# queue.sh: GPU work one after another (one model loaded at a time is much faster than two fighting for 12 GB).
cd "$(dirname "$0")"
until grep -q '"papers"' hw_read.log; do sleep 20; done
bash run.sh projects_build.py 'D:\scratchpad\nuc\session-2026-12-22\career-kb\out\jason' > projects.log 2>&1
cd ../../session-2026-12-21/mail-vault && for w in Jason Mom; do PROTON_PASS_KEY_PROVIDER=fs pass-cli run --env-file 'D:\scratchpad\nuc\session-2026-12-21\resume-maker\rm.env' -- py -3 -I background_card.py --who $w; done
