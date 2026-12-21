#!/bin/sh
# Set up Indica's system layer from a staged source tree. Run as root:
#
#   sudo sh installer/setup-system.sh [--dev] <stage-dir>
#
# <stage-dir> holds backend/ (Python package), console/ and web/ (UI builds), system/ and
# packages/ (Indica's PHD2 build: one phd2_*.deb from packaging/phd2/build.sh).
# INDI, its 3rd-party drivers and the GSC catalog come from Astroberry's apt repository
# (system/apt/), as INDI recommends for Raspberry Pi OS.
# Until the .deb packages exist, this does what they and install.sh will do (docs/install.md,
# steps 4 and 7): the indica user and its permissions, the backend in /opt/indica, the console UI
# in /usr/share/indica, and the services. Safe to run again: every step checks or replaces.
#
# --dev  turns on Chromium's DevTools port for tools/pi-kiosk-probe.py.
set -eu

dev=0
if [ "${1:-}" = --dev ]; then dev=1; shift; fi
stage="${1:?usage: $0 [--dev] <stage-dir>}"
stage="$(cd "$stage" && pwd)"
[ "$(id -u)" = 0 ] || { echo "run as root (sudo)" >&2; exit 1; }
for d in backend console web system; do
  [ -d "$stage/$d" ] || { echo "missing $stage/$d" >&2; exit 1; }
done
sys="$stage/system"
# Exactly one PHD2 package, so there is no doubt about which version gets installed.
set -- "$stage"/packages/phd2_*.deb
[ $# = 1 ] && [ -f "$1" ] || { echo "need exactly one $stage/packages/phd2_*.deb" >&2; exit 1; }
phd2_deb="$1"

step() { echo "==> $*"; }

step "Package sources"
# Astroberry's repository, with its key from this tree (not fetched), limited by an apt pin to
# the packages below. apt reads an armored key directly from Signed-By.
changed=0
put() {  # put <mode> <source> <target>: install only when different; note the change
  if ! cmp -s "$2" "$3"; then install -D -m "$1" "$2" "$3"; changed=1; fi
}
put 644 "$sys/apt/astroberry.asc" /etc/apt/keyrings/astroberry.asc
put 644 "$sys/apt/astroberry.sources" /etc/apt/sources.list.d/astroberry.sources
put 644 "$sys/apt/indica-astroberry.pref" /etc/apt/preferences.d/indica-astroberry

step "Packages"
pkgs="labwc chromium wlr-randr wlopm iw fonts-noto-cjk python3-venv wayvnc wl-clipboard xwayland"
astro="indi-bin libindi1 indi-3rdparty-drivers gsc"
[ "$changed" = 1 ] && apt-get update
# Install what is missing, or not at the version apt offers now (Astroberry's, by the pin).
todo=""
for p in $pkgs $astro; do
  installed=$(dpkg-query -W -f='${Version}' "$p" 2>/dev/null || true)
  [ -z "$installed" ] && { todo="$todo $p"; continue; }
  case " $astro " in *" $p "*)
    candidate=$(apt-cache policy "$p" | awk '/Candidate:/ { print $2 }')
    [ "$installed" != "$candidate" ] && todo="$todo $p" ;;
  esac
done
if [ -n "$todo" ]; then
  [ "$changed" = 1 ] || apt-get update
  # shellcheck disable=SC2086
  DEBIAN_FRONTEND=noninteractive apt-get install -y --allow-downgrades $todo
fi
# Indica's PHD2, after INDI (it needs Astroberry's libindi1).
if [ "$(dpkg-query -W -f='${Version}' phd2 2>/dev/null || true)" != "$(dpkg-deb -f "$phd2_deb" Version)" ]; then
  DEBIAN_FRONTEND=noninteractive apt-get install -y --allow-downgrades "$phd2_deb"
fi

step "User indica"
getent group indica >/dev/null || groupadd --system indica
if ! id indica >/dev/null 2>&1; then
  useradd --system --gid indica --home-dir /var/lib/indica --create-home \
    --shell /usr/sbin/nologin --comment "Indica services" indica
fi
# input: wake the screen on a touch while the panel is off. video, render: the kiosk's display.
usermod -aG input,video,render indica
# Keep the user's runtime directory (/run/user/<uid>) from boot, for services without a login.
loginctl enable-linger indica

step "Permissions"
install -m 644 "$sys/polkit/50-indica.rules" /etc/polkit-1/rules.d/50-indica.rules
install -m 644 "$sys/udev/90-indica-backlight.rules" /etc/udev/rules.d/90-indica-backlight.rules
udevadm control --reload
udevadm trigger --action=add --subsystem-match=backlight
install -m 644 "$sys/pam/indica-kiosk" /etc/pam.d/indica-kiosk

step "Backend in /opt/indica"
[ -x /opt/indica/venv/bin/python ] || python3 -m venv /opt/indica/venv
/opt/indica/venv/bin/pip install -q --upgrade pip
/opt/indica/venv/bin/pip install -q --force-reinstall --no-deps "$stage/backend"
/opt/indica/venv/bin/pip install -q "$stage/backend"

step "Console and web UIs, kiosk"
mkdir -p /usr/share/indica
for ui in console web; do
  rm -rf "/usr/share/indica/$ui.new"
  cp -R "$stage/$ui" "/usr/share/indica/$ui.new"
  rm -rf "/usr/share/indica/$ui"
  mv "/usr/share/indica/$ui.new" "/usr/share/indica/$ui"
done
install -D -m 755 "$sys/kiosk/kiosk" /usr/lib/indica/kiosk
install -D -m 644 "$sys/labwc/rc.xml" /etc/indica/labwc/rc.xml
install -D -m 644 "$sys/labwc/autostart" /etc/indica/labwc/autostart
# Panel settings are the user's: written once, kept on later runs.
[ -f /etc/indica/display.conf ] || install -m 644 "$sys/display.conf" /etc/indica/display.conf
sed -i "s/^INDICA_KIOSK_DEVTOOLS=.*/INDICA_KIOSK_DEVTOOLS=$dev/" /etc/indica/display.conf

step "INDI"
install -D -m 755 "$sys/indi/indi-session" /usr/lib/indica/indi-session
install -D -m 755 "$sys/indi/indi-alpaca-connect" /usr/lib/indica/indi-alpaca-connect
[ -f /etc/indica/indi.conf ] || install -m 644 "$sys/indi/indi.conf" /etc/indica/indi.conf

step "PHD2"
install -D -m 755 "$sys/phd2/phd2-session" /usr/lib/indica/phd2-session
install -D -m 644 "$sys/labwc-phd2/rc.xml" /etc/indica/labwc-phd2/rc.xml
install -D -m 644 "$sys/labwc-phd2/menu.xml" /etc/indica/labwc-phd2/menu.xml
[ -f /etc/indica/phd2.conf ] || install -m 644 "$sys/phd2/phd2.conf" /etc/indica/phd2.conf

step "Services"
install -m 644 "$sys/systemd/"indica-*.service /etc/systemd/system/
systemctl daemon-reload
# The console replaces the text login on the touchscreen (tty1).
if command -v raspi-config >/dev/null; then
  raspi-config nonint do_boot_behaviour B1   # console, no auto-login
fi
systemctl disable getty@tty1.service 2>/dev/null || true
systemctl enable indica-console-api.service indica-console-display.service indica-web.service
systemctl restart indica-console-api.service indica-web.service
systemctl restart indica-console-display.service
# Pi OS's wayvnc package enables its own VNC server for the desktop, on all interfaces and port
# 5900. Indica has no desktop and serves only PHD2's display, on 127.0.0.1 (indica-phd2-vnc).
for unit in wayvnc.service wayvnc-control.service; do
  if [ "$(systemctl is-enabled "$unit" 2>/dev/null)" != masked ] && systemctl cat "$unit" >/dev/null 2>&1; then
    systemctl disable --now "$unit" 2>/dev/null || true
    systemctl mask "$unit"
  fi
done
if command -v indi_alpaca_server >/dev/null; then
  systemctl enable indica-indi.service
  systemctl restart indica-indi.service
else
  echo "INDI's Alpaca bridge (indi_alpaca_server) is not installed; indica-indi stays off"
fi
if command -v phd2 >/dev/null; then
  systemctl enable indica-phd2.service indica-phd2-vnc.service
  systemctl restart indica-phd2.service indica-phd2-vnc.service
else
  echo "PHD2 is not installed; indica-phd2 stays off"
fi

step "Checking the console API"
for _ in $(seq 1 30); do
  if /opt/indica/venv/bin/python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8081/healthz')" 2>/dev/null; then
    echo "console API is up"
    exit 0
  fi
  sleep 1
done
echo "console API did not start; see: journalctl -u indica-console-api" >&2
exit 1
