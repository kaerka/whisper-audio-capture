# whisper-audio-capture

Shell and **Python** helpers for a two-host workflow: record 16 kHz mono speech on a **Raspberry Pi 5** with a **Seeed ReSpeaker USB Mic Array v2.0**, then run **OpenAI Whisper** with **CUDA** on a **Mercury** workstation (translation / transcription).

Paths and defaults in some scripts match a specific deployment (`/data/audio-capture`, Samba share under `/samba/Alex_voice/`). Treat those as examples and override with environment variables or small edits where noted.

---

## Overview

| Host | Role | Scripts |
|------|------|---------|
| Raspberry Pi 5 | ALSA capture → 16 kHz mono WAV | `record-respeaker-chunks.sh`, `record-overlap.sh`, `record_respeaker.py` |
| Mercury (NVIDIA CUDA) | Whisper CLI: bulk files, single file, or live chunk watcher | `whisper_*.sh` |

Typical flow:

1. On the Pi, run a recorder script so chunks land in a directory (local disk or a mount shared with Mercury).
2. On Mercury, either batch-translate pre-recorded media or run `whisper_process_chunks.sh` to watch the chunk directory and emit `.txt` / `.srt` plus a `.done` marker per chunk.

---

## Raspberry Pi 5 (ReSpeaker 2.0)

**Dependencies:** `bash`, `ffmpeg`, ALSA device visible to FFmpeg (often `plughw:ArrayUAC10,0` for the ReSpeaker).

### `record-respeaker-chunks.sh`

Continuous recording with FFmpeg’s **segment** muxer: fixed-length WAV files, monotonic timestamps in filenames.

| Variable | Default | Meaning |
|----------|---------|---------|
| `OUTDIR` | `/data/audio-capture/chunks` | Output directory |
| `SECONDS_PER_CHUNK` | `15` | Segment length (seconds) |
| `DEVICE` | `plughw:ArrayUAC10,0` | ALSA device string |
| `CHANNEL` | `0` | Channel index (`map_channel 0.0.${CHANNEL}`) |

Example:

```bash
OUTDIR=~/capture/chunks SECONDS_PER_CHUNK=20 ./record-respeaker-chunks.sh
```

### `record-overlap.sh`

Overlapping fixed-length captures in a loop: each chunk is `CHUNK_SECONDS` long, but a new capture starts every `STEP_SECONDS` (default 13 s vs 15 s chunk → ~2 s overlap). Useful if you want context at chunk boundaries for downstream ASR.

| Variable | Default |
|----------|---------|
| `OUTDIR` | `/data/audio-capture/chunks` |
| `DEVICE` | `plughw:ArrayUAC10,0` |
| `CHANNEL` | `0` |
| `CHUNK_SECONDS` | `15` |
| `STEP_SECONDS` | `13` |

Runs `ffmpeg` in the background each iteration; stop with Ctrl+C.

### Python: `record_respeaker.py`

Same sample rate and naming style (`respeaker_YYYYMMDD_HHMMSS.wav` or `.mp3`) as the shell recorders, using [sounddevice](https://python-sounddevice.readthedocs.io/) (PortAudio). **Overlap mode** keeps a **single** capture stream and emits the same window spacing as `record-overlap.sh` (`[0, chunk]`, `[step, step+chunk]`, …), so it avoids the “device busy” failure mode of overlapping `ffmpeg` processes when `step < chunk`.

**MP3 output:** pass `--encoding mp3` to write **libmp3lame** VBR files (smaller than WAV at 16 kHz mono). Requires **`ffmpeg` in `PATH`** (same as the shell recorders). Tune size vs quality with `--mp3-vbr-quality` (ffmpeg `-q:a`, **0 = best … 9 = smallest**, default **4**).

**System packages (Pi / Debian):** The `sounddevice` wheel does **not** ship PortAudio; at import time it loads the system shared library. Install the **runtime** package first (this fixes `OSError: PortAudio library not found` after a successful `pip install`):

```bash
sudo apt update
sudo apt install libportaudio2
```

For `--encoding mp3`, ensure FFmpeg is installed (often already on a capture Pi):

```bash
sudo apt install ffmpeg
```

If `pip install sounddevice` ever falls back to building from source, also install headers:

```bash
sudo apt install portaudio19-dev
```

**Virtualenv (recommended):**

```bash
cd /path/to/whisper-audio-capture
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

List input devices (pick `--device` index or string):

```bash
python record_respeaker.py --list-devices
```

**Segment mode** (back-to-back chunks, like `record-respeaker-chunks.sh`):

```bash
python record_respeaker.py --mode segment --outdir /data/audio-capture/chunks \
  --chunk-seconds 15 --device 0 --channels 6 --channel-index 0
```

**Segment mode, MP3 chunks** (denser storage; Whisper still decodes MP3 fine):

```bash
python record_respeaker.py --mode segment --encoding mp3 --outdir /data/audio-capture/chunks \
  --chunk-seconds 15 --device 0 --channels 6 --channel-index 0
```

**Overlap mode** (default 15 s window, 13 s between writes; adjust with `--step-seconds`):

```bash
python record_respeaker.py --mode overlap --outdir /data/audio-capture/chunks \
  --chunk-seconds 15 --step-seconds 13 --device 2 --channels 6 --channel-index 0
```

ReSpeaker devices are often **multi-channel**; if captures are silent or wrong, increase `--channels` to match the device (commonly `6`) and set `--channel-index` to the beamformed or desired channel (`0` matches the shell scripts’ `CHANNEL=0` intent).

---

## TODO / known issues

### `record-overlap.sh`: ALSA “Device or resource busy” / Input/output error

**Observed:** On what felt like the “second” capture window, logs repeat:

```text
[alsa @ ...] cannot open audio device plughw:ArrayUAC10,0 (Device or resource busy)
plughw:ArrayUAC10,0: Input/output error
```

It can look as if the ReSpeaker dropped offline; the errors may also coincide with USB power or cable glitches, so that should not be ruled out without checks.

**Likely cause to verify:** The script starts a **new** `ffmpeg` every `STEP_SECONDS` while the previous instance is still running in the background for `CHUNK_SECONDS`. With the defaults (`STEP_SECONDS=13`, `CHUNK_SECONDS=15`), **two processes briefly need the same ALSA capture device at once**. Many USB mics expose a single capture stream with **exclusive** open semantics, so the second open fails with `EBUSY` (“Device or resource busy”), and FFmpeg then reports I/O errors.

**Follow-up analysis:**

- Confirm overlap: `ps aux | grep ffmpeg` (or `pgrep -a ffmpeg`) while the script runs; expect overlapping PIDs when `STEP_SECONDS < CHUNK_SECONDS`.
- If overlap is confirmed, fix options include: only start the next recording after the previous `ffmpeg` exits (`wait`); use **one** long-running `ffmpeg` and implement overlap in post (e.g. segment or sliding windows in software); use **`record_respeaker.py --mode overlap`** (single stream); or experiment with ALSA stacking (`dsnoop` / shared device) if the stack supports it for this hardware.
- If only a single `ffmpeg` is ever running and errors persist, check `dmesg` for USB disconnect/re-enumeration and try another port/cable/hub.

---

## Mercury (Whisper + CUDA)

**Dependencies:** [openai-whisper](https://github.com/openai/whisper) (or compatible `whisper` on `PATH`), PyTorch with CUDA, `ffmpeg` for media decoding.

Several scripts call `whisper` directly (assumes your venv or system install is already activated). Two scripts source a **Mercury-specific** venv and binary under `/samba/Alex_voice/whisper-venv/` — change those lines if your layout differs.

### Bulk / one-off translation (Russian → English by default)

| Script | Behavior |
|--------|----------|
| `whisper_bulk_translate.sh` | Loops `video_2025-*.mp4`; **large** model, `translate`, `cuda`, language **Russian**. |
| `whisper_bulk_translate_all.sh` | All `*.mp4`, `*.mov`, `*.ogg` in current directory; skips if a matching `.srt` already exists. Same model/task/device/lang. |
| `whisper_bulk_translate_resume.sh` | Like bulk with skip-if-`.srt`, but only `*2024*.ogg` (handy for resuming a partial batch). |
| `whisper_bulk_translate_one_medium.sh` | Single file: `./whisper_bulk_translate_one_medium.sh <file>`; **medium** model. |
| `whisper_bulk_translate_high_one.sh` | Same, but **large** model. |

Common knobs inside these files (edit or fork): `MODEL`, `LANG`, `TASK`, `DEVICE`.

### Mercury venv + stricter CLI flags

| Script | Behavior |
|--------|----------|
| `whisper_combined_translate_medium_one.sh` | Usage: `./whisper_combined_translate_medium_one.sh <video-or-audio>`. Uses `/samba/Alex_voice/whisper-venv/bin/whisper`, **medium**, `translate`, `cuda`, **language autodetect**, skips if `.srt` exists. Extra flags: `--temperature 0`, `--beam_size 5`, `--condition_on_previous_text False`. Optional env: `MODEL`, `DEVICE`, `TASK`. |
| `whisper_process_chunks.sh` | **Live / near-live pipeline:** watches a directory for `*.wav` and `*.mp3` chunks, runs Whisper on each stable (finished growing) file, copies `.txt` and `.srt` to `OUT_DIR`, touches `basename.done`. Loops forever with a short sleep. |

`whisper_process_chunks.sh` defaults (override with args/env):

| Argument / env | Default |
|----------------|---------|
| `$1` (chunk dir) | `/samba/Alex_voice/live_chunks` |
| `OUT_DIR` | `/samba/Alex_voice/live_translated` |
| `MODEL` | `medium` |
| `TASK` | `translate` |
| `DEVICE` | `cuda` |
| `LANGUAGE` | `Russian` |

It uses `stat -c '%s'` (GNU `stat`) to avoid reading files still being written by rsync or FFmpeg.

Example:

```bash
OUT_DIR=/data/out MODEL=large ./whisper_process_chunks.sh /data/incoming/chunks
```

---

## Wiring Pi → Mercury

- Point `OUTDIR` on the Pi at a directory that Mercury can read (NFS, Samba, `rsync`, etc.), **or** sync chunks periodically and run `whisper_process_chunks.sh` on the synced folder.
- Match sample rate and channel layout: capture is **16 kHz mono** (WAV or MP3 from `record_respeaker.py`), which Whisper handles well.

---

## License

See [LICENSE](LICENSE) (MIT).
