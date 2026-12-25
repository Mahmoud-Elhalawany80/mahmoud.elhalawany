#!/usr/bin/env bash
# Local AI helpers for video work (free, run on your machine, no API keys).
#   faster-whisper : transcription / word timings for Arabic captions (faster Whisper)
#   ultralytics    : YOLO object/person detection + tracking (auto-reframe 16:9 -> 9:16)
#   silero-vad     : speech detection, for cutting silences
#   piper-tts      : offline TTS, scratch voice only (Arabic voice: ar_JO kareem)
# Usage: scripts/setup-ml-tools.sh [--piper-arabic]
set -euo pipefail
python3 -m pip install -U "earshot @ git+https://github.com/Leonxlnx/earshot"
python3 -m pip install -U faster-whisper ultralytics silero-vad onnxruntime piper-tts
if [ "${1:-}" = "--piper-arabic" ]; then
  d="${PIPER_VOICES:-$HOME/.local/share/piper}"; mkdir -p "$d"
  for f in ar_JO-kareem-medium.onnx ar_JO-kareem-medium.onnx.json; do
    curl -fL -o "$d/$f" "https://huggingface.co/rhasspy/piper-voices/resolve/main/ar/ar_JO/kareem/medium/$f"
  done
  echo "Arabic voice in $d"
fi
cat <<'TIPS'
Notes:
- silero-vad: load_silero_vad(onnx=True) and pass a float32 16 kHz tensor decoded with ffmpeg
  (its read_audio needs torchaudio/torchcodec).
- YOLO weights (yolo11n.pt) download on first use.
TIPS
