#!/bin/sh
# run_bank_seasons.sh - 12-18: same bank layout every season (bank_paste.py), light season recolour (0.5) for spring
# and autumn, then the Milky Way skies (run_galaxy.sh body).
cd "$(dirname "$0")" || exit 1
py -3.14 bank_paste.py >> run-bank2.log 2>&1
P() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -e SEED=$S -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python paint.py "$@" >> run-bank2.log 2>&1; }
E3="95 600 135 280"; E1="360 540 310 280"; E2="720 760 230 90"
T=", the same plants in the same places, natural pond edge, eye level, realistic garden photo"
SP="early spring pond bank: blue flag irises in bud, young pickerelweed leaves, fresh green rushes, bright golden creeping jenny$T"
AU="autumn pond bank: pickerelweed and iris leaves turning gold and russet, brown seed heads, rushes, yellow creeping jenny$T"
S=611; P inpaint bank3/spring-c.png bank3/spring-1.png $E1 "$SP" 0.5; S=612; P inpaint bank3/spring-1.png bank3/spring.png $E2 "$SP" 0.5
for n in autumn-a autumn-b; do
  S=621; P inpaint bank3/$n-c.png bank3/$n-1.png $E1 "$AU" 0.5; S=622; P inpaint bank3/$n-1.png bank3/$n.png $E2 "$AU" 0.5
done
cp bank3/summer-a-c.png bank3/summer-a.png; cp bank3/summer-b-c.png bank3/summer-b.png
echo "bank3 done" >> run-bank2.log
G() { MSYS_NO_PATHCONV=1 docker run --rm --gpus all -v ai-stack_imagine_models:/imodels:ro \
  -v "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20:/g" -w /g/pond ai-stack/animate-pilot python galaxy.py "$@" >> run-galaxy.log 2>&1; }
mkdir -p galaxy
G galaxy/summer.png 501 "summer, the bright galactic core arching low over the southern sky"
G galaxy/spring.png 502 "spring, the Milky Way band low along the horizon, Cygnus rising"
G galaxy/winter.png 503 "winter, a fainter Milky Way band through Orion and Auriga, bright winter stars"
G galaxy/autumn.png 504 "autumn, the Milky Way arching high overhead through Cassiopeia"
echo "galaxy done" >> run-galaxy.log
