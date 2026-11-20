# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 1oT OÜ. Authored by Hampus Hellsberg.

"""Repro: pySim builds encrypted BSP segments of 1036 bytes, SGP.22 allows 1020.

Run with the pySim under test first on PYTHONPATH; --where prints the file it imported. Exit 0 when every segment
of a protected 5000-byte block is within the limit, 1 otherwise.
"""

from __future__ import annotations

import os
import sys

import pySim
from pySim.esim.bsp import MAX_SEGMENT_SIZE, BspInstance


def main() -> int:
    print(f"pySim from <pysim>/{os.path.basename(os.path.dirname(pySim.__file__))}" if "--where" not in sys.argv else pySim.__file__)
    keys = (bytes(range(16)), bytes(range(16, 32)), bytes(16))
    plaintext = bytes(index % 251 for index in range(5000))
    encrypted = [len(segment) for segment in BspInstance(*keys).encrypt_and_mac(0x86, plaintext)]
    mac_only = [len(segment) for segment in BspInstance(*keys).mac_only(0x88, plaintext)]
    print(f"encrypted '86' segments: {encrypted}")
    print(f"MAC-only  '88' segments: {mac_only}")
    worst = max(encrypted + mac_only)
    if worst > MAX_SEGMENT_SIZE:
        print(f"FAIL: a segment of {worst} bytes, the limit is {MAX_SEGMENT_SIZE}")
        return 1
    if BspInstance(*keys).demac_and_decrypt(BspInstance(*keys).encrypt_and_mac(0x86, plaintext)) != plaintext:
        print("FAIL: the segments do not decrypt to the input")
        return 1
    print(f"PASS: no segment above {MAX_SEGMENT_SIZE} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
