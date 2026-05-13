# whisper-audio-capture

Shell and **Python** helpers for a two-host workflow: record 16 kHz mono speech on a **Raspberry Pi 5** (or **Radxa NIO 12L / Argus**) with a **Seeed ReSpeaker USB Mic Array v2.0** or **ReSpeaker XVF3800**, then run **OpenAI Whisper** with **CUDA** on a **Mercury** workstation (translation / transcription).

Paths and defaults in some scripts match a specific deployment (`/data/audio-capture`, Samba share under `/samba/Alex_voice/`). Treat those as examples and override with environment variables or small edits where noted.

---

## Overview

| Host | Role | Scripts |
|------|------|---------|
| Raspberry Pi 5 / NIO 12L | ALSA capture → 16 kHz mono WAV | `record_xvf3800.py`, `record_respeaker_v2.py`, `record-respeaker-chunks.sh`, `record-overlap.sh` |
| Mercury (NVIDIA CUDA) | Whisper CLI: bulk files, single file, or live chunk watcher | `whisper_*.sh` |

Typical flow:

1. On the capture host, run a recorder script so chunks land in a directory (local disk or a mount shared with Mercury).
2. On Mercury, either batch-translate pre-recorded media or run `whisper_process_chunks.sh` to watch the chunk directory and emit `.txt` / `.srt` plus a `.done` marker per chunk.

---

## Supported Microphones

| Device | USB Class | ALSA short name | Channels | Best channel for ASR |
|--------|-----------|-----------------|----------|----------------------|
| ReSpeaker USB Mic Array v2.0 (XMOS XU208) | UAC 1.0 | `ArrayUAC10` → `plughw:ArrayUAC10,0` | 6 | 0 (processed beam) |
| ReSpeaker XVF3800 4-Mic (XMOS XVF3800) | UAC 2.0 | `Array` → `plughw:Array,0` | 2 | 1 (ASR-optimized beam) |

XVF3800 channel map (USB firmware ≥ 2.0.7):
- **Channel 0:** Conference (full-room beamforming + AEC, good for monitoring)
- **Channel 1:** ASR-optimized beam (narrower pickup, noise-suppressed — feed this to Whisper)

Both devices output at 16 kHz, matching Whisper's native sample rate. Confirm the ALSA card name on your system:

```bash
arecord -l
# ReSpeaker v2.0    → card N: ArrayUAC10 ...               → plughw:ArrayUAC10,0
# ReSpeaker XVF3800 → card N: Array [reSpeaker XVF3800 ...] → plughw:Array,0
```

> **XVF3800 firmware note:** The device ships with I2S firmware. USB audio requires the USB firmware (≥ 2.0.7), flashed via DFU (Safe Mode + `dfu-util`). See the [Seeed XVF3800 wiki](https://wiki.seeedstudio.com/respeaker_xvf3800_introduction/) for flashing steps.

---

## Python scripts

The Python recorders share a common library (`_capture_lib.py`) and come in three flavours:

| Script | Device | Default channel | Chunk prefix |
|--------|--------|-----------------|--------------|
| `record_xvf3800.py` | ReSpeaker XVF3800 (UAC 2.0) | 1 — ASR beam | `xvf3800_` |
| `record_respeaker_v2.py` | ReSpeaker v2.0 (UAC 1.0) | 0 — processed beam | `respeaker_v2_` |
| `record_respeaker.py` | Generic (any device) | system default | `respeaker_` |

`record_xvf3800.py` is the **production** recorder for Argus / NIO 12L.
`record_respeaker_v2.py` is the **test-bed** recorder (older hardware, Pi 5).

All scripts accept the same flags and can override any default at the command line.

### System packages (Pi / Debian)

```bash
sudo apt update
sudo apt install libportaudio2   # PortAudio runtime (required by sounddevice)
sudo apt install ffmpeg           # required only for --encoding mp3
# if pip falls back to building sounddevice from source:
sudo apt install portaudio19-dev
```

### Virtualenv (recommended)

```bash
cd /path/to/whisper-audio-capture
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### List devices

```bash
python record_xvf3800.py --list-devices
```

### `record_xvf3800.py` — ReSpeaker XVF3800

**Segment mode** (back-to-back 15 s WAV chunks):

```bash
python record_xvf3800.py --mode segment --outdir /data/audio-capture/chunks
```

**Overlap mode** (15 s window, 13 s step — recommended for Whisper):

```bash
python record_xvf3800.py --mode overlap --outdir /data/audio-capture/chunks
```

**Conference channel** (full-room, override channel 0):

```bash
python record_xvf3800.py --mode overlap --channel-index 0 --outdir /data/audio-capture/chunks
```

**MP3 output** (smaller files; Whisper decodes MP3 fine):

```bash
python record_xvf3800.py --mode overlap --encoding mp3 --outdir /data/audio-capture/chunks
```

### `record_respeaker_v2.py` — ReSpeaker v2.0

```bash
python record_respeaker_v2.py --mode overlap --outdir /data/audio-capture/chunks
```

### Common flags (all scripts)

| Flag | Default | Description |
|------|---------|-------------|
| `--mode` | `segment` | `segment`: back-to-back chunks; `overlap`: sliding window |
| `--outdir` | `/data/audio-capture/chunks` | Output directory |
| `--chunk-seconds` | `15.0` | Chunk / window length in seconds |
| `--step-seconds` | `13.0` | Overlap mode: seconds between file writes |
| `--device` | *(device default)* | sounddevice index or name substring |
| `--channels` | *(device default)* | Total channels to open on the device |
| `--channel-index` | *(device default)* | Zero-based channel to keep as mono |
| `--prefix` | *(device default)* | Filename prefix |
| `--encoding` | `wav` | `wav` or `mp3` |
| `--mp3-vbr-quality` | `4` | ffmpeg `-q:a` (0 best … 9 smallest) |
| `--list-devices` | — | Print device list and exit |

---

## Shell scripts

The shell recorders use `ffmpeg` directly. All device parameters are set via environment variables; defaults match the ReSpeaker v2.0 (UAC 1.0).

### `record-respeaker-chunks.sh`

Continuous recording with FFmpeg's **segment** muxer.

| Variable | Default | Meaning |
|----------|---------|---------|
| `OUTDIR` | `/data/audio-capture/chunks` | Output directory |
| `SECONDS_PER_CHUNK` | `15` | Segment length (seconds) |
| `DEVICE` | `plughw:ArrayUAC10,0` | ALSA device string |
| `CHANNEL` | `0` | Channel index (`map_channel 0.0.${CHANNEL}`) |

ReSpeaker v2.0 (default):
```bash
./record-respeaker-chunks.sh
```

ReSpeaker XVF3800 — ASR channel:
```bash
DEVICE=plughw:Array,0 CHANNEL=1 ./record-respeaker-chunks.sh
```

### `record-overlap.sh`

Overlapping captures: new `ffmpeg` starts every `STEP_SECONDS` while the previous runs for `CHUNK_SECONDS`.

| Variable | Default |
|----------|---------|
| `OUTDIR` | `/data/audio-capture/chunks` |
| `DEVICE` | `plughw:ArrayUAC10,0` |
| `CHANNEL` | `0` |
| `CHUNK_SECONDS` | `15` |
| `STEP_SECONDS` | `13` |

ReSpeaker XVF3800 — ASR channel:
```bash
DEVICE=plughw:Array,0 CHANNEL=1 ./record-overlap.sh
```

> **Note:** When `STEP_SECONDS < CHUNK_SECONDS` two ffmpeg processes briefly need the same ALSA device. USB mics typically use exclusive open semantics, so the second open may fail with `EBUSY`. Use `record_xvf3800.py --mode overlap` for single-stream overlap without this issue.

---

## TODO / known issues

### `record-overlap.sh`: ALSA "Device or resource busy"

See note above. Use the Python overlap mode (`record_xvf3800.py --mode overlap`) as the robust alternative.

---

## Mercury (Whisper + CUDA)

**Dependencies:** [openai-whisper](https://github.com/openai/whisper), PyTorch with CUDA, `ffmpeg`.

### Bulk / one-off translation (Russian → English by default)

| Script | Behavior |
|--------|----------|
| `whisper_bulk_translate.sh` | Loops `video_2025-*.mp4`; **large** model, `translate`, `cuda`, language **Russian**. |
| `whisper_bulk_translate_all.sh` | All `*.mp4`, `*.mov`, `*.ogg`; skips if `.srt` exists. |
| `whisper_bulk_translate_resume.sh` | Like bulk-all, but only `*2024*.ogg` (resume partial batch). |
| `whisper_bulk_translate_one_medium.sh` | Single file; **medium** model. |
| `whisper_bulk_translate_high_one.sh` | Single file; **large** model. |

### Live chunk pipeline

| Script | Behavior |
|--------|----------|
| `whisper_combined_translate_medium_one.sh` | Single file; medium model, autodetect language, `--temperature 0 --beam_size 5`. |
| `whisper_process_chunks.sh` | Watches a directory for `*.wav`/`*.mp3`, translates each, emits `.txt`/`.srt`/`.done`. Loops forever. |

`whisper_process_chunks.sh` defaults:

| Argument / env | Default |
|----------------|---------|
| `$1` (chunk dir) | `/samba/Alex_voice/live_chunks` |
| `OUT_DIR` | `/samba/Alex_voice/live_translated` |
| `MODEL` | `medium` |
| `TASK` | `translate` |
| `DEVICE` | `cuda` |
| `LANGUAGE` | `Russian` |

```bash
OUT_DIR=/data/out MODEL=large ./whisper_process_chunks.sh /data/incoming/chunks
```

---

## Wiring capture host → Mercury

Point `OUTDIR` at a directory Mercury can read (NFS, Samba, `rsync`), or sync chunks periodically and run `whisper_process_chunks.sh` on the synced folder. All recorders output **16 kHz mono WAV** (or MP3), which Whisper handles natively.

---

## License

See [LICENSE](LICENSE) (MIT).
