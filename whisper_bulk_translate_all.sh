#!/usr/bin/env bash
set -euo pipefail

MODEL="large"
LANG="Russian"
TASK="translate"
DEVICE="cuda"

find . -maxdepth 1 -type f \
  \( -iname "*.mp4" -o -iname "*.mov" -o -iname "*.ogg" \) \
  -print0 | while IFS= read -r -d '' video; do

  base="${video%.*}"
  srt="${base}.srt"

  if [[ -f "$srt" ]]; then
    echo "=== Skipping (subtitles exist): $video ==="
    continue
  fi

  echo "=== Processing: $video ==="
  whisper "$video" \
    --language "$LANG" \
    --task "$TASK" \
    --model "$MODEL" \
    --device "$DEVICE"
done

