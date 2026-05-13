#!/usr/bin/env python3
"""
Record from Seeed ReSpeaker USB Mic Array v2.0 (XMOS XU208, UAC 1.0).

Channel map (6-channel UAC 1.0 firmware):
  Channel 0 — Processed mono (beamformed + noise-reduced, default for ASR)
  Channel 1 — Processed mono (mic 2)
  Channel 2 — Processed mono (mic 3)
  Channel 3 — Processed mono (mic 4)
  Channel 4 — Playback L
  Channel 5 — Playback R

Default: channel 0 (processed beam), 6-channel capture, 16 kHz mono output.
Output chunks are named respeaker_v2_YYYYMMDD_HHMMSS.{wav,mp3}.

This device is the test-bed / fallback; XVF3800 is the production mic for Argus.
"""
from _capture_lib import build_parser, run_from_args

_DEFAULTS = {
    "device": "ReSpeaker 4 Mic Array (UAC1.0)",
    "channels": 6,
    "channel_index": 0,
    "prefix": "respeaker_v2",
}


def main() -> None:
    p = build_parser(_DEFAULTS, description=__doc__)
    run_from_args(p.parse_args())


if __name__ == "__main__":
    main()
