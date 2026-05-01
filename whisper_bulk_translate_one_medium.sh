#!/usr/bin/env bash
set -euo pipefail
#source ~/venvs/whisper/bin/activate

MODEL="medium"
LANG="Russian"
TASK="translate"
DEVICE="cuda"
VIDEO=$1

#find . -maxdepth 1 -type f \
#  \( -iname "*.mp4" -o -iname "*.mov" -o -iname "*.ogg" \) \
#  -print0 | while IFS= read -r -d '' video; do

#  base="${video%.*}"
#  srt="${base}.srt"

#  if [[ -f "$srt" ]]; then
#    echo "=== Skipping (subtitles exist): $video ==="
#    continue
#  fi

echo "=== Processing: ${VIDEO} ==="
whisper "${VIDEO}" \
    --language "$LANG" \
    --task "$TASK" \
    --model "$MODEL" \
    --device "$DEVICE"

