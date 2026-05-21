# Mesh Bridge

Local-first communication hub for Meshtastic LoRa mesh networks. Connect your RAK4631 (or any Meshtastic device) to a Mac and get a web-based chat UI, node radar, telemetry dashboard, and message persistence — all without internet.

## Features

- **Real-time chat** — send/receive messages over LoRa mesh via WebSocket
- **Direct messages** — click a node to DM, or broadcast to all
- **Node discovery** — scan, traceroute, online/offline detection
- **Radar view** — signal-based proximity visualization
- **SQLite persistence** — messages survive reboots
- **LoRa settings UI** — change modem preset (range/speed tradeoff) from browser
- **Range test** — beacon mode for coverage mapping
- **Alert detection** — auto-highlights messages containing alert keywords (LT/EN)
- **Offline-first** — zero internet dependencies at runtime
- **Auto-start** — macOS LaunchAgent included

## Architecture

```
Browser (localhost:7331)
   ↕ WebSocket + REST
FastAPI backend (mesh_bridge.py)
   ↕ USB serial (meshtastic python lib)
RAK4631 / any Meshtastic device
   ↕ LoRa EU_868
Other mesh nodes
```

## Quick Start

```bash
# Install Python deps
pip3 install -r requirements.txt

# Install frontend deps & build
cd ui && npm install && npm run build && cd ..

# Run (auto-detects USB port)
./start.sh

# Or manually
python3 mesh_bridge.py --port /dev/cu.usbmodem1101
```

Open **http://localhost:7331**

## Project Structure

```
├── mesh_bridge.py          # FastAPI backend — serial bridge + WebSocket + REST API
├── db.py                   # SQLite persistence (messages, nodes, config)
├── start.sh                # Single-command launcher (offline, auto-detect port)
├── requirements.txt        # Python dependencies
├── com.mesh-bridge.plist   # macOS LaunchAgent for auto-start
├── ui/                     # React + TypeScript + Tailwind frontend
│   ├── src/
│   │   ├── App.tsx
│   │   ├── hooks/useMesh.ts
│   │   ├── components/
│   │   │   ├── Chat.tsx
│   │   │   ├── NodeList.tsx
│   │   │   ├── NodeMap.tsx
│   │   │   ├── SendForm.tsx
│   │   │   ├── StatusBadge.tsx
│   │   │   └── LoRaSettings.tsx
│   │   └── types/mesh.ts
│   ├── vite.config.ts
│   └── package.json
└── scripts/
    ├── probe.py            # CLI device probe
    ├── list_ports.py       # Find USB serial ports
    └── setup_alert_channel.py  # Configure LT-ALERT channel
```

## API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/status` | GET | Device connection info |
| `/api/nodes` | GET | All mesh nodes with telemetry |
| `/api/messages` | GET | Message history (supports ?limit, ?text_only, ?alerts_only) |
| `/api/send` | POST | Send text message `{"text": "...", "to": "!nodeId"}` |
| `/api/scan` | POST | Request node info refresh |
| `/api/traceroute` | POST | Trace path to node `{"to": "!nodeId"}` |
| `/api/set-position` | POST | Set fixed GPS position `{"lat": 54.68, "lon": 25.28}` |
| `/api/lora-config` | GET | Current LoRa settings |
| `/api/lora-preset` | POST | Change modem preset `{"preset": "LONG_SLOW"}` |
| `/api/range-test` | POST | Toggle range test beacon `{"enabled": true}` |
| `/ws` | WebSocket | Real-time message stream |

## macOS Auto-Start

```bash
cp com.mesh-bridge.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.mesh-bridge.plist
# Logs: tail -f /tmp/mesh-bridge.log
```

## Device Info

| Field | Value |
|-------|-------|
| Hardware | RAK4631 |
| Firmware | 2.6.4 |
| Region | EU_868 |
| Frequency | 869.4–869.65 MHz |
| Duty cycle | 10% hourly |
| Default channel | LongFast (PSK: default) |

## Development

```bash
# Backend (port 7331)
python3 mesh_bridge.py --port /dev/cu.usbmodem1101

# Frontend dev server (port 3000, proxies to backend)
cd ui && npm run dev

# Run without device (UI development)
python3 mesh_bridge.py --no-serial
```

## License

MIT
