#!/bin/bash
# Re-create Pass item "Paperless token" (vault "API keys", hidden field "API Key") from the admin
# token that still exists in Paperless (checked 2026-12-09: admin user has a token, only the Pass
# item was gone). The value is never shown. Run from PowerShell:
#   & "C:\Program Files\Git\bin\bash.exe" D:/scratchpad/nuc/session-2026-12-09/afk-g/paperless-token.sh
set -euo pipefail
export PROTON_PASS_KEY_PROVIDER=fs
ssh server@100.64.0.10 'docker exec paperless-ngx python3 manage.py shell -c "from rest_framework.authtoken.models import Token; print(Token.objects.get(user__is_superuser=True).key)"' \
  | tail -n1 | tr -cd '[:alnum:]' \
  | py -3 -I -c 'import json,sys; k=sys.stdin.read(); assert len(k)==40, len(k); print(json.dumps({"title":"Paperless token","note":"Admin API token for NUC Paperless (paperless_people.py, load_all.sh). Re-created 2026-12-09 from the existing token.","sections":[{"section_name":"API","fields":[{"field_name":"API Key","field_type":"hidden","value":k}]}],"extra_fields":[]}))' \
  | pass-cli item create custom --vault-name "API keys" --from-template - > /dev/null
echo -n "created, length: "
pass-cli item view --vault-name "API keys" --item-title "Paperless token" --field "API Key" | tr -d '\r\n' | wc -c
