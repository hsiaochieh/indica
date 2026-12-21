# PHD2 in Stage 1

In Stage 1 Indica runs **its own build of PHD2** on the Pi: upstream's `master` plus bug fixes that upstream has not released, with the same GUI and API ([install.md](install.md#where-phd2-and-indi-come-from)). The web app does not control it. Guiding is driven by an imaging client such as NINA over PHD2's own JSON-RPC port, and PHD2 is set up through its normal desktop GUI, shown in the browser. Full PHD2 control in the web app comes in Stage 2, on top of APIs added to that build ([roadmap.md](roadmap.md#stage-2-phd2-in-the-web-app-and-a-lighter-console)).

## Two ways to guide

| Option | How it works | Guide frames travel | Status |
|---|---|---|---|
| **A. PHD2 on the Pi** (default) | PHD2 runs on the Pi, connected to the guide camera and mount through the local INDI server. NINA's PHD2 guider connects to it over the network (host = the Pi, port 4400). | Inside the Pi only | Installed and managed by Indica |
| **B. PHD2 on the PC** | PHD2 runs next to NINA on the PC and reaches the guide camera and mount over Alpaca, through INDI's `indi_alpaca_server`. | Over the network (Wi-Fi), every exposure | Supported and documented; nothing to install on the Pi |

Option A is the default because guiding keeps running when the Wi-Fi link stalls or drops, and only small control messages cross the network. With option B, a 2-megapixel guide frame (about 4 MB) crosses the network every 1–4 s, and guide pulses go through a longer chain (PHD2 → Alpaca → `indi_alpaca_server` → INDI driver → mount).

For option B on Windows, PHD2 reaches Alpaca devices through the ASCOM Platform (6.5 and later can use Alpaca devices from any ASCOM program). PHD2's own Alpaca camera and mount drivers were added to PHD2 in July 2026 (PR #1454); check that the PHD2 release in use includes them before relying on them.

Users of option A should stop PHD2 on the Pi (or leave it disconnected from the gear) when using option B, so the two don't compete for the same guide camera.

## How PHD2 runs on the Pi

- **Service:** `indica-phd2.service` runs PHD2 with its normal GUI on an invisible display: `labwc` with the wlroots headless backend, PHD2 through Xwayland, so its windows have title bars and close buttons. The draft unit and the reasoning are in [phd2-workarounds.md §1](phd2-workarounds.md#1-display-two-compositors).
- **Display size:** the invisible display is set to a laptop-like size (for example 1280 × 800), so PHD2's windows and dialogs fit when viewed in the browser.
- **Profiles:** PHD2 starts with its last-used profile. Its camera and mount must be PHD2's **INDI** drivers, pointing at the local INDI server (`localhost:7624`) and the device names of the active Indica equipment profile.
- **Connecting gear:** PHD2 does not connect to the gear by itself at start-up. NINA (or the user, in the PHD2 desktop) connects it; NINA's PHD2 guider can ask PHD2 to connect its equipment.
- **Cameras:** through INDI only. Indica's build leaves out the camera vendors' SDKs, so ZWO, ToupTek, Ogma, SVBony and Player One cameras cannot be opened directly over USB.
- **Instance:** one PHD2 instance (port 4400). The service removes PHD2's lock file (`/var/lib/indica/phd2.1`) before each start: one left by a power loss can stop PHD2 from starting ("PHD2 instance 1 is already running").
- **Version:** PHD2 shows Indica's full version, for example `2.6.14dev1+indica2`. In the API's `Version` event the part after `2.6.14` is in `PHDSubver`.

## PHD2 desktop in the browser

PHD2 is set up through its own GUI: first-time profile and equipment, calibration settings, dark library, Guiding Assistant, drift alignment and other tools.

```
 Browser ── HTTPS/WS ──► indica-web ── TCP ──► wayvnc (127.0.0.1:5900) ──► PHD2's invisible display
          (noVNC page)   (WebSocket proxy,
                          login if a password is set)
```

- The web app has a **PHD2 desktop** page that embeds **noVNC**, a VNC client that runs in the browser. No VNC app is needed on the phone or laptop.
- `wayvnc` listens on **127.0.0.1 only**. The web backend bridges the browser's WebSocket to it, so the PHD2 desktop is protected by the web app password, and VNC is never exposed on the network.
- The page is best used on a laptop or tablet. On a phone it works for quick actions (for example answering a dialog), with pinch-zoom.
- **Copy and paste:** Ctrl+V (or Cmd+V) on PHD2's picture pastes the device's text into PHD2's selected field, or the text copied in PHD2 if that is newer. The clipboard button opens a panel with the same for phones, and a Copy button for text copied or selected in PHD2. Over plain HTTP, browsers do not let a page write the device's clipboard by itself, so copying out always takes that button.
  - Out of PHD2 the text comes over VNC, to every browser that has the desktop open. Into PHD2 it goes through the web backend (`PUT /api/phd2/clipboard`, `wl-copy`): wayvnc also takes over the primary selection, which makes PHD2 drop its text selection, so a paste would add to the selected text instead of replacing it.
- Only one person should operate the desktop at a time; the page shows how many viewers are connected.

## What the web app and console show about PHD2

Read-only status, from PHD2's JSON-RPC events. No commands except as listed:

| Where | Shows | Actions |
|---|---|---|
| Console, Status tab | PHD2 service health; app state (Stopped, Looping, Calibrating, Guiding, Paused) and RMS while guiding | Restart the service |
| Web app, Dashboard | App state, RMS, current profile, whether the gear is connected | Open the PHD2 desktop |
| Web app, Shut down | Warns if PHD2 is calibrating or guiding | — |

The web backend connects to port 4400 like any other client, but only listens. It does not send guiding commands in Stage 1, so it cannot interfere with NINA.

## Working with NINA

- In NINA's guider settings, choose PHD2 and set the host to the Pi's address (or `indica.local`) and port 4400.
- NINA handles guiding start and stop around slews, dithering, settling and meridian flips; it follows PHD2's usual rules ([phd2-workarounds.md §8](phd2-workarounds.md#8-coordination-rules-for-shared-gear)).
- NINA cannot start PHD2 on a remote machine. On Indica, PHD2 is always running as a service; if it isn't, restart it from the console.
- NINA reaches the main camera, mount, focuser and filter wheel over Alpaca. The guide camera belongs to PHD2 and should not be used by NINA at the same time.

## Modal dialogs

PHD2 occasionally opens a modal dialog (for example on first run, or some connection errors). The API keeps answering, but whatever triggered the dialog waits. In Stage 1 the answer is simply the PHD2 desktop: the dashboard shows "PHD2 may be waiting for input" when PHD2's state stops changing after a command from a client, with a button to open the desktop.

## What moves to Stage 2

Everything that needs workarounds with PHD2's current API ([phd2-workarounds.md](phd2-workarounds.md)) is not built in Stage 1:

- PHD2 control, live view, guide graph and settings in the web app
- PHD2 profiles generated from Indica equipment profiles
- Dark library, Guiding Assistant and drift alignment in the web app

In Stage 2 these are built on APIs added to Indica's PHD2 build instead.
