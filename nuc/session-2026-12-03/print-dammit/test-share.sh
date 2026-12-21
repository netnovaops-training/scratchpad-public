#!/usr/bin/env bash
# test-share.sh (2026-12-03): end-to-end "share" test for Print Dammit, run on the NUC.
# Sends what an Android Share would send (a photo, a Word file, a text message, a web link) the same way the page
# does after the service worker hands it over, waits for the PDF maker, prints the result, then removes the tests.
# It talks to pat directly as the NUC (the only address pat trusts), as Jason. Prints nothing secret.
# Never sends to the printer.   Usage: bash test-share.sh
set -uo pipefail
B=http://100.64.0.16:8790
A=(-H "X-Auth-Email: user1@example.com" -H "X-Requested-With: printdammit")
T=$(mktemp -d /tmp/pdtest.XXXX)
ids=()
add() { id=$(sed -n 's/.*"id": "\([a-f0-9]*\)".*/\1/p' <<<"$1"); [ -n "$id" ] && ids+=("$id"); echo "  $2: ${1:0:70}"; }

echo "1. App answers and is installable/shareable"
curl -s "${A[@]}" $B/manifest.webmanifest | grep -q share_target && echo "  manifest has share_target: yes" || echo "  manifest share_target: MISSING"
curl -s "${A[@]}" $B/sw.js | grep -q "/share" && echo "  service worker catches shares: yes" || echo "  service worker: MISSING"

echo "2. Shared photo, Word file, text message, web link"
python3 - "$T" <<'PY'
import sys, zipfile, base64
t = sys.argv[1]
open(f"{t}/photo.png", "wb").write(base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="))
z = zipfile.ZipFile(f"{t}/resume.docx", "w")
z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
z.writestr("_rels/.rels", '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
z.writestr("word/document.xml", '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Share test resume</w:t></w:r></w:p></w:body></w:document>')
z.close()
PY
add "$(curl -s -X PUT "${A[@]}" -H "X-Filename: photo.png" --data-binary @$T/photo.png $B/api/upload)" photo
add "$(curl -s -X PUT "${A[@]}" -H "X-Filename: resume.docx" --data-binary @$T/resume.docx $B/api/upload)" word
add "$(curl -s -X POST "${A[@]}" -H "Content-Type: application/json" -d '{"title":"Share test text","text":"Doctor Thursday 2:30.\n\nBring ID."}' $B/api/text)" text
add "$(curl -s -X POST "${A[@]}" -H "Content-Type: application/json" -d '{"text":"https://example.com/"}' $B/api/text)" link

echo "3. Things that must be refused"
echo "  home-network link: $(curl -s -X POST "${A[@]}" -H 'Content-Type: application/json' -d '{"url":"http://192.168.1.1/"}' $B/api/text)"
echo "  program file:      $(curl -s -X PUT "${A[@]}" -H 'X-Filename: x.exe' --data-binary MZxx $B/api/upload)"
echo "  stranger:          HTTP $(curl -s -o /dev/null -w %{http_code} -H 'X-Auth-Email: someone@x.com' $B/api/state)"

echo "4. Waiting for the PDF maker (up to 90 s)"
for i in $(seq 1 30); do
  sleep 3
  left=$(curl -s "${A[@]}" $B/api/state | grep -o '"status": "converting"' | wc -l)
  [ "$left" -eq 0 ] && break
done
curl -s "${A[@]}" $B/api/state | python3 -c '
import json, sys
want = set(sys.argv[1:])
for i in json.load(sys.stdin)["queue"]:
    if i["id"] in want:
        print("  %-18s %-10s pages=%s %s" % (i["name"], i["status"], i["pages"], i.get("error", "")))' "${ids[@]}"

echo "5. Cleaning up the test items"
for id in "${ids[@]}"; do
  curl -s -o /dev/null -X POST "${A[@]}" -H "Content-Type: application/json" -d "{\"id\":\"$id\"}" $B/api/delete
done
rm -f "$T/photo.png" "$T/resume.docx"; rmdir "$T"
echo "  removed ${#ids[@]}"
