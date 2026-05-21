#!/usr/bin/env python3
"""
Meshtastic ↔ Web bridge.

Run:
  python mesh_bridge.py
  python mesh_bridge.py --port /dev/cu.usbmodem1101
  python mesh_bridge.py --no-serial  # UI dev without device

Open http://localhost:8000 in browser.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse  # noqa: F401
from fastapi.staticfiles import StaticFiles  # noqa: F401
from pubsub import pub

import db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("mesh_bridge")

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------


# Alert keywords (Lithuanian + English)
ALERT_KEYWORDS = [
    "alert", "pavojus", "sirena", "oro pavojus", "grėsmė",
    "drone", "dronas", "bepiločiai", "evacuation", "evakuacija",
    "shelter", "priedanga", "danger", "warning", "perspėjimas",
]


def _is_alert(text: str | None) -> bool:
    if not text:
        return False
    lower = text.lower()
    return any(kw in lower for kw in ALERT_KEYWORDS)


@dataclass
class MeshState:
    interface: Any = None
    connected: bool = False
    port: str | None = None
    messages: list[dict] = field(default_factory=list)
    alerts: list[dict] = field(default_factory=list)
    ws_clients: set = field(default_factory=set)


state = MeshState()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _to_jsonable(obj: Any) -> Any:
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if hasattr(obj, "DESCRIPTOR"):
        from google.protobuf.json_format import MessageToDict
        return MessageToDict(obj)
    if isinstance(obj, dict):
        return {k: _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_jsonable(x) for x in obj]
    return str(obj)


def _sanitize(obj: Any) -> Any:
    obj = _to_jsonable(obj)
    if isinstance(obj, dict):
        return {
            k: "<redacted>" if k in ("privateKey", "adminKey", "wifiPsk", "password") else _sanitize(v)
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_sanitize(x) for x in obj]
    return obj


_loop: asyncio.AbstractEventLoop | None = None


async def _broadcast(event: dict) -> None:
    """Send event JSON to all connected WebSocket clients."""
    data = json.dumps(event)
    dead: set = set()
    for ws in state.ws_clients:
        try:
            await ws.send_text(data)
        except Exception:
            dead.add(ws)
    state.ws_clients -= dead


def _schedule_broadcast(event: dict) -> None:
    """Thread-safe: schedule broadcast onto the asyncio event loop."""
    if _loop and _loop.is_running():
        _loop.call_soon_threadsafe(asyncio.ensure_future, _broadcast(event))
    else:
        log.debug("No event loop available for broadcast")


def _on_receive(packet: dict, interface: Any) -> None:
    decoded = packet.get("decoded") or {}
    text = decoded.get("text")
    portnum = decoded.get("portnum", "")
    sender_id = packet.get("fromId") or str(packet.get("from", "?"))
    to_id = packet.get("toId") or str(packet.get("to", "?"))
    channel_idx = packet.get("channel", 0)
    snr = packet.get("snr")
    rssi = packet.get("rssi")
    hop_limit = packet.get("hopLimit")
    ts = time.time()

    node = None
    if state.interface and state.interface.nodes:
        node_data = state.interface.nodes.get(sender_id)
        if node_data and isinstance(node_data, dict):
            user = node_data.get("user") or {}
            node = user.get("longName") or user.get("shortName")

    is_alert = _is_alert(text)

    # Resolve channel name
    channel_name = None
    if state.interface:
        try:
            ch = state.interface.localNode.getChannelByChannelIndex(channel_idx)
            if ch and ch.settings:
                channel_name = ch.settings.name or "Primary"
        except Exception:
            pass

    msg = {
        "type": "alert" if is_alert else "message",
        "ts": ts,
        "from": sender_id,
        "fromName": node or sender_id,
        "to": to_id,
        "channel": channel_idx,
        "channelName": channel_name or f"ch{channel_idx}",
        "portnum": portnum,
        "text": text,
        "snr": snr,
        "rssi": rssi,
        "hopLimit": hop_limit,
        "isAlert": is_alert,
        "raw": _sanitize(decoded),
    }
    state.messages.append(msg)
    if len(state.messages) > 500:
        state.messages = state.messages[-500:]

    if is_alert:
        state.alerts.append(msg)
        if len(state.alerts) > 100:
            state.alerts = state.alerts[-100:]

    # Persist to SQLite
    try:
        db.save_message(msg)
    except Exception as e:
        log.debug(f"DB save failed: {e}")

    _schedule_broadcast(msg)


def _on_connection(interface: Any, topic: Any = None) -> None:
    state.connected = True
    log.info("Device connected")
    _schedule_broadcast({"type": "status", "connected": True})


def _on_disconnect(interface: Any, topic: Any = None) -> None:
    state.connected = False
    log.warning("Device disconnected")
    _schedule_broadcast({"type": "status", "connected": False})


# ---------------------------------------------------------------------------
# Serial connection management
# ---------------------------------------------------------------------------


_subscribed = False


def connect_device(port: str | None = None) -> None:
    global _subscribed
    import meshtastic.serial_interface

    if state.interface:
        try:
            state.interface.close()
        except Exception:
            pass
        state.interface = None

    if not _subscribed:
        pub.subscribe(_on_receive, "meshtastic.receive")
        pub.subscribe(_on_connection, "meshtastic.connection.established")
        pub.subscribe(_on_disconnect, "meshtastic.connection.lost")
        _subscribed = True

    kwargs = {"devPath": port} if port else {}
    state.interface = meshtastic.serial_interface.SerialInterface(**kwargs)
    state.port = port or "auto"
    state.connected = True
    log.info(f"Connected to {state.port}")
    _schedule_broadcast({"type": "status", "connected": True})


async def _reconnect_loop() -> None:
    """Background task: reconnect on disconnect."""
    while True:
        await asyncio.sleep(5)
        if not state.connected and state.port:
            log.info("Attempting reconnect...")
            try:
                connect_device(state.port if state.port != "auto" else None)
            except Exception as e:
                log.debug(f"Reconnect failed: {e}")


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _loop
    _loop = asyncio.get_running_loop()

    import sys
    port = None
    no_serial = False
    for i, arg in enumerate(sys.argv):
        if arg == "--port" and i + 1 < len(sys.argv):
            port = sys.argv[i + 1]
        if arg == "--no-serial":
            no_serial = True

    if not no_serial:
        try:
            connect_device(port)
        except Exception as e:
            log.error(f"Could not connect to device: {e}")
            log.info("Running without device. Use --no-serial to suppress this warning.")
        asyncio.create_task(_reconnect_loop())
    else:
        log.info("Running without serial device (--no-serial mode)")

    yield

    if state.interface:
        try:
            state.interface.close()
        except Exception:
            pass


app = FastAPI(title="Mesh Bridge", lifespan=lifespan)


# ---------------------------------------------------------------------------
# REST endpoints
# ---------------------------------------------------------------------------


@app.get("/api/status")
def api_status():
    info = None
    meta = None
    if state.interface:
        info = _sanitize(getattr(state.interface, "myInfo", None))
        meta = _sanitize(getattr(state.interface, "metadata", None))
    return {"connected": state.connected, "port": state.port, "myInfo": info, "metadata": meta}


@app.get("/api/nodes")
def api_nodes():
    if not state.interface or not state.interface.nodes:
        return {"nodes": db.get_nodes()}
    now = time.time()
    nodes = []
    for node_id, node in state.interface.nodes.items():
        if not isinstance(node, dict):
            continue
        user = node.get("user") or {}
        metrics = node.get("deviceMetrics") or {}
        position = node.get("position") or {}
        last_heard = node.get("lastHeard")
        snr = node.get("snr")

        # Determine online status (heard within last 15 min)
        online = False
        if last_heard:
            online = (now - last_heard) < 900

        n = {
            "id": node_id,
            "longName": user.get("longName"),
            "shortName": user.get("shortName"),
            "hwModel": user.get("hwModel"),
            "battery": metrics.get("batteryLevel"),
            "voltage": metrics.get("voltage"),
            "lastHeard": last_heard,
            "online": online,
            "snr": snr,
            "hopsAway": node.get("hopsAway"),
            "latitude": position.get("latitude"),
            "longitude": position.get("longitude"),
            "altitude": position.get("altitude"),
            "airUtilTx": metrics.get("airUtilTx"),
            "channelUtil": metrics.get("channelUtilization"),
            "uptimeSeconds": metrics.get("uptimeSeconds"),
        }
        nodes.append(n)
        try:
            db.upsert_node(n)
        except Exception:
            pass
    return {"nodes": nodes}


@app.post("/api/scan")
async def api_scan():
    """Request node info from all known nodes (triggers NodeInfo requests)."""
    if not state.interface or not state.connected:
        return {"error": "not connected"}
    try:
        state.interface.localNode.requestConfig()
        return {"ok": True, "msg": "Config requested, nodes will respond shortly"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/set-position")
async def api_set_position(body: dict):
    """Set fixed position for this node (lat, lon in decimal degrees)."""
    if not state.interface or not state.connected:
        return {"error": "not connected"}
    lat = body.get("lat")
    lon = body.get("lon")
    alt = body.get("alt", 0)
    if lat is None or lon is None:
        return {"error": "lat and lon required"}
    try:
        state.interface.localNode.setFixedPosition(lat, lon, alt)
        db.set_config("my_lat", str(lat))
        db.set_config("my_lon", str(lon))
        return {"ok": True}
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/traceroute")
async def api_traceroute(body: dict):
    """Send traceroute to a destination node."""
    if not state.interface or not state.connected:
        return {"error": "not connected"}
    dest = body.get("to")
    if not dest:
        return {"error": "destination node id required"}
    try:
        state.interface.sendTraceRoute(dest, hopLimit=3)
        return {"ok": True, "msg": f"Traceroute sent to {dest}, watch for response"}
    except Exception as e:
        return {"error": str(e)}


@app.get("/api/my-position")
def api_my_position():
    """Get saved position for this node."""
    lat = db.get_config("my_lat")
    lon = db.get_config("my_lon")
    if lat and lon:
        return {"lat": float(lat), "lon": float(lon)}
    return {"lat": None, "lon": None}


@app.get("/api/lora-config")
def api_lora_config():
    """Get current LoRa config."""
    if not state.interface:
        return {"error": "not connected"}
    try:
        lora = state.interface.localNode.localConfig.lora
        return {
            "region": str(lora.region) if lora.region else "UNSET",
            "modemPreset": str(lora.modem_preset) if lora.modem_preset else "LONG_FAST",
            "hopLimit": lora.hop_limit,
            "txPower": lora.tx_power,
            "txEnabled": lora.tx_enabled,
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/lora-preset")
async def api_lora_preset(body: dict):
    """Change the LoRa modem preset."""
    if not state.interface or not state.connected:
        return {"error": "not connected"}
    preset = body.get("preset", "LONG_FAST")
    valid = ["SHORT_FAST", "SHORT_SLOW", "MEDIUM_FAST", "MEDIUM_SLOW",
             "LONG_FAST", "LONG_MODERATE", "LONG_SLOW", "VERY_LONG_SLOW"]
    if preset not in valid:
        return {"error": f"Invalid preset. Must be one of: {valid}"}
    try:
        from meshtastic.protobuf import config_pb2
        preset_enum = getattr(config_pb2.Config.LoRaConfig.ModemPreset, preset)
        state.interface.localNode.localConfig.lora.modem_preset = preset_enum
        state.interface.localNode.localConfig.lora.use_preset = True
        state.interface.localNode.writeConfig("lora")
        return {"ok": True, "preset": preset, "msg": "Device will reboot to apply"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/range-test")
async def api_range_test(body: dict):
    """Enable/disable range test module (sender mode)."""
    if not state.interface or not state.connected:
        return {"error": "not connected"}
    enabled = body.get("enabled", False)
    sender_interval = body.get("sender", 30)
    try:
        node = state.interface.localNode
        node.setRangeTest(enabled, sender_interval)
        return {"ok": True, "enabled": enabled, "sender": sender_interval}
    except AttributeError:
        # Fallback: use raw config set
        try:
            if enabled:
                state.interface.localNode.setConfig("range_test", {
                    "enabled": True,
                    "sender": sender_interval,
                })
            else:
                state.interface.localNode.setConfig("range_test", {
                    "enabled": False,
                    "sender": 0,
                })
            return {"ok": True, "enabled": enabled}
        except Exception as e:
            return {"error": str(e)}
    except Exception as e:
        return {"error": str(e)}


@app.get("/api/messages")
def api_messages(
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0),
    text_only: bool = Query(default=False),
    alerts_only: bool = Query(default=False),
):
    messages = db.get_messages(limit=limit, offset=offset, text_only=text_only, alerts_only=alerts_only)
    return {"messages": messages, "total": db.get_message_count()}


@app.post("/api/send")
async def api_send(body: dict):
    text = body.get("text", "").strip()
    dest = body.get("to")  # node id or None for broadcast
    channel = body.get("channel", 0)

    if not text:
        return {"error": "empty message"}
    if not state.interface or not state.connected:
        return {"error": "not connected"}

    kwargs: dict[str, Any] = {"channelIndex": channel}
    if dest:
        kwargs["destinationId"] = dest

    state.interface.sendText(text, **kwargs)
    log.info(f"Sent: {text!r} → {dest or 'broadcast'} ch={channel}")

    # Save outgoing message
    my_id = ""
    if state.interface and state.interface.myInfo:
        num = state.interface.myInfo.my_node_num
        my_id = f"!{num:08x}"
    sent_msg = {
        "ts": time.time(),
        "from": my_id,
        "fromName": "You",
        "to": dest or "broadcast",
        "channel": channel,
        "portnum": "TEXT_MESSAGE_APP",
        "text": text,
        "isAlert": _is_alert(text),
    }
    try:
        db.save_message(sent_msg)
    except Exception:
        pass

    return {"ok": True}


# ---------------------------------------------------------------------------
# WebSocket
# ---------------------------------------------------------------------------


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    state.ws_clients.add(ws)
    log.info(f"WS client connected ({len(state.ws_clients)} total)")

    await ws.send_text(json.dumps({"type": "status", "connected": state.connected}))
    for msg in state.messages[-50:]:
        await ws.send_text(json.dumps(msg))

    try:
        while True:
            data = await ws.receive_text()
            try:
                cmd = json.loads(data)
                if cmd.get("action") == "send":
                    text = cmd.get("text", "").strip()
                    if text and state.interface and state.connected:
                        dest = cmd.get("to")
                        ch = cmd.get("channel", 0)
                        kwargs: dict[str, Any] = {"channelIndex": ch}
                        if dest:
                            kwargs["destinationId"] = dest
                        state.interface.sendText(text, **kwargs)

                        my_id = ""
                        if state.interface.myInfo:
                            num = state.interface.myInfo.my_node_num
                            my_id = f"!{num:08x}"
                        try:
                            db.save_message({
                                "ts": time.time(),
                                "from": my_id,
                                "fromName": "You",
                                "to": dest or "broadcast",
                                "channel": ch,
                                "portnum": "TEXT_MESSAGE_APP",
                                "text": text,
                                "isAlert": _is_alert(text),
                            })
                        except Exception:
                            pass
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        pass
    finally:
        state.ws_clients.discard(ws)
        log.info(f"WS client disconnected ({len(state.ws_clients)} total)")


# ---------------------------------------------------------------------------
# Static files (production build — works fully offline)
# ---------------------------------------------------------------------------

import os
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_DIST = _HERE / "ui" / "dist"

if _DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=str(_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str):
        file = _DIST / full_path
        if file.is_file():
            return FileResponse(str(file))
        return FileResponse(str(_DIST / "index.html"))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=7331)
