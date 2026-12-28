#!/bin/bash
# Mom's mail headers only (no bodies) into a dataset db. Read-only IMAP (EXAMINE + BODY.PEEK). Resumes per box.
# $1 = yahoo | gmail ; gmail needs her address as $2.
src=$1
if [ "$src" = yahoo ]; then U=user5@example.com; H=imap.mail.yahoo.com; ENV='D:\mail-vault\yahoo-mom.env'; BOXES="Inbox Sent"; LAB=/state/mom.db
else U=$2; H=imap.gmail.com; ENV='D:\mail-vault\gmail-mom.env'; BOXES="[Gmail]/All_Mail"; LAB=/state/mom-gmail.db; fi
for box in $BOXES; do
  box=${box//_/ }
  for i in 1 2 3 4 5 6 7 8; do
    echo "{\"box\": \"$box\", \"try\": $i}"
    PROTON_PASS_KEY_PROVIDER=fs MV_USER=$U MSYS_NO_PATHCONV=1 pass-cli run --env-file "$ENV" -- docker run --rm --name mv-headers-mom-$src --network mv-int --read-only --memory 512m --cpus 1 --tmpfs /tmp:size=16m -e MV_USER -e MV_PASS -e MV_HOST=$H -v D:/mail-vault/state:/state -v D:/mail-vault/dataset:/dataset -v D:/mail-vault/build/mail_headers.py:/app/mail_headers.py:ro --entrypoint python3 mail-vault:1 -I /app/mail_headers.py --box "$box" --owner $U --db /state/mom-$src-headers.db --labels $LAB --jsonl /dataset/mom-$src-headers.jsonl && break
    sleep 30
  done
done
