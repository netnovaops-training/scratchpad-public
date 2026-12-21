#!/usr/bin/env bash
# run_languagetool.sh: the one written-down way to (re)create the languagetool container on the NUC.
#
#     bin/run_languagetool.sh          dry run: print what it would do, change nothing
#     bin/run_languagetool.sh --apply  remove and recreate the container with the settings below + home.* labels
#
# Why it exists (2026-12-18, autopilot, ticket P2-OPS-give-container-home-labels-list-services): languagetool was
# started by hand on 2026-12-07 with no compose file and no script, so nothing recorded its settings and it had no
# home.* labels. Every setting here was read from `docker inspect languagetool` on 2026-12-18 (image
# erikvl87/languagetool:latest, env Java_Xmx=2g + langtool_languageModel=/ngrams, memory 3 GiB, port
# 127.0.0.1:8085->8010, ~/languagetool-ngrams read-only at /ngrams, networks bridge + tickets-net, json-file logs
# 10m x 3). No secrets: the container has none.
# Outcome so far: written and dry-run checked only (bash -n + shellcheck); --apply NOT run yet. Run it in the same
# night window as bin/apply_home_labels.sh, then check `docker ps` shows "healthy" and the curl test in
# docs/services/languagetool.md returns 2 matches.
# Undo: the old container is gone after --apply, but it held no data (the n-grams are a bind mount); rerunning this
# script without the label lines gives the old container back exactly.
set -euo pipefail

NAME=languagetool
IMAGE=erikvl87/languagetool:latest
NGRAMS="$HOME/languagetool-ngrams"
NET=tickets-net

run_args=(
    -d --name "$NAME" --restart unless-stopped
    -p 127.0.0.1:8085:8010
    -v "$NGRAMS:/ngrams:ro"
    -e Java_Xmx=2g -e langtool_languageModel=/ngrams
    --memory 3g
    --log-driver json-file --log-opt max-size=10m --log-opt max-file=3
    --label home.route="internal (tickets container: http://languagetool:8010; NUC: http://127.0.0.1:8085)"
    --label home.backup="none (n-grams are a public download: ~/learning-src/ngrams_fetch.sh)"
    --label home.docs="docs/services/languagetool.md"
    --label home.purpose="Spelling and grammar checks for the ticket editor; text never leaves the house"
    "$IMAGE"
)

if [ "${1:-}" != "--apply" ]; then
    echo "dry run: would recreate $NAME with:"
    printf '  %q\n' docker run "${run_args[@]}"
    echo "  then: docker network connect $NET $NAME"
    [ -d "$NGRAMS" ] && echo "  n-grams folder present: $NGRAMS" || echo "  WARNING: $NGRAMS missing" >&2
    exit 0
fi

[ -d "$NGRAMS" ] || { echo "$NGRAMS missing; refusing (see docs/services/languagetool.md)" >&2; exit 1; }
docker image inspect "$IMAGE" >/dev/null   # use the image already here; never pull a new :latest by surprise
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run "${run_args[@]}" >/dev/null
docker network inspect "$NET" >/dev/null 2>&1 && docker network connect "$NET" "$NAME" 2>/dev/null || true
echo "recreated $NAME; wait for healthy: docker ps --filter name=$NAME"
