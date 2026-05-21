#!/usr/bin/env python3
"""
Connect to a Meshtastic device over USB serial (or BLE) and print device status.

Usage:
  python scripts/probe.py
  python scripts/probe.py --port /dev/cu.usbmodem1101
  python scripts/probe.py --ble          # scan/connect via Bluetooth
  python scripts/probe.py --send "hello" # send text on primary channel
  python scripts/probe.py --listen 30    # print packets for 30 seconds
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

import meshtastic
import meshtastic.serial_interface
from pubsub import pub


def _to_jsonable(obj: Any) -> Any:
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if hasattr(obj, "DESCRIPTOR"):  # protobuf message
        from google.protobuf.json_format import MessageToDict

        return MessageToDict(obj)
    if isinstance(obj, dict):
        return {k: _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_jsonable(x) for x in obj]
    return str(obj)


def _sanitize(obj: Any) -> Any:
    """Remove secrets before printing."""
    obj = _to_jsonable(obj)
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in ("privateKey", "adminKey", "wifiPsk", "password"):
                out[k] = "<redacted>"
            else:
                out[k] = _sanitize(v)
        return out
    if isinstance(obj, list):
        return [_sanitize(x) for x in obj]
    return obj


def _on_packet(packet: dict, interface: meshtastic.serial_interface.SerialInterface) -> None:
    decoded = packet.get("decoded") or {}
    text = decoded.get("text")
    portnum = decoded.get("portnum")
    sender = packet.get("fromId") or packet.get("from")
    ts = time.strftime("%H:%M:%S")
    if text:
        print(f"[{ts}] {sender}: {text}")
    else:
        print(f"[{ts}] packet from={sender} portnum={portnum} keys={list(decoded.keys())}")


def connect_serial(port: str | None) -> meshtastic.serial_interface.SerialInterface:
    kwargs = {"devPath": port} if port else {}
    print(f"Connecting via USB serial{f' ({port})' if port else ' (auto-detect)'}...")
    return meshtastic.serial_interface.SerialInterface(**kwargs)


def connect_ble(address: str | None) -> Any:
    import meshtastic.ble_interface

    print("Connecting via BLE...")
    return meshtastic.ble_interface.BLEInterface(address=address)


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe Meshtastic device from this Mac")
    parser.add_argument("--port", help="Serial device path, e.g. /dev/cu.usbmodem1101")
    parser.add_argument("--ble", action="store_true", help="Use Bluetooth instead of USB")
    parser.add_argument("--ble-address", help="BLE device name or address (optional)")
    parser.add_argument("--send", metavar="TEXT", help="Send message on primary channel")
    parser.add_argument("--listen", type=int, metavar="SECS", default=0, help="Listen for packets N seconds")
    args = parser.parse_args()

    iface = connect_ble(args.ble_address) if args.ble else connect_serial(args.port)

    try:
        nodes = iface.nodes
        my_info = getattr(iface, "myInfo", None)
        metadata = getattr(iface, "metadata", None)

        print("\n=== Connection OK ===\n")
        if my_info:
            print("myInfo:", json.dumps(_sanitize(my_info), indent=2))
        if metadata:
            print("metadata:", json.dumps(_sanitize(metadata), indent=2))

        print(f"\nNodes in DB ({len(nodes)}):")
        for node_id, node in nodes.items():
            user = (node.get("user") or {}) if isinstance(node, dict) else {}
            name = user.get("longName") or user.get("shortName") or node_id
            hw = user.get("hwModel", "?")
            print(f"  {node_id}: {name} ({hw})")

        if args.send:
            print(f"\nSending on primary channel: {args.send!r}")
            iface.sendText(args.send)
            print("Sent.")

        if args.listen > 0:
            print(f"\nListening {args.listen}s (Ctrl+C to stop early)...")
            pub.subscribe(_on_packet, "meshtastic.receive")
            try:
                time.sleep(args.listen)
            except KeyboardInterrupt:
                pass
            pub.unsubscribe(_on_packet, "meshtastic.receive")

        return 0
    finally:
        iface.close()


if __name__ == "__main__":
    sys.exit(main())
