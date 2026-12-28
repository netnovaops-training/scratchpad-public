#!/bin/bash
# Yahoo drops long IMAP sessions; the reader skips mail already in mom.db, so just reconnect (max 8 tries).
for i in 1 2 3 4 5 6 7 8; do
  echo "{\"try\": $i}"
  PROTON_PASS_KEY_PROVIDER=fs MV_USER=user5@example.com MSYS_NO_PATHCONV=1 pass-cli run --env-file 'D:\mail-vault\yahoo-mom.env' -- docker run --rm --name mv-reader-mom --network mv-int --read-only --memory 1g --cpus 2 --tmpfs /tmp:size=64m -e MV_USER -e MV_PASS -e LLM_KEY -e MV_HOST=imap.mail.yahoo.com -e MV_CLAMD=clamd:3310 -e LLM_URL=http://llm-gw:8553/v1/chat/completions -e MV_MODEL=private -v D:/mail-vault/state:/state -v "D:/ai-stack/All-Documents/Markdown/Mom career library:/out" mail-vault:1 --inbox Inbox --sent Sent --since 01-Jan-2022 --db /state/mom.db --out /out --quar /tmp/q && { echo '{"done": true}'; exit 0; }
  sleep 30
done
exit 1
