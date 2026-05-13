#!/usr/bin/env python3
"""
Record from Seeed ReSpeaker XVF3800 4-Mic Array (USB firmware ≥ 2.0.7, UAC 2.0).

Channel map (USB firmware):
  Channel 0 — Conference: full-room beamforming + AEC (good for monitoring)
  Channel 1 — ASR beam:   narrower pickup, noise-suppressed (feed this to Whisper)

Default: channel 1 (ASR beam), 2-channel capture, 16 kHz mono output.
Output chunks are named xvf3800_YYYYMMDD_HHMMSS.{wav,mp3}.

Requires USB firmware flashed via DFU — see:
  https://wiki.seeedstudio.com/respeaker_xvf3800_introduction/
"""
from _capture_lib import build_parser, run_from_args

_DEFAULTS = {
    "device": "reSpeaker XVF3800 4-Mic Array",
    "channels": 2,
    "channel_index": 1,
    "prefix": "xvf3800",
}


def main() -> None:
    p = build_parser(_DEFAULTS, description=__doc__)
    run_from_args(p.parse_args())


if __name__ == "__main__":
    main()
