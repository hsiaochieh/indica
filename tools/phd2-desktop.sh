#!/bin/sh
# Show PHD2's desktop in your browser during development, before the web app exists.
#
#   tools/phd2-desktop.sh hct@192.168.1.104
#   open http://localhost:6090/vnc.html?autoconnect=1&resize=scale
#
# Tunnels the Pi's wayvnc (127.0.0.1:5900, indica-phd2-vnc.service) over SSH to this machine's
# localhost:15900, and runs noVNC with websockify in a local container on localhost:6090
# (INDICA_NOVNC_PORT to change it).
# Nothing is exposed on the network and nothing changes on the Pi. Ctrl-C stops both.
# The web app replaces this with its own noVNC page and WebSocket proxy (docs/phd2.md).
set -eu

target="${1:?usage: $0 user@host}"
local_vnc=15900
web="${INDICA_NOVNC_PORT:-6090}"
image=indica-novnc

if ! docker image inspect "$image" >/dev/null 2>&1; then
  echo "==> Building the noVNC image (once)"
  docker build -q -t "$image" - <<'EOF' >/dev/null
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends novnc websockify \
    && rm -rf /var/lib/apt/lists/*
EOF
fi

for port in "$local_vnc" "$web"; do
  if nc -z 127.0.0.1 "$port" 2>/dev/null; then
    echo "localhost:$port is already in use (by another VNC tunnel or noVNC?)" >&2
    exit 1
  fi
done

echo "==> Tunnel: localhost:$local_vnc -> $target 127.0.0.1:5900"
ssh -N -o ExitOnForwardFailure=yes -L "127.0.0.1:$local_vnc:127.0.0.1:5900" "$target" &
tunnel=$!
container=""
cleanup() {
  kill "$tunnel" 2>/dev/null || true
  [ -n "$container" ] && docker rm -f "$container" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM
sleep 2
kill -0 "$tunnel" 2>/dev/null || { echo "SSH tunnel failed" >&2; exit 1; }

echo "==> noVNC: http://localhost:$web/vnc.html?autoconnect=1&resize=scale"
container=$(docker run -d --rm -p "127.0.0.1:$web:6080" "$image" \
  websockify --web /usr/share/novnc 6080 "host.docker.internal:$local_vnc")
docker logs -f "$container"
