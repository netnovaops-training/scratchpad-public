#!/bin/sh
# encode_h265.sh - garden clips -> H.265 (HEVC) MP4 on the 4070 (NVENC) for preview in ai-art/garden-video (Jason 12-17).
# hvc1 tag = plays on iPhone/Safari; faststart = starts before fully downloaded. Masters (raw clips) are kept as-is.
# Also writes OUTDIR/<name>-h264.mp4 (Jason 12-17: a fallback so browsers without H.265 never show a blank
# player; the page lists H.265 first, the browser takes the first it can play).
# Usage: sh encode_h265.sh OUTDIR clip.mp4 [...]   -> OUTDIR/<name>-h265.mp4 + OUTDIR/<name>-h264.mp4
out=$1; shift; mkdir -p "$out"
for f in "$@"; do
  n=$(basename "$f" .mp4)
  ffmpeg -hide_banner -loglevel error -y -i "$f" -c:v hevc_nvenc -preset p6 -rc vbr -cq 24 -b:v 0 \
    -tag:v hvc1 -pix_fmt yuv420p -movflags +faststart -an "$out/$n-h265.mp4" && \
  ffmpeg -hide_banner -loglevel error -y -i "$f" -c:v h264_nvenc -preset p6 -rc vbr -cq 23 -b:v 0 -profile:v high \
    -pix_fmt yuv420p -movflags +faststart -an "$out/$n-h264.mp4" && \
    echo "$n: $(($(stat -c %s "$f")/1024)) KB -> h265 $(($(stat -c %s "$out/$n-h265.mp4")/1024)) KB, h264 $(($(stat -c %s "$out/$n-h264.mp4")/1024)) KB"
done
