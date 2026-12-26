#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Renders the moving wallpapers (needs gcc and ffmpeg; about an hour on two cores).
# Usage: ./render.sh [scene...]     SIZE=3840x2160 ./render.sh renders in 4K
set -eo pipefail; cd "$(dirname "$0")"; S=${SIZE:-2560x1440}; N=900
OUT=../overlay/usr/share/backgrounds/paneos/live; mkdir -p "$OUT"; B=$(mktemp -d); trap 'rm -rf "$B"' EXIT
gcc -O3 -march=native -ffast-math -fopenmp scenes.c -o "$B/scenes" -lm
for s in ${@:-silk ocean aurora dunes peaks}; do
  "$B/scenes" $s ${S/x/ } $N | ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s $S -r 30 -i - \
    -vf scale=out_color_matrix=bt709:out_range=tv,format=yuv420p -c:v libx264 -preset medium -crf ${CRF:-22} -aq-mode 3 -maxrate 12M -bufsize 24M -g 90 \
    -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart "$B/$s.mp4"
  ffmpeg -v error -y -ss 4 -i "$B/$s.mp4" -frames:v 1 -vf scale=out_color_matrix=bt709 -q:v 3 "$OUT/$s.jpg"
  mv "$B/$s.mp4" "$OUT/$s.mp4"; ls -l "$OUT/$s.mp4"
done
