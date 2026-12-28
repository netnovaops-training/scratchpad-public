#!/bin/bash
# Every 4 h (Jason 12-22): new mail only -> notes -> appointments on Print Dammit. PC scheduled task "mail-vault refresh".
# 1 Mom Yahoo + Mom Gmail readers (sandbox, read-only IMAP; state db skips mail already seen)
# 2 Jason's Gmail notes pulled from the NUC (its own cron reads Gmail)
# 3 Defender scan of the note folders (notes are plain .md; attachments never leave the sandbox)
# 4 appointments rebuilt (home GPU) and copied to pat; Mom's notes copied to pat USB papers/mom-career
# Lock: one run at a time. Log: D:\mail-vault\refresh.log (counts only, never mail text or secrets).
LOCK=/d/mail-vault/.refresh.lock
# 12-24: a run killed by a reboot left the lock and every run after it was skipped for 2 days. Older than 6 h = stale.
[ -d "$LOCK" ] && [ -n "$(find "$LOCK" -maxdepth 0 -mmin +360)" ] && { echo "$(date '+%F %T') stale lock removed"; rmdir "$LOCK"; }
mkdir "$LOCK" 2>/dev/null || { echo "$(date '+%F %T') busy, skipped"; exit 0; }
trap 'rmdir "$LOCK"' EXIT
export PROTON_PASS_KEY_PROVIDER=fs MSYS_NO_PATHCONV=1
LIB='/d/ai-stack/All-Documents/Markdown'
CF=/d/scratchpad/nuc/session-2026-12-21/cal-feed
echo "$(date '+%F %T') start"
if docker ps --format '{{.Names}}' | grep -q '^mv-reader-'; then
  echo "reader already running, readers skipped this time"
else
  bash /d/mail-vault/run-yahoo-mom.sh >> /d/mail-vault/yahoo-mom.log 2>&1; echo "yahoo rc=$?"
  bash /d/mail-vault/run-gmail-mom.sh user22@example.com >> /d/mail-vault/gmail-mom.log 2>&1; echo "mom gmail rc=$?"
fi
scp -q -P 850 'server@100.64.0.10:mail-vault/out/jason/*.md' "$LIB/Jason career library/" && echo "jason notes: $(ls "$LIB/Jason career library" | wc -l)"
"/c/Program Files/Windows Defender/MpCmdRun.exe" -Scan -ScanType 3 -File "D:\\ai-stack\\All-Documents\\Markdown\\Mom career library" -DisableRemediation | tail -1
"/c/Program Files/Windows Defender/MpCmdRun.exe" -Scan -ScanType 3 -File "D:\\ai-stack\\All-Documents\\Markdown\\Jason career library" -DisableRemediation | tail -1
cd "$CF" && LLM_URL=http://100.64.0.10:8553/v1/chat/completions pass-cli run --env-file ../resume-maker/rm.env -- \
  C:/Users/USER/.venvs/cardart/Scripts/python.exe cal_build.py 2>>"$CF/build-errors.log" && \
  scp -q out/mom.json out/jason.json out/mom.ics out/jason.ics pat:print-files/cal/ && echo "appointments copied to pat"
ssh pat 'mkdir -p /mnt/pat-usb/papers/mom-career' && scp -q "$LIB/Mom career library/"*.md pat:/mnt/pat-usb/papers/mom-career/ && echo "mom notes on pat: $(ssh pat 'ls /mnt/pat-usb/papers/mom-career | wc -l')"
echo "$(date '+%F %T') done"
