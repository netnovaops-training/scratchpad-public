#!/usr/bin/env bash
# 2026-12-09 (Jason: "use suggestions"): phone skies for the picked seed per theme. GPU: Ollama stopped first, started after.
cd "$(dirname "$0")" || exit 1
PY=C:/Users/USER/.venvs/cardart/Scripts/python.exe
# 12-09 afk: restart Ollama however this ends (a dead run left it stopped for hours: the private AI tiers
# on the NUC gateway failed 129 times in 24h with "ollama ... Name or service not known").
trap 'docker start ollama >/dev/null' EXIT
docker stop ollama
for pick in deep-space:11 horizon:11 aurora:11 beach:11 sky:11 carnival:11 grove:41 garden:37 vacation:41 travel:23; do
  "$PY" gen_theme_bg.py phone "${pick%%:*}" "${pick##*:}" || echo "FAILED $pick"
done
echo "phone skies done"
