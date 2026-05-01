#!/usr/bin/env bash
set -euo pipefail

source "/samba/Alex_voice/whisper-venv/bin/activate"
WHISPER_BIN="/samba/Alex_voice/whisper-venv/bin/whisper"

CHUNK_DIR="${1:-/samba/Alex_voice/live_chunks}"
OUT_DIR="${OUT_DIR:-/samba/Alex_voice/live_translated}"
MODEL="${MODEL:-medium}"
TASK="${TASK:-translate}"
DEVICE="${DEVICE:-cuda}"
LANGUAGE="${LANGUAGE:-Russian}"

mkdir -p "$OUT_DIR"

if [[ ! -x "$WHISPER_BIN" ]]; then
  echo "ERROR: whisper not found: $WHISPER_BIN"
  exit 1
fi

if [[ ! -d "$CHUNK_DIR" ]]; then
  echo "ERROR: chunk dir not found: $CHUNK_DIR"
  exit 1
fi

echo "Watching chunk dir: $CHUNK_DIR"
echo "Output dir:         $OUT_DIR"
echo "Model:              $MODEL"
echo "Language:           $LANGUAGE"
echo

while true; do
  mapfile -d '' files < <(
    find "$CHUNK_DIR" -maxdepth 1 -type f \( -name '*.wav' -o -name '*.mp3' \) -print0 | sort -z
  )

  for media in "${files[@]}"; do
    base="$(basename "$media")"
    base="${base%.*}"
    done_file="$OUT_DIR/${base}.done"
    txt_file="$OUT_DIR/${base}.txt"
    srt_file="$OUT_DIR/${base}.srt"

    [[ -f "$done_file" ]] && continue

    # Avoid processing a file that rsync/ffmpeg may still be writing.
    size1="$(stat -c '%s' "$media")"
    sleep 1
    size2="$(stat -c '%s' "$media")"

    if [[ "$size1" != "$size2" ]]; then
      echo "Skipping still-growing file: $media"
      continue
    fi

    echo "=== Processing: $media ==="

    tmpdir="$(mktemp -d)"
    cp "$media" "$tmpdir/"

    "$WHISPER_BIN" "$tmpdir/$(basename "$media")" \
      --language "$LANGUAGE" \
      --task "$TASK" \
      --model "$MODEL" \
      --device "$DEVICE" \
      --temperature 0 \
      --beam_size 5 \
      --condition_on_previous_text False \
      --no_speech_threshold 0.4 \
      --output_dir "$tmpdir"

    # Whisper writes output beside the input using the input basename.
    [[ -f "$tmpdir/${base}.txt" ]] && cp "$tmpdir/${base}.txt" "$txt_file"
    [[ -f "$tmpdir/${base}.srt" ]] && cp "$tmpdir/${base}.srt" "$srt_file"

    rm -rf "$tmpdir"

    touch "$done_file"

    if [[ -f "$txt_file" ]]; then
      echo "--- Translation: $base ---"
      cat "$txt_file"
      echo
    fi
  done

  sleep 2
done
