#!/bin/sh
# Deploy the current tree to a Raspberry Pi for hands-on testing.
#
#   tools/pi-dev-deploy.sh hct@192.168.1.104
#
# Builds the console UI (in the dev container), copies it with the backend and system/ to
# ~/indica-stage on the Pi, with Indica's PHD2 package (built first if packaging/out does not have
# the version in packaging/phd2/source), then runs installer/setup-system.sh there with sudo (asks for the
# password): the real services under the indica user, as the installer will set them up.
# Chromium's DevTools port is turned on (tools/pi-kiosk-probe.py).
#
# The first run also removes the earlier development harness from the login user (user service,
# ~/.bash_profile hook, ~/.config/labwc, ~/indica).
set -eu

target="${1:?usage: $0 user@host}"
repo="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo"

echo "==> Building the console and web UIs"
docker compose run --rm dev sh -c "pnpm --filter @indica/console build && pnpm --filter @indica/web build" >/dev/null

# shellcheck source=packaging/phd2/source
. packaging/phd2/source
phd2_deb="packaging/out/phd2_${PHD2_VERSION}_arm64.deb"
[ -f "$phd2_deb" ] || packaging/phd2/build.sh

echo "==> Copying to $target:~/indica-stage"
ssh "$target" 'mkdir -p ~/indica-stage/packages'
rsync -a --delete --exclude .venv --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache \
  backend/ "$target:indica-stage/backend/"
rsync -a --delete apps/console/build/ "$target:indica-stage/console/"
rsync -a --delete apps/web/build/ "$target:indica-stage/web/"
rsync -a --delete system/ "$target:indica-stage/system/"
rsync -a --delete installer/ "$target:indica-stage/installer/"
# Only this version: remove earlier ones.
rsync -a --delete --include="$(basename "$phd2_deb")" --exclude='*' --delete-excluded \
  packaging/out/ "$target:indica-stage/packages/"

echo "==> Removing the earlier development harness (if present)"
ssh "$target" sh -s <<'REMOTE'
set -eu
if [ -f ~/.config/systemd/user/indica-console-api.service ]; then
  systemctl --user disable --now indica-console-api.service 2>/dev/null || true
  rm -f ~/.config/systemd/user/indica-console-api.service
  systemctl --user daemon-reload
fi
if grep -qs ">>> indica kiosk" ~/.bash_profile; then
  python3 - <<'PY'
import os, re
path = os.path.expanduser("~/.bash_profile")
text = re.sub(r"\n?# >>> indica kiosk.*?# <<< indica kiosk\n", "\n", open(path).read(), flags=re.S)
# The harness created this file; if nothing else is left in it, remove it, or bash keeps skipping
# ~/.profile (and with it ~/.bashrc and the coloured prompt).
if text.strip():
    open(path, "w").write(text)
else:
    os.remove(path)
PY
  # The old kiosk holds the panel; the new service needs it.
  pkill -u "$(id -u)" -x chromium 2>/dev/null || true
  pkill -u "$(id -u)" -x labwc 2>/dev/null || true
fi
if grep -qs "Indica kiosk (development)" ~/.config/labwc/rc.xml; then
  rm -f ~/.config/labwc/rc.xml ~/.config/labwc/autostart
  rmdir ~/.config/labwc 2>/dev/null || true
fi
if [ -f ~/indica/kiosk.sh ]; then
  pkill -f "indica/kiosk.sh" 2>/dev/null || true
  rm -rf ~/indica
fi
REMOTE

echo "==> Setting up the system (sudo)"
ssh -t "$target" sudo sh indica-stage/installer/setup-system.sh --dev indica-stage

echo "==> Done. Logs: journalctl -u indica-console-api -u indica-console-display"
