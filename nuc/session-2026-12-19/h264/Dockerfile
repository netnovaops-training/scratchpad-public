# 12-19 h264-convert: turns non-H.264 videos in the Jellyfin General + Private shares into H.264/AAC mp4.
FROM alpine:3.23
RUN apk add --no-cache ffmpeg python3 tini
COPY convert.py /app/convert.py
USER 1000:1000
ENTRYPOINT ["/sbin/tini", "--", "python3", "-u", "/app/convert.py"]
