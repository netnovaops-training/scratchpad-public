#!/bin/bash
# 12-08 stricter rubric: clear every AI-judged score (typed and measured scores untouched), then judge them again.
# Run on the NUC: flock /tmp/ticket_brief.lock bash rejudge_all.sh   (holds the 10-min job's lock while it runs)
cd /home/user/nuc-homelab/bin || exit 1
python3 - <<'EOF'
import tickets_lib as tl
n = 0
for t in tl.all_tickets(closed=True):
    for i, r in enumerate(tl.results(t), 1):
        if r["source"] == "judged":
            tl.clear_judged(t["name"], i)
            n += 1
print("cleared", n)
EOF
for i in 1 2 3 4 5 6 7 8 9 10; do
  python3 ticket_judge.py --backfill --max 40 || break
  left=$(python3 -c "import tickets_lib as tl, ticket_judge as j; print(sum(len(j.unscored(t)) for t in tl.all_tickets(closed=True)))")
  echo "round $i: unscored left $left"
  [ "$left" -le 3 ] && break
done
