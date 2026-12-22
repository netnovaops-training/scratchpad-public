#!/bin/bash
# leads-mom.sh (12-22): Mom's job alerts from Yahoo + Gmail (last 4 days), read in the sandbox -> leads-mom.json on the NUC. Counts only on screen.
cd /d/mail-vault; export PROTON_PASS_KEY_PROVIDER=fs MSYS_NO_PATHCONV=1
one(){ MV_USER=$1 pass-cli run --env-file "$2" -- docker run --rm --name mv-leads-$5 --network mv-int --read-only --memory 512m --tmpfs /tmp:size=16m -e MV_USER -e MV_PASS -e MV_HOST=$3 -e "BOX=$4" -v D:/mail-vault/build/leads.py:/app/leads.py:ro --entrypoint python3 mail-vault:1 -I /app/leads.py 4 > state/leads-$5.json; }
one user5@example.com 'D:\mail-vault\yahoo-mom.env' imap.mail.yahoo.com Inbox yahoo; one user22@example.com 'D:\mail-vault\gmail-mom.env' imap.gmail.com "[Gmail]/All Mail" gmail
unset MSYS_NO_PATHCONV
scp -q -P 850 state/leads-yahoo.json state/leads-gmail.json dataset/mom-yahoo-headers.db dataset/mom-gmail-headers.db server@100.64.0.10:career-kb-tools/mom-in/ && ssh -p 850 server@100.64.0.10 'cd ~/career-kb-tools && python3 leads_rank.py mom mom-in/leads-yahoo.json mom-in/leads-gmail.json mom-in/mom-yahoo-headers.db mom-in/mom-gmail-headers.db'
