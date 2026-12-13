#!/bin/bash
# Double-click on macOS to launch eMouseAtlas Global 3D Studio (100% Offline Ready)
cd "$(dirname "$0")"
PORT=8765

# Check if already running on port 8765
if lsof -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then
  echo "eMouseAtlas 3D Studio is already running on http://127.0.0.1:$PORT"
  open "http://127.0.0.1:$PORT"
  exit 0
fi

echo "Starting eMouseAtlas 3D Studio (Offline Ready) on http://127.0.0.1:$PORT ..."
(sleep 1.2 && open "http://127.0.0.1:$PORT") &
python3 server.py --port $PORT
