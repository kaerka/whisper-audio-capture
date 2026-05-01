#!/usr/bin/env bash
set -euo pipefail

source "/samba/Alex_voice/whisper-venv/bin/activate"
WHISPER_BIN="/samba/Alex_voice/whisper-venv/bin/whisper"

MODEL="${MODEL:-medium}"
TASK="${TASK:-translate}"
DEVICE="${DEVICE:-cuda}"

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <video-or-audio-file>"
  echo "Optional env vars: MODEL=medium DEVICE=cuda TASK=translate"
  exit 1
fi

VIDEO="$1"

if [[ ! -x "$WHISPER_BIN" ]]; then
  echo "ERROR: whisper not found or not executable: $WHISPER_BIN"
  exit 1
fi

if [[ ! -f "$VIDEO" ]]; then
  echo "ERROR: file not found: $VIDEO"
  exit 1
fi

base="${VIDEO%.*}"
srt="${base}.srt"

if [[ -f "$srt" ]]; then
  echo "=== Skipping, subtitles already exist: $srt ==="
  exit 0
fi

echo "=== Processing: $VIDEO ==="
echo "Model:  $MODEL"
echo "Task:   $TASK"
echo "Device: $DEVICE"
echo "Lang:   autodetect"

"$WHISPER_BIN" "$VIDEO" \
  --task "$TASK" \
  --model "$MODEL" \
  --device "$DEVICE" \
  --temperature 0 \
  --beam_size 5 \
  --condition_on_previous_text False
