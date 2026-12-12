# Console UI

The console runs full-screen on the Pi's touchscreen, in portrait, from boot. It is for looking after the box itself: are the services up, which network am I on, how do I reach the web app, and reboot/shutdown/update. Astronomy controls live in the web app.

Detailed design (exact layouts, states, copy) happens in a separate session. This document fixes the tab structure and the content of each tab.

Design target: **480 × 800** portrait (the reference 4.3" panel rotated). Must still work at 320 × 480 (3.5") and scale up to 7" panels. Touch rules are in [tech-stack.md](tech-stack.md#console-ui).

## Tab structure

Five functions, four tabs:

| Tab | Functions | Why grouped this way |
|---|---|---|
| **Status** (home) | Health checks of PHD2, INDI and the web app, with restart buttons; how to open the web app; system vitals | What you look at most: "is everything running, and how do I connect?" |
| **Network** | Wi-Fi connect, current IP, static IP, hotspot | One place for everything about reaching the box. |
| **Display** | Theme (light, dark, red), brightness, screen timeout, language | Used at night with cold hands; must be one tap away. |
| **System** | Reboot, shutdown, update (choose a release), web app password, factory reset, **About** (versions) | Rare, deliberate actions. About is read-only and rarely visited, so it sits at the bottom of System rather than taking a fifth tab. |

A fifth **About** tab is easy to add if preferred; five tabs still fit at 480 px (96 px each) but get tight at 320 px.

### Global elements

- **Header bar** (every tab): name, connection icon (Wi-Fi strength, hotspot or Ethernet), clock, and a **night-mode button** that switches to the red theme in one tap from anywhere.
- **Bottom tab bar:** icon + label; the Status tab shows a red dot when any service is not running.
- **Toasts** at the top for results ("PHD2 restarted", "Connected to HomeWiFi").

## Status tab

```
┌──────────────────────────────────────────┐
│ Indica            ▂▄▆ HomeWiFi  21:42  ☾ │  header; ☾ = night mode
├──────────────────────────────────────────┤
│ ┌──────────────────────────────────────┐ │
│ │ ▓▓▓▓▓▓▓  Open the web app            │ │
│ │ ▓ QR  ▓  http://192.168.1.42         │ │  QR encodes the URL
│ │ ▓▓▓▓▓▓▓  http://indica.local         │ │
│ └──────────────────────────────────────┘ │
│                                          │
│ ┌──────────────────────────────────────┐ │
│ │ ● PHD2                     Running   │ │  green dot
│ │   Guiding · RMS 0.62″                │ │  live detail line
│ └──────────────────────────────────────┘ │
│ ┌──────────────────────────────────────┐ │
│ │ ● INDI server              Failed    │ │  red dot
│ │   Exited 2 min ago                   │ │
│ │ ┌──────────────────────────────────┐ │ │
│ │ │           ↻  Restart             │ │ │  shown when not running
│ │ └──────────────────────────────────┘ │ │
│ └──────────────────────────────────────┘ │
│ ┌──────────────────────────────────────┐ │
│ │ ● Web app                  Running   │ │
│ │   2 clients connected                │ │
│ └──────────────────────────────────────┘ │
│                                          │
│  CPU 41°C   Load 0.8   RAM 1.9/4 GB      │  system vitals
│  Disk 12/58 GB   Up 3 h 12 min           │
├──────────────────────────────────────────┤
│ [Status]   Network    Display    System  │
└──────────────────────────────────────────┘
```

- **Service cards** show status (Running, Degraded, Stopped, Failed; see [architecture.md](architecture.md#health-checks)) and one live detail line:
  - PHD2: app state (Stopped, Looping, Calibrating, Guiding, Paused) and RMS while guiding. PHD2 is driven by NINA and set up in the web app's PHD2 desktop ([phd2.md](phd2.md)); the console only monitors and restarts it.
  - INDI: number of drivers running (including the Alpaca bridge for NINA), or the failing driver.
  - Web app: number of connected clients.
- **Restart** appears as a large button when a service is not running. When it is running, tap the card to expand it: uptime, version, last log lines, and a secondary Restart (with confirmation, and a warning if PHD2 is guiding).
- **Web app card:** the QR code points to the current IP. In hotspot mode it alternates with the hotspot's Wi-Fi QR (see Network).

## Network tab

```
┌──────────────────────────────────────────┐
│ Indica            ▂▄▆ HomeWiFi  21:42  ☾ │
├──────────────────────────────────────────┤
│ CONNECTED                                │
│ ┌──────────────────────────────────────┐ │
│ │ ▂▄▆ HomeWiFi                  Wi-Fi  │ │
│ │ IP 192.168.1.42 (DHCP)               │ │
│ │ Gateway 192.168.1.1                  │ │
│ │ [ IP settings ]        [ Disconnect ]│ │
│ └──────────────────────────────────────┘ │
│                                          │
│ WI-FI NETWORKS                   ↻ Scan  │
│ ┌──────────────────────────────────────┐ │
│ │ ▂▄▆ HomeWiFi             ✓ saved   › │ │
│ │ ▂▄_ Observatory          🔒        › │ │
│ │ ▂__ Neighbour-5G         🔒        › │ │
│ └──────────────────────────────────────┘ │
│                                          │
│ HOTSPOT                                  │
│ ┌──────────────────────────────────────┐ │
│ │ Hotspot                      [  OFF ]│ │
│ │ Auto when no known network   [  ON  ]│ │
│ │ Name: Indica-3F2A                 ›  │ │
│ └──────────────────────────────────────┘ │
├──────────────────────────────────────────┤
│  Status   [Network]   Display    System  │
└──────────────────────────────────────────┘
```

Sub-screens (slide in from the right, with a back button):

**Connect to a network**
```
┌──────────────────────────────────────────┐
│ ‹ Back        Observatory                │
├──────────────────────────────────────────┤
│ Password                                 │
│ ┌────────────────────────────────┐ ┌───┐ │
│ │ ••••••••                       │ │ 👁 │ │  show/hide
│ └────────────────────────────────┘ └───┘ │
│ [✓] Connect automatically                │
│ ┌──────────────────────────────────────┐ │
│ │              Connect                 │ │
│ └──────────────────────────────────────┘ │
├──────────────────────────────────────────┤
│  q  w  e  r  t  y  u  i  o  p            │  on-screen keyboard
│   a  s  d  f  g  h  j  k  l              │  (fills the bottom half)
│ ⇧  z  x  c  v  b  n  m  ⌫                │
│ 123   ␣ space            Done            │
└──────────────────────────────────────────┘
```

**IP settings** (per connection, Wi-Fi or Ethernet)
- Segmented control: **Automatic (DHCP)** | **Static**.
- Static fields: IP address, prefix length (default 24), gateway, DNS. Each field uses a numeric keypad with a `.` key; invalid input is flagged inline.
- Save applies the change and shows a toast with the new IP. A warning explains that browsers connected to the old IP will disconnect.

**Hotspot settings**
- Network name and password (on-screen keyboard; password minimum 8 characters).
- Two QR codes: one to join the hotspot (Wi-Fi QR format), one to open the web app (`http://10.42.0.1`).
- Note that turning the hotspot on disconnects the Wi-Fi client: the Pi's radio does one or the other.

Behavior:
- **Auto hotspot:** at boot, if no saved network connects within a timeout (e.g. 45 s), the hotspot starts. The Status tab then shows the hotspot QR codes.
- Ethernet, when connected, appears as its own card under CONNECTED, with its own IP settings.
- Backend: NetworkManager (`nmcli` or its D-Bus API) through the console API.

## Display tab

```
┌──────────────────────────────────────────┐
│ Indica            ▂▄▆ HomeWiFi  21:42  ☾ │
├──────────────────────────────────────────┤
│ THEME                                    │
│ ┌────────────┬────────────┬────────────┐ │
│ │   ☀ Light  │   ☾ Dark   │   ● Red    │ │  segmented control
│ └────────────┴────────────┴────────────┘ │
│ Red keeps your night vision. It also     │
│ limits the brightness.                   │
│                                          │
│ BRIGHTNESS                               │
│ ┌────┐ ━━━━━━━━━━━━●────────── ┌────┐    │
│ │ −  │          60 %           │ +  │    │  slider + large steppers
│ └────┘                         └────┘    │
│                                          │
│ SCREEN TIMEOUT                           │
│ ┌────────┬────────┬────────┬───────────┐ │
│ │ Never  │ 1 min  │ 5 min  │  15 min   │ │
│ └────────┴────────┴────────┴───────────┘ │
│ Tap the screen to wake it.               │
│                                          │
│ ORIENTATION                              │
│ ┌──────────────────┬───────────────────┐ │
│ │    Portrait      │  Portrait (flip)  │ │  for upside-down mounting
│ └──────────────────┴───────────────────┘ │
│                                          │
│ LANGUAGE                                 │
│ ┌──────────────────────────────────────┐ │
│ │ English                            › │ │  opens a list
│ └──────────────────────────────────────┘ │
├──────────────────────────────────────────┤
│  Status    Network   [Display]   System  │
└──────────────────────────────────────────┘
```

- Theme and brightness apply immediately, without a Save button.
- The red theme has its own remembered brightness (usually low), so switching back to dark restores the previous level.
- Brightness uses the panel's backlight device when available, otherwise a software dimming layer. Brightness never goes to 0 from the slider, so the screen can't be turned dark by accident; the timeout handles screen-off.
- The first tap on a sleeping screen only wakes it; it doesn't trigger the control under the finger.
- **Language** lists each language in its own name (English, Deutsch, 日本語, …). It changes the console only; the web app follows each browser's language. Fonts for all supported scripts ship with Indica, because the kiosk has no internet fonts.

## System tab

```
┌──────────────────────────────────────────┐
│ Indica            ▂▄▆ HomeWiFi  21:42  ☾ │
├──────────────────────────────────────────┤
│ POWER                                    │
│ ┌──────────────────┐ ┌─────────────────┐ │
│ │   ↻  Restart     │ │  ⏻  Shut down   │ │  hold 2 s to confirm
│ └──────────────────┘ └─────────────────┘ │
│                                          │
│ UPDATES                                  │
│ ┌──────────────────────────────────────┐ │
│ │ Indica release     1.2.0 installed   │ │
│ │ 1.3.0 available (stable)          ›  │ │  opens the release list
│ │ System packages    14 updates     ›  │ │
│ │ Last checked: today 18:05 [Check now]│ │
│ └──────────────────────────────────────┘ │
│                                          │
│ WEB APP ACCESS                           │
│ ┌──────────────────────────────────────┐ │
│ │ Password            Not set       ›  │ │
│ └──────────────────────────────────────┘ │
│                                          │
│ ABOUT                                    │
│ ┌──────────────────────────────────────┐ │
│ │ Indica                       1.2.0   │ │
│ │ PHD2                         2.6.13  │ │
│ │ INDI server                  2.1.1   │ │
│ │ Raspberry Pi OS · Pi 5 · 8 GB        │ │
│ └──────────────────────────────────────┘ │
│                                          │
│ [        Factory reset…               ]  │  plain text button, bottom
├──────────────────────────────────────────┤
│  Status    Network    Display   [System] │
└──────────────────────────────────────────┘
```

(Version numbers are placeholders.)

- **Restart / Shut down:** hold-to-confirm (a fill animation over 2 s), so a brushed screen does nothing. If PHD2 is guiding, a confirm sheet warns first. After shut down the screen shows "Safe to unplug when the green light stops blinking".
- **Updates** ([install.md](install.md#releases-and-version-pinning)):
  - **Indica release** opens a list of releases: version, date, channel (stable), and what it contains (PHD2, INDI and Indica versions) with release notes. The latest stable is preselected; older releases are listed for rollback and marked as such. Installing a release installs exactly its pinned versions.
  - **System packages** installs Pi OS updates; the kernel and firmware stay at the release's tested versions.
  - Checking needs internet; in hotspot mode the card says so instead.
  - Installing opens a full-screen progress view with a scrolling log and a step list (download, install, restart services). The screen stays awake during the update.
  - Blocked while PHD2 is calibrating or guiding, with an explanation.
  - If a reboot is needed, the result screen offers Restart now / Later.
- **Web app access:**
  - Set, change or remove the web app password, with the on-screen keyboard (enter twice; minimum length 8).
  - Shows a note that the password protects the web app only, not PHD2, INDI or Alpaca connections from NINA and similar apps.
  - Changing or removing it signs out all browsers.
- **About:** versions of Indica, PHD2 and INDI server, plus OS, board, RAM and hostname. Tap and hold to show a diagnostics summary as a QR code, for bug reports (no clipboard on the kiosk).
- **Factory reset:** deliberately small and at the bottom. It opens a full screen that:
  1. Says what is erased: Indica, PHD2 and INDI settings, equipment profiles, dark libraries.
  2. Tells the user to **download a backup from the web app first**, with a QR code to the web app's Backup & restore page.
  3. Offers **Keep network settings** (on by default), so the box stays reachable.
  4. Resets with hold-to-confirm, then restarts the services.

## Open points for the detailed design session

- Exact visual style: card density, typography scale, icon set details.
- Red-theme palette values and minimum contrast.
- On-screen keyboard layouts (symbols page for passwords, layouts per language).
- Lock screen or PIN for System and Network actions on the console, if the box is used at public star parties.
- Whether the Status tab should also show a small guide graph when PHD2 is guiding.
