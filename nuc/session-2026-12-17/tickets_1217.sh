#!/bin/bash
# 12-17 end of day: tickets for unfinished work (both chats) + DONE-LOG lines. Run on the NUC.
T=~/nuc-homelab/bin/tickets.py
$T new P2 API "Novashare: skip duplicates before upload (quick fingerprint) and offer Share with someone after upload" --effort M \
 --files "intake/app.py intake/atomic_ui.py intake/resumable.py" \
 --issue "The server only spots a duplicate after the whole upload, and only in the same folder (app.py place). Big videos are re-uploaded for nothing." \
 --plan "Design approved 12-17 (backend-design:design + audit in session notes): fingerprint table (size + sha256 of first/middle/last 1 MB; full sha256 for files up to 64 MB), lookup endpoint before /up/start, place() records every filed/duplicate file, backfill newest first. Over 64 MB and sample match: ask, default Skip after 10 s. Name shown only to people who can read that library; rate-limited. /healthz counts dupes caught + bytes saved. Then after All filed: Share with someone? (relay picker) with Jason's help video + PDF (he uploads them)." \
 --accept "Re-sharing a file already in any library skips the upload in seconds; browser test passes; healthz shows the counters."
$T new P2 UI "Garden backgrounds v2: pick the straight-lens plates, add a Rockies region, Alaska scenes for everyone, beds as add-ons" --effort M \
 --files "D:/scratchpad/nuc/session-2026-12-17/garden-art (plates2/, addons/, redo5/), garden-theme/build_assets.py, wall/garden.js" \
 --issue "Live scenes look like a doorbell camera (wide low-angle prompt) and baked-in beds look sloppy. Test plates 12-17 proved a 50 mm eye-level prompt fixes it." \
 --plan "322 jobs queued 12-17 (7 places x 4 seasons x 5 times x 2 seeds + 21 add-ons x 2). Pick best seed per scene; beds drawn as add-on sprites per region; garden.js: new rockies region (Denver/Boise/Edmonton/Shiprock), south = Phoenix desert only; Alaska scenes rotate in for everyone (not a region); cut redo5 (108) into the library; rebuild + preview before live." \
 --accept "Jason approves a preview of each region; live swap with rollback."
$T new P2 UI "Garden theme: the scene fills the whole page and the cards scroll over it" --effort S \
 --files "wall/themes/garden.css wall/garden.js" \
 --plan "Jason 12-17 picked: fixed full-screen scene, frosted cards slide over it (cheap on phones). Preview page first, then live." \
 --accept "Phone + desktop screenshots approved by Jason."
$T new P3 UI "Garden British set for Casey (built, switched off until her access is back)" --effort S \
 --plan "British plates + brit-* add-ons (phone box, post box, tea set, robin, wellies, bunting, hedgehog, corgi, topiary...) drawn in the 12-17 batch. Add a per-account flag; Jason turns it on when Casey is ready."
$T new P2 UI "Garden weather animations on a preview page (Open-Meteo)" --effort M \
 --plan "Use /impeccable after the drawings. Jason's spec 12-17: leaves green spring/summer, brown/orange/yellow autumn; snow swirls circle-to-straight with the wind, over 10 mph; rain falls with the wind; ice = sheets; fog = grey drifting with the wind; thunder random when forecast; hail = small blue balls, fast, bouncing; shooting stars on suitable nights. Transform/opacity only, pause when hidden, reduced-motion = still. Jason approves the preview before anyone gets it." \
 --accept "Preview page approved by Jason; then live for everyone."
$T new P3 UI "Garden theme: lean-build review for speed and image weight" --effort S --plan "Run /caveman:lean-build on garden.js/css + the 29 MB garden/ assets once v2 backgrounds are in."
$T new P2 OPS "PC: something sends gemma4:12b chats through litellm every 2 min and all time out; ollama stopped 12-17" --effort S \
 --issue "12-17 ~05:00: ~22 chats/hour to ollama_chat/gemma4:12b via PC litellm (in via caddy 172.18.0.18), each 500 after 10 min. Gemma (8.1 GB) + imagine (9 GB) on the 12 GB card starved both. Jason: stop ollama for now (docker stop ollama)." \
 --plan "Find the caller (litellm spend logs / key alias; Caddy does not log these POSTs); move it off gemma or to a time with no drawing; then docker start ollama." \
 --accept "Caller named and fixed; ollama back up; no 10-minute timeouts in litellm log."
$T new P2 SEC "ai-stack web/public/Audio-Files (198 MB) is served to anyone" --effort S \
 --issue "PC caddy mounts web/public/Audio-Files/peewee/* under /srv/public; web/public is public." \
 --plan "Ask Jason which files must stay public; move the rest behind a gated block (gated Caddy block first, files after)."
$T new P2 SEC "Test a real Robin Lee Jellyfin sign-in (SSO username claim)" --effort S \
 --issue "12-17 video access work: Robin Lee has General+Private+Recordings+Live, but a real SSO sign-in was not tried." \
 --accept "Robin Lee (or a test account with the same groups) signs in and sees exactly those libraries."
$T new P3 DOC "Sprout Pals 0.17: add the release to the change-log Google Doc" --effort S \
 --plan "release-sprout-pals skill last step; 0.17 = old-age pal stuck fix (PetEngine.recordEnd) + deps + KMP layout."
cd ~/nuc-homelab && cat >> DONE-LOG.md <<'LOG'
- 2026-12-17 Novashare share queue fixed (Jason: wrong item + count grows): the share just made goes first; Remove on waiting shares, Stop and remove on the one sending, Done hidden while sending. Browser test 12/12 on a throwaway copy; intake commit d433214; rollback image nuc-homelab-intake:before-queue-1217.
- 2026-12-17 /home: Horizon, Aurora, Grove themes retired from the picker (saved or server choice -> Deep Space). Backup wall/home.js.before-3themes-1217.
- 2026-12-17 Garden art: 151 checked cut-outs (white things re-cut with rembg BiRefNet), sheet 2 at /reports/garden-sheet-2-2026-12-17; straight-lens test plates fix the fisheye; draw_batch skips timeouts instead of dying.
- 2026-12-17 PC: ollama stopped at Jason's request (gemma + imagine did not fit the 12 GB card); imagine restarted, 11 s a picture. Undo: docker start ollama.
LOG
grep -c "2026-12-17" DONE-LOG.md
