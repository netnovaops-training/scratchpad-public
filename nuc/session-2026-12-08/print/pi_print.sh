#!/bin/sh
# pi_print.sh VERSION < ticket-data.js > ticket.pdf   (on the Pi, 2026-12-08; installed by the NUC's print_pdf.py)
# Hands ~/print-assets/VERSION/* (the Tickets app print page, scripts, card art) + the ticket's data to Gotenberg-print
# (127.0.0.1:3006, Chromium) and writes the PDF to stdout. Letter size comes from the page's CSS (@page);
# Gotenberg waits until print.js sets window.status = "ready". Exit 3 + "NO-ASSETS" = send the assets first.
set -eu
V="${1:-}"
case "$V" in ""|*[!0-9a-f]*) echo "bad version" >&2; exit 2 ;; esac
A="$HOME/print-assets/$V"
[ -d "$A" ] || { echo "NO-ASSETS" >&2; exit 3; }
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
head -c 30000000 > "$T/ticket-data.js"
set --
for f in "$A"/*; do
  case "$f" in *.sh) continue ;; esac
  set -- "$@" -F "files=@$f"
done
curl -sS --fail --max-time 200 -X POST http://127.0.0.1:3006/forms/chromium/convert/html "$@" \
  -F "files=@$T/ticket-data.js" -F printBackground=true -F preferCssPageSize=true -F emulatedMediaType=screen \
  -F "waitForExpression=window.status === 'ready'" -F waitDelay=1s
