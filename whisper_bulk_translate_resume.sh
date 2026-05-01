#!/usr/bin/env bash
set -euo pipefail

MODEL="large"
LANG="Russian"
TASK="translate"
DEVICE="cuda"

for video in *2024*.ogg; do
  [ -e "$video" ] || continue

  base="${video%.*}"
  srt="${base}.srt"

  if [[ -f "$srt" ]]; then
    echo "=== Skipping (subtitles exist): $video ==="
    continue
  fi

  echo "=== Transcribing with subtitles: $video ==="
  whisper "$video" \
    --language "$LANG" \
    --task "$TASK" \
    --model "$MODEL" \
    --device "$DEVICE"
done
