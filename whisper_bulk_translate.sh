#!/usr/bin/env bash
set -euo pipefail

MODEL="large"
LANG="Russian"
TASK="translate"
DEVICE="cuda"

for video in video_2025-*.mp4; do
  [ -e "$video" ] || continue

  echo "=== Processing: $video ==="
  whisper "$video" \
    --language "$LANG" \
    --task "$TASK" \
    --model "$MODEL" \
    --device "$DEVICE"
done
