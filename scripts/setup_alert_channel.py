#!/usr/bin/env python3
"""
Set up a dedicated LT-ALERT channel on the Meshtastic device.

This creates a secondary channel with a custom PSK for alert distribution.
Share the channel URL with other nodes that should receive alerts.

Usage:
  python scripts/setup_alert_channel.py
  python scripts/setup_alert_channel.py --port /dev/cu.usbmodem1101
"""

from __future__ import annotations

import argparse
import sys
import time

import meshtastic.serial_interface


CHANNEL_NAME = "LT-ALERT"
CHANNEL_INDEX = 1

# 32-byte AES256 key (base64). Generate your own: `meshtastic --ch-gen-key`
# This is a placeholder — replace with your group's shared key
CHANNEL_PSK_B64 = "1PG7OiApB1nwvP132sHd8/j7g3MOK2k7pJFX9T7NXBI="


def main() -> int:
    parser = argparse.ArgumentParser(description="Setup LT-ALERT channel")
    parser.add_argument("--port", help="Serial device path")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done")
    args = parser.parse_args()

    if args.dry_run:
        print(f"Would create channel {CHANNEL_INDEX}: name={CHANNEL_NAME!r}")
        print(f"PSK (base64): {CHANNEL_PSK_B64}")
        print("Run without --dry-run to apply.")
        return 0

    kwargs = {"devPath": args.port} if args.port else {}
    print("Connecting...")
    iface = meshtastic.serial_interface.SerialInterface(**kwargs)

    try:
        ch = iface.localNode.getChannelByChannelIndex(CHANNEL_INDEX)
        if ch and ch.settings and ch.settings.name:
            print(f"Channel {CHANNEL_INDEX} already configured: {ch.settings.name!r}")
            resp = input("Overwrite? [y/N] ").strip().lower()
            if resp != "y":
                print("Aborted.")
                return 1

        print(f"Setting channel {CHANNEL_INDEX}: {CHANNEL_NAME}")
        iface.localNode.setChannel(CHANNEL_INDEX, {
            "name": CHANNEL_NAME,
            "psk": CHANNEL_PSK_B64,
            "role": 2,  # SECONDARY
        })

        iface.localNode.writeChannel(CHANNEL_INDEX)
        time.sleep(2)

        url = iface.localNode.getURL()
        print(f"\nChannel configured!")
        print(f"Share this URL with other nodes:\n  {url}")
        print(f"\nOther nodes join by:")
        print(f"  meshtastic --seturl '{url}'")
        print(f"\nOr manually:")
        print(f"  meshtastic --ch-index {CHANNEL_INDEX} --ch-set name {CHANNEL_NAME} --ch-set psk {CHANNEL_PSK_B64}")

        return 0
    finally:
        iface.close()


if __name__ == "__main__":
    sys.exit(main())
