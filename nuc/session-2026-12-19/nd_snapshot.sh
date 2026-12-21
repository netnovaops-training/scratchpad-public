#!/bin/sh
# nd_snapshot.sh (2026-12-19): consistent read-only copy of the Pi's Navidrome DB onto the NUC (sqlite backup API).
# Run on the PC: sh nd_snapshot.sh   -> NUC ~/music-fix-1219/navidrome.db
ssh -p 850 jason@100.64.0.11 'docker run --rm -v alex_navidrome_data:/data:ro -v /tmp:/out python:3.13-slim python3 -c "
import sqlite3; s=sqlite3.connect(\"file:/data/navidrome.db?mode=ro\",uri=True); d=sqlite3.connect(\"/out/nd-snap.db\"); s.backup(d); d.close()" >/dev/null 2>&1'
ssh -p 850 jason@100.64.0.11 'cat /tmp/nd-snap.db' | ssh server@100.64.0.10 'cat > ~/music-fix-1219/navidrome.db'
ssh -p 850 jason@100.64.0.11 'docker run --rm -v /tmp:/out alpine rm -f /out/nd-snap.db'
