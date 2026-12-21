#!/usr/bin/env bash
# test-actions.sh (2026-12-03): Print Dammit "what do you want?" actions test, run on the NUC. Made-up samples.
# Uploads a VA letter, a resume and a job posting; runs each action; lists results; keeps PDFs in
# ~/sandbox/pd-action-test/; removes all test items. Never prints.
set -uo pipefail
B=http://100.64.0.16:8790
A=(-H "X-Auth-Email: user1@example.com" -H "X-Requested-With: printdammit")
J=(-H "Content-Type: application/json")
OUT=~/sandbox/pd-action-test; mkdir -p "$OUT"; rm -f "$OUT"/*.pdf
T=$(mktemp -d /tmp/pdact.XXXX)
printf 'Department of Veterans Affairs\nVA Southern Nevada Healthcare System\nPO Box 360001, North Las Vegas NV 89036\n\nDear Ms. Example,\n\nYour primary care appointment is Thursday, December 11, 2026 at 2:30 PM at the North Las Vegas VA Medical Center, 6900 N Pecos Rd, Building 1, Clinic 2B. Your doctor is Dr. Maria Lopez.\n\nPlease arrive 15 minutes early and bring your VA ID card and a list of your medications. Lab work must be done by December 9 at the lab in Building 3 (no appointment needed, 7 AM to 3 PM).\n\nTo reschedule call 555-0119 at least 24 hours before. Pharmacy refills: 555-0120 or myhealth.va.gov. Your travel pay claim can be filed at the kiosk or online; mileage reimbursement is $0.415 per mile.\n\nYour claim number is 12-345678. Questions about your benefits: 1-800-827-1000.\n\nSincerely,\nScheduling Office\n' > $T/va.txt
printf 'Jane Example\n555-0121  jane@example.com  Las Vegas NV\n\nExperience\nCashier, Smiths Food & Drug, 2019-2024: ran register, handled cash and cards, helped customers find items, trained 3 new cashiers, closed out drawer nightly.\nReceptionist, Sunrise Dental, 2015-2019: answered 6-line phone, scheduled patients in Dentrix, checked patients in, collected copays.\n\nEducation\nHigh school diploma, Valley High School, 1990\n\nSkills: customer service, cash handling, scheduling, Microsoft Word\n' > $T/resume.txt
printf 'Front Desk Agent - Desert Inn Suites, Las Vegas\nWe need a friendly front desk agent to check guests in and out, answer phones, take reservations, handle cash and card payments, and resolve guest issues. Requirements: 2+ years customer service, cash handling, computer skills, Opera PMS a plus, weekend availability. Pay $17/hr. Apply by December 20.\n' > $T/post.txt
up() { curl -s -X PUT "${A[@]}" -H "X-Filename: $2" --data-binary @$T/$1 $B/api/upload | sed -n 's/.*"id": "\([a-f0-9]*\)".*/\1/p'; }
va=$(up va.txt "VA letter.txt"); re=$(up resume.txt "My resume.txt"); po=$(up post.txt "Front desk job.txt")
ids=($va $re $po); sleep 25
for a in short detail big breakdown contacts todo top5 glance; do
  id=$(curl -s -X POST "${A[@]}" "${J[@]}" -d "{\"id\":\"$va\",\"action\":\"$a\"}" $B/api/nicer | sed -n 's/.*"id": "\([a-f0-9]*\)".*/\1/p'); ids+=($id)
done
id=$(curl -s -X POST "${A[@]}" "${J[@]}" -d "{\"id\":\"$re\",\"action\":\"tailor\",\"with\":\"$po\"}" $B/api/nicer | sed -n 's/.*"id": "\([a-f0-9]*\)".*/\1/p'); ids+=($id)
echo "tailor without posting: $(curl -s -X POST "${A[@]}" "${J[@]}" -d "{\"id\":\"$re\",\"action\":\"tailor\"}" $B/api/nicer)"
echo "waiting (up to 8 min, 9 model calls)"
for i in $(seq 1 160); do sleep 3; curl -s "${A[@]}" $B/api/state | grep -q '"status": "converting"' || break; done
curl -s "${A[@]}" $B/api/state | python3 -c '
import json, sys
want = sys.argv[1:]
for i in json.load(sys.stdin)["queue"]:
    if i["id"] in want[3:]:
        print("  %-44s %-8s pages=%s layout=%s %s" % (i["name"][:44], i["status"], i["pages"], i.get("skill", "-"), i.get("error", "")))' "${ids[@]}"
for id in "${ids[@]:3}"; do n=$(curl -s "${A[@]}" $B/api/state | python3 -c "import json,sys;print([i['name'] for i in json.load(sys.stdin)['queue'] if i['id']=='$id'][0].split(':')[0].replace(' ','_').replace('?',''))"); curl -s "${A[@]}" -o "$OUT/$n.pdf" $B/api/file/$id; done
for id in "${ids[@]}"; do curl -s -o /dev/null -X POST "${A[@]}" "${J[@]}" -d "{\"id\":\"$id\"}" $B/api/delete; done
rm -f $T/va.txt $T/resume.txt $T/post.txt; rmdir $T
echo "removed ${#ids[@]} test items; PDFs in $OUT"; ls "$OUT"
