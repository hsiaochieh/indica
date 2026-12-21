# Installer

## Usage

```bash
# Interactive: asks for the display panel and confirms before changing the system
curl -sSL https://<owner>.github.io/indica/install.sh | bash

# Unattended
curl -sSL https://<owner>.github.io/indica/install.sh | bash -s -- --panel waveshare-4.3-dsi --yes
```

Running it again repairs or upgrades an existing install. `indica-uninstall` removes Indica and restores the boot configuration.

(The address is the project's GitHub Pages site; the final name depends on the project name.)

## Hosting

Everything is on GitHub:

| What | Where |
|---|---|
| `install.sh` and its checksum | GitHub Pages |
| apt repository (signed `Release` files and `.deb` packages) | GitHub Pages, published by CI |
| Release manifests and release notes | GitHub Releases (one per Indica release), copied into the apt repository so the update helper finds them |
| Source archives | GitHub Releases |

GitHub Pages sites have a size limit (about 1 GB) and a per-file limit (100 MB). Keeping every release for rollback makes the apt repository grow, mostly through INDI driver packages. If it gets close to the limit, prune releases older than a support window, or move the package pool to another static host and keep only the index on Pages.

## Script rules

- The whole script body is inside a `main` function called on the last line, so a partially downloaded script does nothing.
- Prompts read from `/dev/tty`, because stdin is the script itself when piped.
- Runs as the invoking user and uses `sudo` only for the steps that need it. Refuses to run as root directly.
- Idempotent: every step checks the current state first. A log goes to `/var/log/indica-install.log`.
- Publish a SHA-256 checksum next to `install.sh`, and document the download-inspect-run alternative for users who don't pipe to bash.

## Steps

1. **Preflight**
   - Board is a Raspberry Pi 4 or 5 (`/proc/device-tree/model`), 64-bit (`aarch64`), the current Raspberry Pi OS Lite release.
   - At least 2 GB RAM (warn below 4 GB), enough free disk, internet access.
   - Warn if a desktop environment is installed (it would fight over the display).
2. **Package source:** add the Indica apt repository and its signing key (`/etc/apt/keyrings`, `signed-by=`).
3. **Install packages:** write the apt pins for the latest stable release, then `apt install indica`, a meta-package that pulls in PHD2, INDI, the Indica services, `labwc`, Chromium, wayvnc, NetworkManager and Avahi.
4. **User and permissions:** create the `indica` system user and group (home `/var/lib/indica`, no login shell), add it to the `input` group (the console API wakes the screen on a touch while the panel is off) and to `video` and `render`, enable lingering, install the polkit rules, the backlight udev rule, the kiosk's PAM service and the sudoers lines for the update and factory-reset helpers.
5. **Display panel:** ask which panel is attached (or take `--panel`). Add its overlay to `/boot/firmware/config.txt` (after making a backup) and store its rotation and touch settings.
6. **Network:** set the hostname (`indica` by default), create the hotspot connection profile (`Indica-XXXX`, random password shown on the console), enable auto-hotspot.
7. **Services:** enable `indica-indi`, `indica-phd2`, `indica-phd2-vnc`, `indica-web`, `indica-console-api` and `indica-console-display`. Make the console start on boot instead of the text login on the panel: turn off auto-login (`raspi-config nonint do_boot_behaviour B1`) and disable `getty@tty1`.
8. **Finish:** print the web app URL, and offer to reboot (needed when the panel overlay changed).

## Panels

Each supported panel is a small data file (`installer/panels/<id>.conf`): `config.txt` lines per board (Pi 4, Pi 5), output name, rotation for portrait, and backlight device.

| Id | Panel | Resolution | Status |
|---|---|---|---|
| `waveshare-4.3-dsi` | Waveshare 4.3inch DSI LCD | 800 × 480 | Reference panel |
| `pi-touch-display-2` | Raspberry Pi Touch Display 2 (7") | 720 × 1280 | Planned |
| `hdmi-generic` | Any HDMI touchscreen with USB touch | varies | Planned |
| `none` | No display (web app only) | — | Supported: the console UI is not started |

Overlay names and parameters come from each vendor's documentation and are verified on real hardware before a panel is listed as supported.

**Verified so far** (2026-12-12): Waveshare 4.3inch DSI LCD on a Raspberry Pi 4 with Pi OS Lite (Debian 13).
- Detected without any `config.txt` change (`display_auto_detect=1`): output `DSI-1`, touch controller `ft5x06`, backlight `/sys/class/backlight/10-0045` (0–255).
- Portrait: `wlr-randr --output DSI-1 --transform 90`.
- Touch must be rotated separately with the libinput calibration matrix `0 -1 1 1 0 0`, set in labwc's `rc.xml` (`<libinput><device category="touch"><calibrationMatrix>`).
- Chromium will not make a window narrower than 500 px, but the panel is 480 px wide in portrait. The kiosk scales the output to 0.96 (`wlr-randr --scale`) so a 500 px window fits; Chromium still renders at scale 1, so the image is shrunk by about 4%. The Stage 2 WPE launcher has no such limit.
- Screen off: brightness 0 still glows on this panel (`rpi_touchscreen_attiny` backlight). The console powers the output down with `wlopm --off DSI-1` (DPMS, supported by labwc) and sets brightness 0; touch still works, so a tap wakes it.
- Touch sometimes does not come up at power-on (seen 2026-12-15): the `ft5x06` driver loads and the chip answers over I²C without errors, but it reports no touches. A reboot or a driver rebind does not help; another power cycle does. Check the panel's flex cables if it recurs. To test touch below the UI: `sudo evtest /dev/input/event0`.
- Kiosk compositor: labwc. `cage` always showed a mouse cursor on the touch-only panel, even with a transparent cursor theme and `cursor: none` in the page; labwc's `<mouse><hideCursor>` hides it.

## Installed files

Steps 4 and 7 already exist as `installer/setup-system.sh`, which `tools/pi-dev-deploy.sh` runs on a development Pi; the `.deb` packages and `install.sh` will take its parts over.

| Path | What |
|---|---|
| `/opt/indica/venv` | Python backend (virtual environment) |
| `/usr/share/indica/console`, `/usr/share/indica/web` | Console UI and web app builds |
| `/usr/lib/indica/kiosk` | Kiosk launcher: waits for the console API, rotates the output, runs Chromium |
| `/etc/indica/labwc/` | labwc configuration for the kiosk (`rc.xml` with the panel's touch matrix, `autostart`) |
| `/etc/indica/display.conf` | Panel settings: output, rotation, backlight, DevTools port (development). Written once, kept on upgrades |
| `/usr/lib/indica/phd2-session` | Runs inside PHD2's `labwc` session: sizes the invisible display, then starts PHD2 |
| `/etc/indica/labwc-phd2/` | labwc configuration for PHD2's display (title bars with a close button, main window maximized, no desktop menu) |
| `/usr/lib/indica/indi-session`, `/usr/lib/indica/indi-alpaca-connect` | Start indiserver with the Alpaca bridge and the configured drivers; connect the bridge |
| `/etc/indica/indi.conf` | INDI drivers to start (`INDICA_INDI_DRIVERS`; the simulators until equipment profiles exist). Written once, kept on upgrades |
| `/run/indica-indi/fifo` | indiserver's FIFO: `echo 'start <driver>' >` it to start a driver at runtime |
| `/etc/indica/phd2.conf` | Size of PHD2's invisible display (default 1280x800). Written once, kept on upgrades |
| `/run/indica-phd2/` | Runtime directory of PHD2's compositor (`wayland-0`), apart from the kiosk's `/run/user/<uid>` |
| `/var/lib/indica` | Home of the `indica` user; `console/` holds the console API's settings; PHD2's config (`.PHDGuidingV2`) |
| `/etc/systemd/system/indica-*.service` | Services (`/lib/systemd/system` once packaged) |
| `wayvnc.service`, `wayvnc-control.service` | Masked: Pi OS's own VNC server for a desktop, which the `wayvnc` package enables on all interfaces |
| `/etc/apt/keyrings/astroberry.asc`, `/etc/apt/sources.list.d/astroberry.sources`, `/etc/apt/preferences.d/indica-astroberry` | Astroberry's repository for INDI and GSC, pinned to those packages (from `system/apt/`) |
| `/etc/polkit-1/rules.d/50-indica.rules`, `/etc/udev/rules.d/90-indica-backlight.rules`, `/etc/pam.d/indica-kiosk` | Permissions |

## Packages

Everything is installed as `.deb` packages, with versions pinned per Indica release (see below).

| Package | Contents |
|---|---|
| `indica` | Meta-package |
| `indica-server` | Python backend (prebuilt virtual environment in `/opt/indica`), systemd units, polkit/udev rules, update helper |
| `indica-webui` | Static builds of the web app (with noVNC bundled) and console UI |
| `phd2` | Indica's PHD2 build: upstream's `master` plus bug fixes (below) |
| `libindi1`, `indi-bin`, `indi-3rdparty-drivers`, `gsc` | INDI core (with `indi_alpaca_server`, the Alpaca bridge), all 3rd-party drivers and the GSC star catalog, from Astroberry's repository |

### Where PHD2 and INDI come from

Debian trixie (and so Raspberry Pi OS) has no PHD2, and its INDI is 1.9.9: no `indi_alpaca_server`, and only some third-party drivers (checked 2026-12-18).

Decided (2026-12-19):
- **Astroberry's apt repository**, which [INDI recommends for Raspberry Pi OS](https://indilib.org/download/raspberry-pi.html): Raspberry Pi OS / Debian trixie, arm64. Its INDI packages are built by INDI's lead developer. It has INDI core 2.2.5 (with the Alpaca bridge), all 3rd-party drivers in one package (`indi-3rdparty-drivers`, with their SDKs in `indi-3rdparty-libs`) and the GSC catalog (`gsc`; the CCD Simulator draws its stars from it). It also has the official PHD2 2.6.14, which Indica used until 2026-12-21.
- **Only those packages come from it.** `system/apt/` holds the repository's signing key (Astroberry OS, `B9EA22DE1118CEE6F40494357E8C9FBE975B014A`, kept in this tree rather than fetched), its sources file and an apt pin (`/etc/apt/preferences.d/indica-astroberry`) that allows `libindi1`, `libindi-data`, `indi-bin`, `indi-3rdparty-drivers`, `indi-3rdparty-libs`, `gsc` and `gsc-data`, and nothing else (never its `astroberry-os*` packages, which reshape the system).
- **For releases**, the repository keeps only the latest version of each package, so it cannot serve pinned releases or rollback. The tested `.deb` files are copied into the Indica apt repository, and installs use that copy, not Astroberry.
- **Indica's own PHD2 build** (for fixes upstream has not released, and for the Stage 2 APIs): PHD2 is developed in a fork, [hsiaochieh/phd2](https://github.com/hsiaochieh/phd2) (moves to the project's organization later). It has two layers on upstream's `master`: `fixes`, bug fixes meant for upstream (one commit each, each also on its own `fix/…` branch for a pull request), and `indica`, which adds Indica-only changes that never go upstream. Each layer is rebased when the one below changes. `packaging/phd2/build.sh` builds the `.deb` from the fork at the commit pinned in `packaging/phd2/source` (or from a local checkout, `PHD2_SRC=…`, for work in progress), with PHD2's own `debian/` packaging, against Astroberry's `libindi-dev`. Versions are `<PHD2's version>+indica<n>` (e.g. `2.6.14dev1+indica2`), shown in PHD2 itself too, above Astroberry's `2.6.14-1`. The build swaps `README.txt` for `README.md` in `debian/docs` when needed: PHD2 updates its `debian/` only at releases. Installed since 2026-12-21: `phd2` is no longer in the Astroberry pin, and `setup-system.sh` installs the package that `tools/pi-dev-deploy.sh` copies to the Pi (later it comes from the Indica apt repository). PHD2's Debian packaging builds without the camera vendors' SDKs (`OPENSOURCE_ONLY`), so unlike Astroberry's build it cannot open ZWO, ToupTek, Ogma, SVBony or Player One cameras directly over USB; they connect through INDI.
- Building INDI and the official PHD2 ourselves was tried first (2026-12-18): it works but needed workarounds (PHD2's bundled INDI client against Debian's old `libindi`, a race in PHD2's parallel build) and left the 3rd-party drivers and GSC to build. That build is on the `phd2-legacy` and `indi` branches.

### Supported OS

Only the **current Raspberry Pi OS Lite (64-bit) release** at the time of each Indica release. When Raspberry Pi moves to a new OS release, the next Indica release moves with it; older OS releases get no new Indica releases.

## Releases and version pinning

An **Indica release** is a tested set of exact versions, published as a manifest:

```yaml
indica: 1.3.0
os: raspios-lite-arm64 (current release)
packages:
  indica-server: 1.3.0
  indica-webui: 1.3.0
  phd2: 2.6.14-1
  indi-bin: 2.2.5
  indi-3rdparty-drivers: 2.2.5
  # …
held:                       # Pi OS packages kept at the tested version
  - linux-image-rpi-*       # kernel: panel overlays and USB drivers
  - raspi-firmware
```

(Version numbers are placeholders.)

- **Pinning:** the installed release's manifest is turned into an apt preferences file (`/etc/apt/preferences.d/indica`, `Pin: version …`, priority 1001). A plain `apt upgrade` therefore never moves PHD2, INDI or Indica to an untested version.
- **Updating means choosing a release.** The console's update screen lists the available Indica releases (latest stable preselected, with release notes). Installing one rewrites the pins and installs exactly those versions; older releases can be chosen to roll back, which may downgrade packages.
- **Every release stays in the apt repository**, so rollback always works. (PHD2 and INDI included. INDI's tested `.deb` files are copied from Astroberry's repository, which keeps only the latest.)
- **Pi OS system updates** (security fixes for everything else) are a separate "System packages" update on the console. The kernel and firmware stay held at the release's tested versions until a newer Indica release moves them. Releases should therefore come out regularly, so held packages don't fall far behind on security fixes.

## Update and reset helpers

`/usr/lib/indica/update` (root-owned) is the only privileged update path. It has two modes:

- `update --release <version>`: fetch that release's manifest, verify its signature, rewrite the apt pins, and install exactly the listed versions (downgrades allowed).
- `update --system`: install Pi OS updates, respecting the holds.

Both stream progress as JSON lines to the console API and report whether a reboot is required. They refuse to run while PHD2 is calibrating or guiding unless forced.

`/usr/lib/indica/factory-reset` (root-owned) resets Indica, PHD2 and INDI settings and deletes dark libraries, optionally keeping network settings ([architecture.md](architecture.md#backup-restore-and-factory-reset)).
