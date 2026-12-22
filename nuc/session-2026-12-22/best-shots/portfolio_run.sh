#!/usr/bin/env bash
# portfolio_run.sh (2026-12-22): PC side of the Portfolio build. Loops: pull new AI write-ups from the NUC, render
# them (portfolio_build.py render skips finished folders), upload new folders into the Jellyfin Portfolio library,
# until the NUC judge log says "end". Then one final pass and a library refresh. Log: M:/photo-convert/portfolio/run.log
set -u
NUC="server@100.64.0.10"; P=850
ROOT=M:/photo-convert/portfolio; BS=D:/scratchpad/nuc/session-2026-12-22/best-shots
log() { echo "$(date '+%F %T') $*" >> $ROOT/run.log; }
pass_once() {
  ssh -p $P $NUC 'cd ~/portfolio-work/judged && tar cf - *.json' 2>/dev/null | tar xf - -C $ROOT/judged
  py -3.14 $BS/portfolio_build.py render >> $ROOT/run.log 2>&1
  # upload only folders the NUC does not have yet
  ssh -p $P $NUC 'ls ~/jf-photo-share/Portfolio' > $ROOT/nuc-has.txt 2>/dev/null
  (cd $ROOT/out && ls | grep -vxF -f $ROOT/nuc-has.txt > $ROOT/to-send.txt || true)
  n=$(wc -l < $ROOT/to-send.txt)
  if [ "$n" -gt 0 ]; then
    (cd $ROOT/out && tar cf - -T $ROOT/to-send.txt) | ssh -p $P $NUC 'cd ~/jf-photo-share/Portfolio && tar xf -'
  fi
  log "pass: judged=$(ls $ROOT/judged | wc -l) out=$(ls $ROOT/out | wc -l) sent=$n"
}
log "start"
while :; do
  pass_once
  if ssh -p $P $NUC 'grep -q "^end " ~/portfolio-work/judge.log'; then break; fi
  sleep 600
done
pass_once
ssh -p $P $NUC 'tail -1 ~/portfolio-work/judge.log; grep -c "^fail" ~/portfolio-work/judge.log' >> $ROOT/run.log
ssh -p $P $NUC '~/bin/pass run --env-file ~/jf-sync/jf.refs -- python3 ~/jf-sync/jf_portfolio.py refresh' >> $ROOT/run.log 2>&1
log "done"
