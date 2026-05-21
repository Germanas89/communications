#!/usr/bin/env python3
"""List likely Meshtastic USB serial ports on macOS."""

import glob
import sys

PATTERNS = [
    "/dev/cu.usbmodem*",
    "/dev/cu.wchusbserial*",
    "/dev/cu.SLAB_USBtoUART*",
    "/dev/cu.usbserial*",
]


def main() -> int:
    found: list[str] = []
    for pattern in PATTERNS:
        found.extend(glob.glob(pattern))
    found = sorted(set(found))

    if not found:
        print("No USB serial ports found. Plug in the RAK4630 via USB.")
        return 1

    print("Candidate Meshtastic USB ports:")
    for p in found:
        print(f"  {p}")
    print("\nTry: python scripts/probe.py --port", found[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
