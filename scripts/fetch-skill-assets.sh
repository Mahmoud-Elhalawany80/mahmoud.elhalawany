#!/usr/bin/env bash
# Download the large asset folders left out of the repo for two skills.
# Usage: scripts/fetch-skill-assets.sh [stickman] [shotcraft]   (no args = both)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; SK="$ROOT/.claude/skills"; TMP="$(mktemp -d)"
want() { [ $# -eq 0 ] && return 0; }
fetch() { # repo subdir dest
  git clone --depth 1 --filter=blob:none --sparse "https://github.com/$1" "$TMP/$(basename "$1")"
  git -C "$TMP/$(basename "$1")" sparse-checkout set "$2"
  mkdir -p "$3"; cp -r "$TMP/$(basename "$1")/$2/." "$3/"
}
targets=("$@"); [ ${#targets[@]} -eq 0 ] && targets=(stickman shotcraft)
for t in "${targets[@]}"; do case "$t" in
  stickman)  fetch doorlessai/stickman-video-director skills/directing-stickman-videos/assets "$SK/directing-stickman-videos/assets" ;;
  shotcraft) fetch Vincentwei1021/video-shotcraft assets/audio "$SK/video-shotcraft/assets/audio" ;;
  *) echo "unknown: $t" >&2; exit 1 ;;
esac; done
rm -rf "$TMP"; echo done
