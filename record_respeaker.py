#!/usr/bin/env python3
"""
Generic ALSA/USB audio recorder — device-agnostic entry point.

For device-specific scripts with sensible defaults use:
  record_xvf3800.py    — Seeed ReSpeaker XVF3800 4-Mic Array (UAC 2.0, recommended)
  record_respeaker_v2.py — Seeed ReSpeaker USB Mic Array v2.0 (UAC 1.0, test-bed)

Modes:
  segment  — back-to-back fixed-length chunks.
  overlap  — single continuous capture; emit overlapping windows on a fixed schedule.

Output format: WAV (default) or MP3 via ffmpeg (libmp3lame, VBR).
"""
from _capture_lib import build_parser, run_from_args

_DEFAULTS = {
    "device": None,
    "channels": 1,
    "channel_index": 0,
    "prefix": "respeaker",
}


def main() -> None:
    p = build_parser(_DEFAULTS, description=__doc__)
    run_from_args(p.parse_args())


if __name__ == "__main__":
    main()
