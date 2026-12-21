#!/usr/bin/env bash
# test-skills.sh (2026-12-03): Print Dammit skills test, run on the NUC. Made-up samples only (no real papers).
# Shares a receipt, a VA letter, a flyer and a job answer as text, waits, lists the layout each got, and keeps the
# PDFs in ~/sandbox/pd-skill-test/ for a look. Then removes the test items from Mom's list. Never prints.
set -uo pipefail
B=http://100.64.0.17:8790
A=(-H "X-Auth-Email: user1@example.com" -H "X-Requested-With: printdammit" -H "Content-Type: application/json")
OUT=~/sandbox/pd-skill-test; mkdir -p "$OUT"
ids=()
share() {  # kind title text
  r=$(python3 -c 'import json,sys;print(json.dumps({"kind":sys.argv[1],"title":sys.argv[2],"text":sys.argv[3]}))' "$1" "$2" "$3" \
      | curl -s -X POST "${A[@]}" --data-binary @- $B/api/text)
  id=$(sed -n 's/.*"id": "\([a-f0-9]*\)".*/\1/p' <<<"$r"); ids+=("$id"); echo "  sent $2 ($1): ${id:-$r}"
}
share auto "Smiths receipt" $'SMITHS FOOD & DRUG #4412\nLas Vegas NV\n12/02/2026 3:41 PM\n\nBANANAS 2.31 LB      1.39\nMILK 1 GAL           3.99\nBREAD WHEAT          2.79\nEGGS LG 12           4.49\n\nSUBTOTAL            12.66\nTAX                  0.00\nTOTAL               12.66\nVISA ****1234       12.66\nTHANK YOU'
share auto "VA letter" $'Department of Veterans Affairs\nVA Southern Nevada Healthcare System\n\nDear Ms. Example,\n\nYour primary care appointment is scheduled for Thursday, December 11, 2026 at 2:30 PM at the North Las Vegas VA Medical Center, 6900 N Pecos Rd, Building 1, Clinic 2B.\n\nPlease arrive 15 minutes early and bring your VA ID card and a list of your medications.\n\nTo reschedule call 555-0119 at least 24 hours before. Your claim number is 12-345678.\n\nSincerely,\nScheduling Office'
share flyer "Bake sale" $'Church bake sale Saturday December 13 from 9am to 1pm in the fellowship hall at 1200 Main St. Pies $8, cookies $1 each. All money goes to the food pantry. Questions? Call Linda at 702-555-0199. Bring a friend!'
share job "Job answers" $'Application for Front Desk Clerk at Desert Inn Suites\nName: Jane Example\nPhone 555-0121\nEmail jane@example.com\n\nWork history:\nCashier, Smiths, 2019 to 2024. Ran register, helped customers, closed out drawer.\nReceptionist, Sunrise Dental, 2015 to 2019. Answered phones, scheduled patients.\n\nWhy do you want this job? I like helping people and I am always on time.\nAvailable to start December 15. References available on request. Bring photo ID to the interview.'
echo "  waiting for the PC model (up to 4 min)"
for i in $(seq 1 80); do sleep 3; n=$(curl -s "${A[@]}" $B/api/state | grep -o '"status": "converting"' | wc -l); [ "$n" -eq 0 ] && break; done
curl -s "${A[@]}" $B/api/state | python3 -c '
import json, sys
want = sys.argv[1:]
for i in json.load(sys.stdin)["queue"]:
    if i["id"] in want:
        print("  %-16s %-8s pages=%s layout=%s %s" % (i["name"], i["status"], i["pages"], i.get("skill", "-"), i.get("error", "")))' "${ids[@]}"
for id in "${ids[@]}"; do curl -s "${A[@]}" -o "$OUT/$id.pdf" $B/api/file/$id; done
echo "  PDFs kept in $OUT"
for id in "${ids[@]}"; do curl -s -o /dev/null -X POST "${A[@]}" -d "{\"id\":\"$id\"}" $B/api/delete; done
echo "  removed ${#ids[@]} test items"
