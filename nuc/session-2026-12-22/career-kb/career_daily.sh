#!/bin/bash
# career_daily.sh STEP (NUC cron, 12-22). One lock, so steps never overlap. Log: ~/career-kb-tools/daily.log
#   hunt  : pull free job feeds, recount the market, make packs (no AI and no PC needed)
#   email : 9 PM Las Vegas (midnight here): the day's packs to Jason, and Mom's to both. Never applies to anything.
#   drive : one-way copy of JASON's files only to Google Drive. Refuses if anything of Mom's is in the folder.
set -uo pipefail
cd "$HOME/career-kb-tools"; exec 9>/tmp/career-daily.lock; flock -w 5400 9 || exit 1
pub(){ bash kb_publish.sh career-kb "$1"; [ -n "$(ls "$HOME/career-kb-mom/jobs" 2>/dev/null)" ] && bash kb_publish.sh career-kb-mom "$1"; true; }
echo "== $(date '+%F %T') $1"
case "$1" in
 hunt) python3 history.py; python3 interview.py || echo "practice set not rebuilt; yesterday's stays"; python3 jobs_pull.py "$HOME/career-kb"; python3 trends.py "$HOME/career-kb"   # Jason makes his own papers from the job page (12-22), so none are made ahead
   if [ -f library-mom.json ]; then KB_WHO=mom python3 trends.py "$HOME/career-kb-mom"; KB_WHO=mom python3 packs.py make --who mom --max 3; fi
   python3 trends.py "$HOME/career-kb"; pub "Daily jobs, market and packs"; python3 company_check.py --all || true; python3 pd_jobs_sync.py ;;   # what workers say, before he applies
 email) python3 packs.py email || { sleep 900; python3 packs.py email; } || { sleep 1800; python3 packs.py email; }; pub "Packs emailed" ;;
 drive) if find "$HOME/career-kb" -path '*/.git' -prune -o -type f -print0 | xargs -0 grep -liE 'davetta|mom' | grep -v '/jobs/' | grep -q .; then echo "STOP: something of Mom's is in Jason's folder" | tee -a "$HOME/career.alert"; exit 1; fi
   "$HOME/bin/rclone" sync "$HOME/career-kb" gdrive:Career-KB --exclude '.git/**' --exclude 'evidence/**' --max-delete 40 --drive-use-trash --stats-one-line -v 2>&1 | tail -2; [ "${PIPESTATUS[0]}" = 0 ] || echo "Career files were not copied to Google Drive. Log: ~/career-kb-tools/daily.log" >> "$HOME/career.alert" ;;
 sync) python3 packs.py practice; [ -f library-mom.json ] && KB_WHO=mom python3 packs.py practice --who mom   # laptop model, 2 per run
   python3 pd_jobs_sync.py; pub "Job status from the page" ;;
esac
