#!/bin/bash
# Mesh Bridge — single-command launcher (works offline)
# Usage: ./start.sh
#        ./start.sh --port /dev/cu.usbmodem1101

set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

PORT="${1:-}"
ARGS=""
if [ "$PORT" = "--port" ] && [ -n "$2" ]; then
    ARGS="--port $2"
elif [ -z "$PORT" ]; then
    # Auto-detect USB port
    USB_PORT=$(ls /dev/cu.usbmodem* 2>/dev/null | head -1)
    if [ -n "$USB_PORT" ]; then
        ARGS="--port $USB_PORT"
        echo "Auto-detected device: $USB_PORT"
    fi
fi

# Build frontend if not already built
if [ ! -d "ui/dist" ]; then
    echo "Building frontend..."
    cd ui && npm run build && cd ..
fi

echo "Starting Mesh Bridge on http://localhost:7331"
echo "Press Ctrl+C to stop"
echo ""

exec python3 mesh_bridge.py $ARGS
