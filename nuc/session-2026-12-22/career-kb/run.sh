#!/bin/bash
# run.sh SCRIPT [args]: run one builder with the gateway key from Pass in its environment only.
cd "$(dirname "$0")" && PROTON_PASS_KEY_PROVIDER=fs PYTHONIOENCODING=utf-8 pass-cli run --env-file 'D:\scratchpad\nuc\session-2026-12-21\resume-maker\rm.env' -- py -3 "$@"
