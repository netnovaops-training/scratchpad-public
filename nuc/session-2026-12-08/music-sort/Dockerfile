# music-sort (2026-12-08): beets + MusicBrainz for the one-time NAS music sort (ticket P2-BAK-music-sort-nas-library-once-one).
FROM python:3.13-slim
# ffmpeg: beets calls ffprobe for files with odd extensions (run 1 crashed on Mom's Sam Cooke folder, 12-08)
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "beets[fetchart,embedart]==2.*" requests pillow \
 && useradd -u 1000 -m sorter
USER sorter
ENV BEETSDIR=/config
WORKDIR /config
ENTRYPOINT ["beet"]
