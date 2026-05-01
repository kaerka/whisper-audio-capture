#!/usr/bin/env python3
"""
Record ALSA/USB audio (e.g. Seeed ReSpeaker Mic Array v2.0) to 16 kHz mono chunks.

Modes:
  segment  — back-to-back chunks (like record-respeaker-chunks.sh).
  overlap  — one continuous capture; write files on the same schedule as
             record-overlap.sh ([0, chunk], [step, step+chunk], …) without a
             second process opening the device.

Output format: WAV (default) or MP3 via ffmpeg (libmp3lame, VBR).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd


SAMPLE_RATE = 16000


def _pick_channel(block: np.ndarray, channel: int) -> np.ndarray:
    if block.ndim == 1:
        return block
    if block.shape[1] <= channel:
        raise SystemExit(
            f"Channel index {channel} out of range for shape {block.shape} "
            "(set --channels to the device channel count)."
        )
    return block[:, channel]


def _float_to_int16_mono(audio: np.ndarray) -> np.ndarray:
    audio = np.asarray(audio, dtype=np.float64)
    if audio.ndim > 1:
        audio = audio.reshape(-1)
    clip = np.clip(audio, -1.0, 1.0)
    return (clip * 32767.0).astype(np.int16)


def _write_wav(path: Path, samples_int16: np.ndarray, rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mono = samples_int16.reshape(-1)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(mono.tobytes())


def _write_mp3(path: Path, samples_int16: np.ndarray, rate: int, vbr_quality: int) -> None:
    """Encode mono s16le PCM via ffmpeg (libmp3lame). vbr_quality: ffmpeg -q:a 0 (best) … 9."""
    path.parent.mkdir(parents=True, exist_ok=True)
    mono = samples_int16.reshape(-1).astype(np.dtype("<i2"), copy=False)
    data = mono.tobytes()
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "s16le",
                "-ac",
                "1",
                "-ar",
                str(rate),
                "-i",
                "pipe:0",
                "-c:a",
                "libmp3lame",
                "-q:a",
                str(vbr_quality),
                str(path),
            ],
            input=data,
            check=True,
        )
    except FileNotFoundError as e:
        raise SystemExit(
            "ffmpeg not found in PATH (install ffmpeg; required for --encoding mp3)"
        ) from e
    except subprocess.CalledProcessError as e:
        raise SystemExit(f"ffmpeg MP3 encode failed (exit {e.returncode})") from e


def _write_chunk(
    path: Path,
    samples_int16: np.ndarray,
    rate: int,
    encoding: str,
    mp3_vbr_quality: int,
) -> None:
    if encoding == "wav":
        _write_wav(path, samples_int16, rate)
    elif encoding == "mp3":
        _write_mp3(path, samples_int16, rate, mp3_vbr_quality)
    else:
        raise SystemExit(f"Unknown encoding: {encoding!r}")


def _timestamp() -> str:
    return _dt.datetime.now().strftime("%Y%m%d_%H%M%S")


def run_segment(
    outdir: Path,
    chunk_seconds: float,
    device,
    channels: int,
    channel_index: int,
    encoding: str,
    mp3_vbr_quality: int,
) -> None:
    chunk_frames = int(round(chunk_seconds * SAMPLE_RATE))
    if chunk_frames < 1:
        raise SystemExit("chunk_seconds too small for sample rate")

    ext = ".wav" if encoding == "wav" else ".mp3"
    print(
        f"segment: {chunk_seconds}s chunks → {outdir} ({ext}, device={device!r}, "
        f"ch={channel_index}/{channels})",
        flush=True,
    )

    try:
        while True:
            block = sd.rec(
                chunk_frames,
                samplerate=SAMPLE_RATE,
                channels=channels,
                dtype="float32",
                device=device,
            )
            sd.wait()
            mono = _pick_channel(block, channel_index)
            path = outdir / f"respeaker_{_timestamp()}{ext}"
            _write_chunk(
                path,
                _float_to_int16_mono(mono),
                SAMPLE_RATE,
                encoding,
                mp3_vbr_quality,
            )
            print(path, flush=True)
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)


def run_overlap(
    outdir: Path,
    chunk_seconds: float,
    step_seconds: float,
    device,
    channels: int,
    channel_index: int,
    encoding: str,
    mp3_vbr_quality: int,
) -> None:
    if step_seconds <= 0:
        raise SystemExit("step_seconds must be positive")

    chunk_frames = int(round(chunk_seconds * SAMPLE_RATE))
    step_frames = int(round(step_seconds * SAMPLE_RATE))
    if chunk_frames < 1 or step_frames < 1:
        raise SystemExit("chunk/step too small for sample rate")

    ext = ".wav" if encoding == "wav" else ".mp3"
    print(
        f"overlap: chunk={chunk_seconds}s step={step_seconds}s → {outdir} ({ext}, "
        f"device={device!r}, ch={channel_index}/{channels})",
        flush=True,
    )
    print(
        "Windows: [0, chunk], [step, step+chunk], … (same spacing as record-overlap.sh).",
        flush=True,
    )

    # buf[i] is global sample (offset + i). Emit file n from global [n*step, n*step+chunk).
    offset = 0
    buf = np.zeros(0, dtype=np.float32)
    next_n = 0

    try:
        while True:
            block = sd.rec(
                step_frames,
                samplerate=SAMPLE_RATE,
                channels=channels,
                dtype="float32",
                device=device,
            )
            sd.wait()
            mono = _pick_channel(block, channel_index)
            buf = np.concatenate([buf, mono.astype(np.float32, copy=False)])

            while True:
                start_g = next_n * step_frames
                end_g = start_g + chunk_frames
                if end_g - offset > len(buf):
                    break
                start_l = start_g - offset
                end_l = end_g - offset
                window = buf[start_l:end_l]
                path = outdir / f"respeaker_{_timestamp()}{ext}"
                _write_chunk(
                    path,
                    _float_to_int16_mono(window),
                    SAMPLE_RATE,
                    encoding,
                    mp3_vbr_quality,
                )
                print(path, flush=True)
                next_n += 1

            trim = next_n * step_frames - offset
            if trim > 0:
                buf = buf[trim:]
                offset += trim
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)


def _parse_device(value: str | None):
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        return value


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--mode",
        choices=("segment", "overlap"),
        default="segment",
        help="segment: contiguous chunks; overlap: sliding window (single capture).",
    )
    p.add_argument(
        "--outdir",
        type=Path,
        default=Path("/data/audio-capture/chunks"),
        help="Output directory for chunk files.",
    )
    p.add_argument(
        "--chunk-seconds",
        type=float,
        default=15.0,
        help="Length of each chunk in seconds (segment mode) or window size (overlap mode).",
    )
    p.add_argument(
        "--step-seconds",
        type=float,
        default=13.0,
        help="Overlap mode only: seconds between file writes (default 13).",
    )
    p.add_argument(
        "--device",
        default=None,
        help="sounddevice device: integer index or host API string (default: system default).",
    )
    p.add_argument(
        "--channels",
        type=int,
        default=1,
        help="Capture channel count (ReSpeaker is often multi-channel; try 6).",
    )
    p.add_argument(
        "--channel-index",
        type=int,
        default=0,
        help="Zero-based channel to keep as mono when --channels > 1.",
    )
    p.add_argument(
        "--list-devices",
        action="store_true",
        help="Print sounddevice device list and exit.",
    )
    p.add_argument(
        "--encoding",
        choices=("wav", "mp3"),
        default="wav",
        help="Output container: wav (stdlib) or mp3 (ffmpeg libmp3lame VBR). Default: wav.",
    )
    p.add_argument(
        "--mp3-vbr-quality",
        type=int,
        default=4,
        metavar="Q",
        help="ffmpeg -q:a for libmp3lame when encoding=mp3 (0 best … 9 smallest). Default: 4.",
    )
    args = p.parse_args()

    if args.list_devices:
        print(sd.query_devices())
        return

    if args.encoding == "mp3":
        if not shutil.which("ffmpeg"):
            raise SystemExit("ffmpeg not found in PATH (required for --encoding mp3)")
        if not 0 <= args.mp3_vbr_quality <= 9:
            raise SystemExit("--mp3-vbr-quality must be between 0 and 9")

    device = _parse_device(args.device)

    if args.mode == "segment":
        run_segment(
            args.outdir,
            args.chunk_seconds,
            device,
            args.channels,
            args.channel_index,
            args.encoding,
            args.mp3_vbr_quality,
        )
    else:
        run_overlap(
            args.outdir,
            args.chunk_seconds,
            args.step_seconds,
            device,
            args.channels,
            args.channel_index,
            args.encoding,
            args.mp3_vbr_quality,
        )


if __name__ == "__main__":
    main()
