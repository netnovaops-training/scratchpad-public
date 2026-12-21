#!/bin/sh
# 12-18 workflow fix: run one GPU job in the imagine container while the scene-library batch is paused, and ALWAYS
# restart the batch afterwards (by hand it once stayed dead ~1 h: a non-detached "&" restart died with its exec shell).
# The batch skips finished files, so stopping it mid-item only loses that one render.
# env is exported (a bare VAR=x prefix only reached the first command of "cd X && python Y"; bit 12-18).
# Usage (Git Bash on the PC): sh gpu_run.sh 'cd /models/plate && python plate_inpaint.py ...'
export MSYS_NO_PATHCONV=1
docker exec imagine sh -c 'P=$(ps -eo pid,stat,args | awk "\$2 !~ /Z/ && \$3==\"python\" && \$4==\"layer_lib.py\" {print \$1}"); [ -n "$P" ] && kill $P; true'
sleep 4
restart() { docker exec -d imagine sh -c 'cd /models/layer && HF_HUB_OFFLINE=0 PYTHONPATH=/models/pylib:/models/layerdiffuse:/models/layer nohup python layer_lib.py > /models/layer/full.log 2>&1'
  sleep 8; docker exec imagine sh -c 'ps -eo args | grep -q "^python layer_lib" && echo "batch: running" || echo "batch: NOT RUNNING"'; }
trap restart EXIT
docker exec imagine sh -c "export HF_HUB_OFFLINE=0 PYTHONPATH=/models/pylib:/models/layerdiffuse:/models/layer; $1" 2>&1 | grep -v "it/s\]"
