#!/usr/bin/env bash
# Usage: grab.sh <url-or-file> <out_dir>   (env INTERVAL=seconds between frames, default 2)
set -euo pipefail
SRC="$1"; OUT="$2"; INTERVAL="${INTERVAL:-2}"
mkdir -p "$OUT"
if [ -f "$SRC" ]; then cp "$SRC" "$OUT/video.mp4"
else yt-dlp --no-playlist --write-info-json -o "$OUT/video.%(ext)s" --merge-output-format mp4 "$SRC"
     [ -f "$OUT/video.info.json" ] && mv "$OUT/video.info.json" "$OUT/info.json"; fi
ffmpeg -loglevel error -y -i "$OUT/video.mp4" -vf "fps=1/${INTERVAL},scale=300:-1,tile=5x2" "$OUT/sheet_%d.jpg"
ffmpeg -loglevel error -y -i "$OUT/video.mp4" -vn -ac 1 -ar 16000 "$OUT/audio.wav" || true
ls "$OUT"
