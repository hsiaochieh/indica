#!/bin/sh
# Deploy the console (simulated backend) to a Raspberry Pi for hands-on testing.
#
#   tools/pi-dev-deploy.sh hct@192.168.1.104
#
# What it does, without sudo:
#   - builds the console UI (in the dev container) and copies it and the backend to ~/indica on the Pi
#   - installs the backend into ~/indica/venv
#   - installs a user systemd service for the console API (127.0.0.1:8081, simulated backend)
#   - installs ~/indica/kiosk.sh and a ~/.bash_profile hook that starts the kiosk on tty1
#   - writes ~/indica/setup-root.sh for the steps that need sudo (packages, console auto-login)
#
# This is a development harness, not the real installer.
set -eu

target="${1:?usage: $0 user@host}"
repo="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo"

echo "==> Building the console UI"
docker compose run --rm dev pnpm --filter @indica/console build >/dev/null

echo "==> Copying to $target:~/indica"
ssh "$target" 'mkdir -p ~/indica/state ~/.config/systemd/user'
rsync -a --delete --exclude .venv --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache \
  backend/ "$target:indica/backend/"
rsync -a --delete apps/console/build/ "$target:indica/console/"
rsync -a --delete system/ "$target:indica/system/"

echo "==> Installing on the Pi"
ssh "$target" sh -s <<'REMOTE'
set -eu
cd ~/indica

[ -d venv ] || python3 -m venv venv
venv/bin/pip install -q --upgrade pip
venv/bin/pip install -q --force-reinstall --no-deps ./backend
venv/bin/pip install -q ./backend

cat > ~/.config/systemd/user/indica-console-api.service <<'EOF'
[Unit]
Description=Indica console API (development)

[Service]
Environment=INDICA_BACKEND=linux
Environment=INDICA_CONSOLE_STATIC=%h/indica/console
Environment=INDICA_STATE_DIR=%h/indica/state
ExecStart=%h/indica/venv/bin/indica-console-api
Restart=on-failure

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now indica-console-api.service
systemctl --user restart indica-console-api.service

cat > kiosk.sh <<'EOF'
#!/bin/sh
# Runs inside the kiosk compositor (labwc autostart; cage as fallback): wait for the console API,
# rotate to portrait, then show the console. Chromium is restarted if it exits.
# Development only: Chromium's DevTools port 9222 listens on the Pi's localhost (tools/pi-kiosk-probe.py).

# Exactly one kiosk: stop loops and Chromium left over from an earlier compositor session, or a new
# Chromium would hand its page to the old one ("Opening in existing browser session") and exit.
for pid in $(pgrep -f "indica/kiosk.sh"); do
  [ "$pid" != "$$" ] && kill "$pid" 2>/dev/null
done
pkill -x chromium 2>/dev/null && sleep 2

for i in $(seq 1 30); do
  python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8081/healthz')" 2>/dev/null && break
  sleep 1
done
wlr-randr --output DSI-1 --transform "${INDICA_ROTATION:-90}" || true

# Chromium will not make a window narrower than 500 px. On narrower screens (480 px in portrait
# on an 800x480 panel) scale the output so it is 500 logical px wide.
mode=$(wlr-randr | awk '/current/ { print $1; exit }')   # e.g. 800x480
w=${mode%x*}; h=${mode#*x}
short=$(( w < h ? w : h ))
if [ "$short" -lt 500 ]; then
  wlr-randr --output DSI-1 --scale "$(awk "BEGIN { printf \"%.4f\", $short / 500 }")" || true
fi

# Restart Chromium if it exits, for as long as this compositor session lives.
while [ -S "${XDG_RUNTIME_DIR}/${WAYLAND_DISPLAY:-wayland-0}" ]; do
  chromium --kiosk --ozone-platform=wayland --noerrdialogs --disable-infobars --no-first-run \
    --password-store=basic --disable-pinch --overscroll-history-navigation=0 \
    --disable-features=Translate --check-for-update-interval=31536000 \
    --remote-debugging-port=9222 \
    'http://127.0.0.1:8081/status?kiosk'
  sleep 1
done
EOF
chmod +x kiosk.sh

# Remove the transparent-cursor workaround used with cage (only the files this script created).
rm -rf ~/.local/share/icons/indica-blank ~/.icons/indica-blank
[ -L ~/.icons/default ] && rm -f ~/.icons/default
if grep -qs "Inherits=indica-blank" ~/.local/share/icons/default/index.theme; then
  rm -rf ~/.local/share/icons/default
fi

# labwc kiosk configuration.
mkdir -p ~/.config/labwc
cat > ~/.config/labwc/rc.xml <<'EOF'
<?xml version="1.0"?>
<!-- Indica kiosk (development). See labwc-config(5). -->
<labwc_config>
  <mouse>
    <!-- Hide the cursor when idle; on the touch-only panel it stays hidden. -->
    <hideCursor>yes</hideCursor>
    <hideCursorDelay>1000</hideCursorDelay>
  </mouse>
  <touch deviceName="" mapToOutput="DSI-1" mouseEmulation="no" />
  <libinput>
    <!-- The panel's touch controller reports landscape coordinates; rotate them to match the
         portrait screen (wlr-randr transform 90 on the Waveshare 4.3" DSI LCD). -->
    <device category="touch">
      <calibrationMatrix>0 -1 1 1 0 0</calibrationMatrix>
    </device>
  </libinput>
  <windowRules>
    <windowRule identifier="*" serverDecoration="no" />
  </windowRules>
</labwc_config>
EOF
cat > ~/.config/labwc/autostart <<'EOF'
~/indica/kiosk.sh >>~/indica/kiosk.log 2>&1 &
EOF

# Start the kiosk compositor when logged in on tty1 (the touchscreen). Replaces earlier versions.
python3 - <<'PY'
import os, re
path = os.path.expanduser("~/.bash_profile")
text = open(path).read() if os.path.exists(path) else ""
text = re.sub(r"\n?# >>> indica kiosk.*?# <<< indica kiosk\n", "\n", text, flags=re.S)
text = re.sub(r"\n?# indica kiosk \(development\).*?\nfi\n", "\n", text, flags=re.S)
block = """
# >>> indica kiosk (development): show the console on the touchscreen when logged in on tty1.
[ -f ~/.bashrc ] && . ~/.bashrc
if [ "$(tty)" = "/dev/tty1" ]; then
  : > ~/indica/kiosk.log
  if command -v labwc >/dev/null; then
    exec labwc 2>>~/indica/kiosk.log
  elif command -v cage >/dev/null; then
    exec cage -- ~/indica/kiosk.sh 2>>~/indica/kiosk.log
  fi
fi
# <<< indica kiosk
"""
open(path, "w").write(text.rstrip("\n") + "\n" + block)
PY

cat > setup-root.sh <<'EOF'
#!/bin/sh
# One-time steps that need sudo. Run: sudo sh ~/indica/setup-root.sh
set -eu
apt-get update
apt-get install -y labwc chromium wlr-randr wlopm iw fonts-noto-cjk
# Log in automatically on the touchscreen's console (tty1), which starts the kiosk.
raspi-config nonint do_boot_behaviour B2
# Keep the user's services (the console API) running without a login session.
loginctl enable-linger "${SUDO_USER:-hct}"
# Let the console API control the network, power and Indica services (see system/polkit/).
getent group indica >/dev/null || groupadd --system indica
usermod -aG indica "${SUDO_USER:-hct}"
# Read touches, to wake the screen while the panel is off (Chromium gets no input then).
usermod -aG input "${SUDO_USER:-hct}"
install -m 644 "$(dirname "$0")/system/polkit/50-indica.rules" /etc/polkit-1/rules.d/50-indica.rules
echo "Done. Reboot to start the kiosk: sudo reboot"
EOF

cat > touch-rotation.sh <<'EOF'
#!/bin/sh
# Only needed with the cage fallback: labwc rotates touch itself (rc.xml calibrationMatrix).
# Rotate touch input to match the portrait screen. Run: sudo sh ~/indica/touch-rotation.sh [ccw|cw|none]
# ccw is right for the Waveshare 4.3" DSI LCD on a Pi 4 with the screen rotated by wlr-randr transform 90.
# The panel's touch controller reports landscape coordinates; libinput rotates them with a
# calibration matrix (applies to the ft5x06 touch controller of the Waveshare DSI panels).
set -eu
case "${1:-ccw}" in
  cw)   matrix="0 1 0 -1 0 1" ;;   # UI rotated clockwise on the panel
  ccw)  matrix="0 -1 1 1 0 0" ;;   # UI rotated counter-clockwise
  none) rm -f /etc/udev/rules.d/99-indica-touch.rules; matrix="" ;;
  *) echo "usage: $0 cw|ccw|none" >&2; exit 2 ;;
esac
if [ -n "$matrix" ]; then
  echo "ACTION==\"add|change\", KERNEL==\"event[0-9]*\", ATTRS{name}==\"*ft5x06*\", ENV{LIBINPUT_CALIBRATION_MATRIX}=\"$matrix\"" \
    > /etc/udev/rules.d/99-indica-touch.rules
fi
udevadm control --reload
udevadm trigger --action=change --subsystem-match=input
udevadm settle
# Restart the kiosk so the compositor picks up the new calibration.
pkill -x chromium || true
echo "Touch rotation: ${1:-ccw}. The kiosk restarts in a few seconds."
EOF

python3 - <<'PY'
import json, time, urllib.request
for _ in range(30):
    try:
        status = json.load(urllib.request.urlopen("http://127.0.0.1:8081/api/status"))
        print("console API is up:", ", ".join(f"{s['id']} {s['state']}" for s in status["services"]))
        break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit("console API did not start; see: journalctl --user -u indica-console-api")
PY

# Restart the kiosk so it loads the new UI and config: when the compositor exits, tty1 logs in
# again automatically and starts a fresh kiosk.
pkill -f "indica/kiosk.sh" 2>/dev/null
pkill -x chromium 2>/dev/null
{ pkill -x labwc || pkill -x cage; } 2>/dev/null && echo "kiosk restarted" || true
REMOTE

echo "==> Done."
echo "    First time only, run the sudo steps:  ssh -t $target sudo sh indica/setup-root.sh && ssh -t $target sudo reboot"
echo "    Later deploys restart the kiosk automatically."
