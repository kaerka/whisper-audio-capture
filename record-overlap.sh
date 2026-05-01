#!/usr/bin/env bash
set -euo pipefail

OUTDIR="${OUTDIR:-/data/audio-capture/chunks}"
DEVICE="${DEVICE:-plughw:ArrayUAC10,0}"
CHANNEL="${CHANNEL:-0}"

CHUNK_SECONDS="${CHUNK_SECONDS:-15}"
STEP_SECONDS="${STEP_SECONDS:-13}"

mkdir -p "$OUTDIR"

echo "Recording overlapping chunks"
echo "Chunk: ${CHUNK_SECONDS}s"
echo "Step:  ${STEP_SECONDS}s"
echo "Dir:   $OUTDIR"

while true; do
  ts="$(date +%Y%m%d_%H%M%S)"
  outfile="${OUTDIR}/respeaker_${ts}.wav"

  ffmpeg -hide_banner -loglevel error \
    -f alsa -i "$DEVICE" \
    -map_channel "0.0.${CHANNEL}" \
    -ac 1 -ar 16000 \
    -t "$CHUNK_SECONDS" \
    "$outfile" &

  sleep "$STEP_SECONDS"
done
