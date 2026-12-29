#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Renders the moving wallpapers (needs gcc and ffmpeg; several hours on two cores, so GitHub does it in parts: .github/workflows/wallpapers.yml)
# Usage: ./render.sh [scene...]       SECONDS_LONG=150 is one slow loop; SIZE=3840x2160 renders in 4K
#        ./render.sh part <scene> <n> <of>   one part; ./render.sh join <scene>   parts to a finished video
set -eo pipefail; cd "$(dirname "$0")"; S=${SIZE:-2560x1440}; N=$((${SECONDS_LONG:-150} * 30))
OUT=../overlay/usr/share/backgrounds/paneos/live; P=parts; mkdir -p "$OUT" $P
part(){ # scene n of
  local a=$((N * $2 / $3)) b=$((N * ($2 + 1) / $3)) B; B=$(mktemp); gcc -O3 -march=native -ffast-math -fopenmp scenes.c -o "$B" -lm
  "$B" $1 ${S/x/ } $N $a $b | ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s $S -r 30 -i - \
    -vf scale=out_color_matrix=bt709:out_range=tv,format=yuv420p -c:v libx264 -preset slow -crf ${CRF:-23} -aq-mode 3 -maxrate 4M -bufsize 12M -g 150 \
    -color_primaries bt709 -color_trc bt709 -colorspace bt709 $P/$1-$(printf %02d $2).mp4; rm -f "$B"; }
join(){ (cd $P; printf "file '%s'\n" $1-*.mp4 > $1.txt; ffmpeg -v error -y -f concat -i $1.txt -c copy -movflags +faststart $1.mp4)
  ffmpeg -v error -y -ss 4 -i $P/$1.mp4 -frames:v 1 -vf scale=out_color_matrix=bt709 -q:v 3 "$OUT/$1.jpg"; mv $P/$1.mp4 "$OUT/$1.mp4"; ls -l "$OUT/$1.mp4"; }
case $1 in part) part $2 $3 $4;; join) join $2;; *) [ $# -gt 0 ] || set -- silk ocean aurora dunes peaks; for s in "$@"; do part $s 0 1; join $s; rm $P/$s-*; done;; esac
