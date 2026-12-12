#!/usr/bin/env bash
# Mux the procedural soundtrack (audio/soundtrack.py) into a delivery encode; the video stream is copied untouched.
# Usage: audio/mux_soundtrack.sh <video.mp4> [soundtrack basename]
set -euo pipefail
V="$1"
BASE="${2:-build/audio/white_fox_soundtrack}"
[ -s "$BASE.wav" ] || python3 audio/soundtrack.py --out "$BASE"
TAG=()
if ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of csv=p=0 "$V" | grep -q hevc; then TAG=(-tag:v hvc1); fi
TMP="${V%.mp4}.av.mp4"
ffmpeg -y -v error -i "$V" -i "$BASE.wav" -map 0:v:0 -map 1:a:0 -c:v copy "${TAG[@]}" \
  -c:a aac -b:a 320k -ar 48000 -shortest -movflags +faststart "$TMP"
mv "$TMP" "$V"
ffprobe -v error -show_entries stream=codec_type,codec_name,duration -of csv=p=0 "$V"
