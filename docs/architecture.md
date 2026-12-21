# Architecture

This describes Stage 1. Stage 2 changes are listed in [roadmap.md](roadmap.md#stage-2-phd2-in-the-web-app-and-a-lighter-console).

## Overview

```
 Pi touchscreen (portrait)        Phone / tablet / laptop               NINA, SGP, … (PC)
        │                                  │ HTTP + WebSocket (80)          │         │
 ┌──────┴──────────────┐    ┌──────────────┴─────────────────────┐          │         │
 │ labwc (DRM)         │    │ indica-web (Python)                │          │         │
 │  Chromium kiosk     │    │  - serves the web app (i18n)       │          │         │
 │  → console UI       │    │  - INDI client, command queues     │          │         │
 └──────┬──────────────┘    │  - PHD2 status (listen only)       │          │         │
        │ HTTP (localhost)  │  - PHD2 desktop proxy (noVNC)      │          │         │
 ┌──────┴──────────────┐    │  - backup and restore              │          │         │
 │ indica-console-api  │◄───┤                                    │          │         │
 │ (127.0.0.1 only)    │    └───┬──────────────┬─────────────┬───┘          │         │
 │ network, display,   │        │ VNC          │ events      │ INDI :7624   │ JSON-   │ Alpaca
 │ system, health,     │        │ 127.0.0.1    │ :4400       │              │ RPC     │ :11111
 │ backup, reset       │        ▼              ▼             ▼              │ :4400   │
 └─────────────────────┘  ┌─────────────────────────┐  ┌──────────────────┐ │         │
                          │ labwc (headless)        │  │ indiserver       │ │         │
                          │  PHD2 (with its GUI)  ◄─┼──┼──────────────────┼─┘         │
                          │  wayvnc                 ├─►│ device drivers   │           │
                          └─────────────────────────┘  │ indi_alpaca_     │◄──────────┘
                                                       │   server         │
                                                       └────────┬─────────┘
                                                              gear
```

- **Guiding is PHD2**, in Indica's own build (upstream plus bug fixes), running on the Pi and connected to the gear through INDI. Imaging clients such as NINA drive it over port 4400. (INDI itself has no guider; the internal guider people know from INDI setups belongs to KStars/Ekos.) Running PHD2 on the PC instead is also supported ([phd2.md](phd2.md#two-ways-to-guide)).
- **All gear goes through INDI.** NINA and other Alpaca clients reach it through INDI's `indi_alpaca_server` driver.
- **The web app controls INDI devices and the box.** For PHD2 it shows status and embeds PHD2's own desktop GUI (noVNC); full PHD2 control in the web app is Stage 2.

## Components

| Component | What it is | Runs as |
|---|---|---|
| **PHD2** | Indica's build: upstream's `master` plus bug fixes ([install.md](install.md#where-phd2-and-indi-come-from)). Normal GUI on an invisible display (`labwc` with the headless backend, PHD2 through Xwayland). Connects to the camera and mount through its INDI drivers. Driven by NINA (or similar) over port 4400; set up through the PHD2 desktop ([phd2.md](phd2.md)). | `indica-phd2.service` |
| **wayvnc** | VNC server for PHD2's invisible display, on `127.0.0.1` only. Reached from the browser through the web backend. | `indica-phd2-vnc.service` |
| **INDI server** | Official release: `indiserver` plus the profile's drivers, controlled through a FIFO so drivers can be started and stopped at runtime. | `indica-indi.service` |
| **Alpaca bridge** | INDI's `indi_alpaca_server` driver, running inside `indiserver`. Exposes the INDI devices as Alpaca devices, with Alpaca discovery, for NINA and other Alpaca clients. As of INDI 2.2.6 it serves mounts, cameras and focusers (2.2.5: mounts and cameras); filter wheels and domes are planned upstream. Its conformance problems are listed in [roadmap.md](roadmap.md#hardware-and-integration-checks-part-of-m1). | Part of `indica-indi` |
| **Web backend** | Python (FastAPI). Serves the web app; talks to INDI; listens to PHD2's events; proxies the PHD2 desktop; runs the command queues, backup and restore. | `indica-web.service` |
| **Web app** | Static single-page app served by the web backend. Responsive for desktop and mobile. Translatable. | (browser) |
| **Console API** | Python (FastAPI), bound to `127.0.0.1` only. Health checks, Wi-Fi, hotspot, display, password, reboot/shutdown/update, factory reset. | `indica-console-api.service` |
| **Console UI** | Static single-page app shown full-screen on the touchscreen by Chromium in `labwc` (Raspberry Pi OS's own Wayland compositor), in portrait. | `indica-console-display.service` |

Both Python services are one package (`backend/indica`) with two entry points, so they share the INDI and PHD2 clients.

## Ports

| Port | Service | Bound to |
|---|---|---|
| 80 | Web app and web API (HTTP, WebSocket), including the PHD2 desktop | All interfaces |
| 4400 | PHD2 JSON-RPC | All interfaces (PHD2 default), for NINA, SGP and other clients |
| 7624 | INDI server | All interfaces, so KStars/Ekos and other INDI clients can also connect |
| 11111 | Alpaca API (`indi_alpaca_server`) | All interfaces |
| 32227/udp | Alpaca discovery | All interfaces |
| 5900 | wayvnc (PHD2's display) | `127.0.0.1` only |
| 8081 | Console API | `127.0.0.1` only |

The Pi is also announced as `indica.local` over mDNS (Avahi).

## Web app features

| Area | Contents |
|---|---|
| **Dashboard** | INDI devices and their connection state, PHD2 status (state, RMS, profile, gear connected), quick links. |
| **INDI devices** | A generic property panel for every device (all INDI controls), plus purpose-built panels: mount control pad, camera with single captures and image view, focuser, filter wheel. |
| **PHD2 desktop** | PHD2's own GUI in the browser (noVNC): profiles and equipment, calibration, dark library, Guiding Assistant, drift alignment and every other PHD2 tool. |
| **Equipment** | Indica equipment profiles: INDI drivers to run, site; start and stop drivers. |
| **Settings** | Site location and time, app preferences, theme (light, dark, auto, red), language, backup and restore. |
| **Logs** | INDI and Indica service logs; PHD2 guide and debug logs (download). |

Capture sequences, autofocus, plate solving, slew-and-center, meridian flips and plate-solve polar alignment come from external clients such as NINA. Capture sequences in the web app may come later.

## Equipment profiles

An Indica **equipment profile** is what the user picks:

| Part | Contents |
|---|---|
| INDI | The drivers to start (guide camera, main camera, mount, focuser, filter wheel, …), plus `indi_alpaca_server`. |
| Site | Name, latitude, longitude, elevation. |

Switching profiles restarts indiserver's drivers with the new list. PHD2's own profiles are managed in the PHD2 desktop in Stage 1: the user creates a PHD2 profile that uses PHD2's INDI camera and mount drivers with the INDI device names of the Indica profile. (Stage 2 generates the PHD2 profile from the Indica profile.)

## Users and permissions

- A dedicated user `indica` runs PHD2, wayvnc, indiserver and both Python services. It owns PHD2's config (`~/.PHDGuidingV2`) and data folders and INDI's driver configs (`~/.indi`).
- Nothing runs as root. Privileged actions are granted narrowly:
  - polkit rules (`system/polkit/50-indica.rules`) let the `indica` group start, stop and restart only the `indica-*` units, reboot and power off, and manage NetworkManager connections. Setting the system time is still to be added.
  - A udev rule (`system/udev/90-indica-backlight.rules`) gives the `indica` group write access to `/sys/class/backlight/*/brightness`.
  - The `indica` user is in the `input` group, so the console API can wake the screen on a touch while the panel is off.
  - The kiosk (`indica-console-display`) runs labwc on tty1 in a logind session of its own (PAM service `indica-kiosk`, `system/pam/`), which gives it the seat without a login prompt or auto-login. The console API, a system service, finds labwc's Wayland socket in the same user's runtime directory (`/run/user/<uid>`, kept from boot by lingering).
  - Updates and factory reset go through root-owned helper scripts (`/usr/lib/indica/update`, `/usr/lib/indica/factory-reset`), each allowed by one sudoers line.

### Web app password

- Optional. Set, changed or removed **on the console** only (System tab), so someone on the network cannot lock the owner out.
- When set, the web app, web API and PHD2 desktop require a login (session cookie). The console itself never asks for it.
- It does **not** protect PHD2 (4400), INDI (7624) or Alpaca (11111): those protocols have no authentication, and NINA and other clients must keep working. The docs say so plainly, and suggest a separate network or the hotspot for public sites.

### What the web app can do to the system

| Action | Web app | Console |
|---|---|---|
| Shut down | ✓ (warns if PHD2 is guiding) | ✓ |
| Set the Pi's time from the browser | ✓ | — |
| Reboot | — | ✓ |
| Wi-Fi, hotspot, static IP | — | ✓ |
| Updates | — | ✓ |
| Download backup, restore backup | ✓ | — |
| Factory reset | — | ✓ |
| Set the web app password | — | ✓ |
| Restart PHD2 or INDI | — | ✓ |

The web backend performs its system actions by calling the console API on localhost.

## Command queues

Several clients can control the box at once (two phones, a laptop). To keep changes predictable, **every state-changing request from the web app goes through a queue and is applied one at a time**, in arrival order.

- **One queue per target:** one per INDI device (`indi:<device>`), plus `system`. A mount move doesn't wait behind a focuser change, but two changes to the same device never interleave. (Stage 2 adds a `phd2` queue.)
- **Reads and events are not queued.** Status, images and property updates flow freely.
- **Everyone sees the queue.** Each command gets an id and goes through *queued → running → done/failed*. Every connected client receives these updates, so users see each other's changes and why something is waiting.
- **Long operations are jobs** (exposures, focuser moves, slews, restore). A job holds its target's queue until it finishes or is cancelled. Commands for that target wait and show what they are waiting for; any client can cancel the job.
- **Stale changes are rejected.** A setting change carries the value the client last saw. If another client changed it in the meantime, the command fails with a conflict, and the client shows the new value instead of overwriting it.
- **Limits:** NINA and other external clients talk to PHD2 (4400), INDI (7624) and Alpaca (11111) directly, so their requests bypass the queues, and so does anything done in the PHD2 desktop. The web app still sees the results through INDI and PHD2 events. Changing the same device from the web app and NINA at the same time is not supported.

## Backup, restore and factory reset

**Backup and restore** (web app, Settings → Backup & restore):
- **Download** a single archive, `indica-backup-<hostname>-<date>.tar.gz`, with a manifest (Indica version, contents, checksums). Selectable contents:
  - Indica settings and equipment profiles (always)
  - PHD2 config: profiles, calibration, settings (always)
  - INDI driver configs (`~/.indi`) (always)
  - PHD2 dark libraries and defect maps (optional; can be large)
  - Network settings, including saved Wi-Fi passwords (optional, off by default, with a warning)
- **Restore** by uploading an archive. The backend checks the manifest and version, shows what will be replaced, then runs restore as a job: stop PHD2 and INDI, write the files, restart.

**Factory reset** (console, System tab):
- Hold-to-confirm, and a confirmation screen that first says "Download a backup from the web app" with a QR code to the backup page.
- Resets Indica, PHD2 and INDI settings and deletes dark libraries. Option "Keep network settings" (on by default), so the box stays reachable.
- Does not remove installed packages or change the Indica version.

## Internationalization

- The web app and console are translatable from the start; first languages are English and Traditional Chinese (zh-TW) ([tech-stack.md](tech-stack.md#internationalization)).
- The backend returns **message codes with parameters**, never user-facing text, so all translation happens in the frontends. Log files stay in English.
- Language choice: the web app follows the browser's language with a manual override; the console has a language setting on its Display tab.
- The PHD2 desktop shows PHD2's own GUI, in PHD2's language. Indica runs PHD2 in English.

## Site location and time

The mount, NINA and (in Stage 2) drift alignment need the site position and correct time. In the field the Pi often has no internet (hotspot mode) and, on a Pi 4, no real-time clock.

- When a browser connects, the web app compares the browser's clock with the Pi's and offers to set the Pi's time if they differ by more than a few seconds.
- The site location comes from the browser's geolocation (with permission), manual entry, or a GPS device through INDI (`indi_gpsd`). It is sent to the mount driver through INDI.

## Themes

Both UIs share one set of theme tokens (CSS custom properties, `packages/ui`):

| Theme | Web app | Console |
|---|---|---|
| Light | ✓ | ✓ |
| Dark | ✓ | ✓ |
| Auto (follows the device's light/dark setting) | ✓ | — |
| Red (night vision) | ✓ | ✓ |

Red theme rules: only red hues on black, no white or blue anywhere, including charts, focus rings, images and the on-screen keyboard. Images are rendered through a red tint. The PHD2 desktop, which can't be themed, is shown through a red filter. The console's red theme also lowers the backlight.

## Health checks

The console API reports a status for each service, combining systemd state with a functional probe:

| Service | systemd unit | Probe |
|---|---|---|
| PHD2 | `indica-phd2` | TCP connect to 4400 and a `get_app_state` call |
| INDI server | `indica-indi` | TCP connect to 7624 and a `getProperties` round trip; each profile driver, including `indi_alpaca_server`, reports as running |
| Web app | `indica-web` | `GET /healthz` (also reports whether the PHD2 desktop proxy reaches wayvnc) |

Statuses: **running**, **degraded** (unit active but the probe fails, or a driver is down), **stopped**, **failed**.

## Boot sequence

1. NetworkManager connects to a known Wi-Fi network, or after a timeout starts the hotspot (if auto-hotspot is enabled).
2. `indica-indi` starts indiserver with the active equipment profile's drivers and the Alpaca bridge.
3. `indica-phd2` starts PHD2 on the invisible display with its last profile, and `indica-phd2-vnc` starts wayvnc. PHD2 connects its gear when NINA or the user asks.
4. `indica-web` and `indica-console-api` start.
5. `indica-console-display` starts the console on the touchscreen.
