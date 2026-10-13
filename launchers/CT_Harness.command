#!/bin/bash
# Double-click to start CT_Harness and open it in the browser (macOS).
cd "$(dirname "$0")/.." || exit 1
URL=http://127.0.0.1:8321

stop() { echo; echo "$1"; read -r -n1 -p "Press any key to close this window."; exit 1; }

docker info >/dev/null 2>&1 || stop "Docker is not running. Start Docker Desktop, wait until it is ready, then double-click this file again."
echo "Starting CT_Harness…"
docker compose up -d || stop "CT_Harness could not start. The lines above say why."
for _ in $(seq 1 60); do
  curl -sf "$URL/api/health" >/dev/null && { open "$URL"; exit 0; }
  sleep 1
done
stop "CT_Harness started but did not answer within a minute. Run 'docker compose logs' in this folder to see why."
