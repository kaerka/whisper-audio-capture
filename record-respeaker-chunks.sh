#!/usr/bin/env bash
set -euo pipefail

OUTDIR="${OUTDIR:-/data/audio-capture/chunks}"
SECONDS_PER_CHUNK="${SECONDS_PER_CHUNK:-15}"
DEVICE="${DEVICE:-plughw:ArrayUAC10,0}"
CHANNEL="${CHANNEL:-0}"

mkdir -p "$OUTDIR"

echo "Recording ReSpeaker channel ${CHANNEL}"
echo "Output: $OUTDIR"
echo "Chunk length: ${SECONDS_PER_CHUNK}s"

ffmpeg \
  -hide_banner \
  -loglevel info \
  -f alsa \
  -i "$DEVICE" \
  -map_channel "0.0.${CHANNEL}" \
  -ac 1 \
  -ar 16000 \
  -f segment \
  -segment_time "$SECONDS_PER_CHUNK" \
  -reset_timestamps 1 \
  -strftime 1 \
  "$OUTDIR/respeaker_%Y%m%d_%H%M%S.wav"
