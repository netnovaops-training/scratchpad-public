#!/bin/sh
# 12-20: Jason's Epidemic Sound drops -> relax nature sounds. Stereo Opus 48 kbps (qcmp.py decides 64k), a fixed gain
# to the loudness of the current sounds (measured with ebur128) and a limiter at -1.5 dB (bee_hum -2.3: its two sides add up). Lake scene only: no trucks,
# planes, beach, passing cars; Nebraska pond left out (its name says mic handling noise).
# Usage (NUC): sh convert_new_sounds.sh <bitrate> [name ...]   (no names = all)
B=${1:-48k}; shift
SRC=/mnt/vault/media/screensaver/sound-effects; OUT=/tmp/new-sounds; mkdir -p $OUT
# name | source (without "ES_" and " - Epidemic Sound.mp3") | measured LUFS | target LUFS
cat > $OUT/map.txt <<'MAP'
dawn_chorus|Ambience, Rural, Early Morning, Dawn Chorus, Spring, Songbirds|-29.3|-19
dawn_chorus_wind|Ambience, Rural, Morning, Dawn Chorus, Spring, Songbirds, Light Wind|-33.0|-19
dawn_birdsong|Ambience, Birdsong, Singing Birds, Dawn|-29.1|-19
countryside_summer|Ambience, Rural, Countryside, Crickets, Insects, Birds, Summer|-29.9|-19
park_birds|Ambience, Rural, Spring Day, Italy, Nature Park, Birds, High Activity 01|-28.8|-20
river_calm|Ambience, Rural, Mountain, Quiet, Distant River, Light Wind, Calm|-36.8|-17
night_crickets_wind|Ambience, Rural, Crickets, Light Wind, Distant Birds, Night, Countryside|-36.6|-14
night_insects|Ambience, Insect, Countryside, Crickets, Insects, Summer, Night|-34.0|-14
night_owl|Ambience, Insect, Insects, Owl, Night 02|-30.0|-19
bee_hum|Animals, Insect, Bee Humming|-28.3|-22.3
bee_flyby|Animals, Insect, Bee, Fly By Close|-16.1|-18
MAP
while IFS='|' read -r n src m t; do
  [ $# -gt 0 ] && ! echo " $* " | grep -q " $n " && continue
  g=$(echo "$t - ($m)" | bc)
  if [ "$n" = bee_hum ]; then   # mono: right side = the same clip from its middle, so the hum is wide, not centred
    F="[0:a]volume=${g}dB,alimiter=limit=0.84:level=false,asplit[l][x];[x]asplit[x1][x2];[x1]atrim=0:5.7,asetpts=PTS-STARTPTS[p1];[x2]atrim=5.7,asetpts=PTS-STARTPTS[p2];[p2][p1]concat=n=2:v=0:a=1[r];[l][r]join=inputs=2:channel_layout=stereo[o]"
  else F="[0:a]volume=${g}dB,alimiter=limit=0.84:level=false[o]"; fi
  docker run --rm -v "$SRC":/in:ro -v $OUT:/out --entrypoint ffmpeg linuxserver/ffmpeg -v error -y -i "/in/ES_$src - Epidemic Sound.mp3" \
    -filter_complex "$F" -map "[o]" -ac 2 -ar 48000 -map_metadata -1 -c:a libopus -b:a $B -vbr on -compression_level 10 -application audio /out/$n.opus \
    && echo "$n +${g} dB $B"
done < $OUT/map.txt
