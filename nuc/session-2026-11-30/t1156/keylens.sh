#!/bin/sh
# keylens.sh REFS - print each variable's NAME and LENGTH from a pass:// refs file, never a value (T1156, 2026-12-01).
# Run on the NUC: ~/bin/pass run --env-file REFS -- sh keylens.sh REFS
for v in $(grep -oE '^[A-Z_]+' "$1"); do
  eval "x=\${$v:-}"
  echo "$v len=${#x}"
done
