# PHD2 workarounds (reference for Stage 2)

> **Not built in Stage 1.** Stage 1 runs PHD2 on the Pi (Indica's build: upstream plus bug fixes, same API), driven by NINA and set up through its desktop GUI in the browser ([phd2.md](phd2.md)). This document records how a web app could control an **unmodified** PHD2 through its JSON-RPC API and work around the features that API lacks.
>
> It remains useful in Stage 2:
> - Sections 5 (Guiding Assistant), 6.2 (drift alignment), 7 (live view) and 8 (coordination rules) describe behavior and maths that the Stage 2 web app reuses, whatever API it is built on.
> - Sections 3 and 4 (config-file editing, dark library) are the fallback if the PHD2 changes planned for Stage 2 land late.
> - Section 1 (PHD2 on an invisible display) is used in Stage 1 as-is.

Source references (`file.cpp:line`) are to the PHD2 source tree ([OpenPHDGuiding/phd2](https://github.com/OpenPHDGuiding/phd2)), master as of December 2026. PHD2 runs with its normal GUI on an invisible display. A separate web app drives it over the existing JSON-RPC API and fills the gaps itself.

## Hardware and OS

- Raspberry Pi 4 or 5 running **Raspberry Pi OS Lite** (no desktop environment).
- A 3.5"–7" touchscreen; reference: Waveshare 4.3inch DSI LCD (see [install.md](install.md#panels)).
- All gear through INDI. PHD2 uses its INDI camera and mount drivers; it never uses its native SDK drivers or Alpaca in Indica.

## Scope

**In scope**
- Running PHD2 in the background with its GUI on a virtual display.
- A web app that controls PHD2 over JSON-RPC (port 4400) and adds what the API does not cover: profiles and gear selection, settings, dark library, Guiding Assistant, polar alignment and a live guide-camera view.

**Out of scope**
- The touch-screen console (reboot, shutdown, Wi-Fi settings, …). It is unrelated to PHD2; see [console-ui.md](console-ui.md).
- The web app's own INDI control of the mount, main camera, focuser and so on, and external clients (NINA over Alpaca and PHD2's port 4400). This document covers only how that control has to coordinate with PHD2.

## Overview

```
 DSI touch screen                     Browser (phone / tablet / laptop)
        │                                        │ HTTP + WebSocket
 ┌──────┴────────┐                    ┌──────────┴───────────────────────┐
 │ labwc (DRM)   │                    │ Web app backend (on the Pi)      │
 │  console      │                    │  - JSON-RPC client → PHD2 :4400  │
 └───────────────┘                    │  - INDI client                   │
                                      │  - edits PHD2 config / darks     │
 ┌────────────────────────────┐       │  - drift alignment, GA           │
 │ labwc (headless backend)   │◄──────┤  - live view from save_image     │
 │  PHD2 (normal GUI)         │ 4400  └──────────┬───────────────────────┘
 │  wayvnc (optional)         │                  │
 └─────────────┬──────────────┘                  │
               │ INDI                            │ INDI
               └──────────────►  indiserver  ◄───┘ ──► gear
```

## 1. Display: two compositors

Only one compositor can own the DSI panel, and PHD2 never needs to be on it, so PHD2 gets its own virtual display.

| Service | Runs | Purpose |
|---|---|---|
| `indica-console-display.service` | `labwc` + Chromium kiosk on the DSI panel (DRM backend) | The always-on touch console. |
| `indica-phd2.service` | `labwc --session phd2` with `WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1`, PHD2 as an X11 app (`GDK_BACKEND=x11`) through Xwayland | PHD2's GUI on an invisible display. |
| `wayvnc` (optional) | Attached to the PHD2 compositor | Escape hatch: view and click PHD2's GUI from a laptop for recovery. |

- PHD2 cannot cover the console or take its focus, and each side restarts independently.
- An equivalent alternative for the PHD2 side is `Xvfb` + `x11vnc` with `GDK_BACKEND=x11`. The X11 backend is the better-tested one for wxGTK. Pick it if wxGTK misbehaves on Wayland.
- Both services run as the same non-root user. The PHD2 service needs `XDG_RUNTIME_DIR` set; enable lingering (`loginctl enable-linger <user>`) so the user runtime directory exists at boot.

Sketch of `indica-phd2.service`. The working units are in `system/systemd/` (`indica-phd2.service`, `indica-phd2-vnc.service`), verified on a Pi 4 (2026-12-18): labwc's headless backend with the pixman renderer, the display sized with `wlr-randr --custom-mode` before PHD2 starts, and a runtime directory of its own (`/run/indica-phd2`) so its Wayland socket never mixes with the kiosk's. Two changes from this sketch came from testing: PHD2 runs as an X11 app through Xwayland, because with wxGTK on native Wayland dialogs ignored their close button and PHD2 crashed when closing Advanced Settings; and labwc replaces cage, because cage draws no title bars for X11 windows, leaving dialogs without a close button (some PHD2 dialogs have no Cancel).

```ini
[Unit]
Description=PHD2 on a virtual display
After=network-online.target indi.service

[Service]
User=indica
Environment=XDG_RUNTIME_DIR=/run/user/1000
Environment=WLR_BACKENDS=headless
Environment=WLR_LIBINPUT_NO_DEVICES=1
ExecStart=/usr/bin/cage -- /usr/bin/phd2
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

The web app needs to stop and start `indica-phd2.service` (for config edits and dark-library reloads). Grant only that through a narrow polkit rule or `sudoers` entry. Do not run the web app as root.

## 2. What the existing API covers

JSON-RPC 2.0 over TCP, one JSON object per line ending in `\r\n`. PHD2 also pushes events to every client: `AppState`, `LoopingExposures`, `StarSelected`, `GuideStep`, `StarLost`, `SettleDone`, `Calibrating`, `CalibrationComplete` and others.

The existing methods cover runtime control:
- `get_profiles`/`set_profile`, `get_connected`/`set_connected` (connects the gear already set in the profile), `get_current_equipment`
- `loop`, `stop_capture`, `find_star`, `guide`, `dither`, `get_settling`, `set_paused`, `guide_pulse`
- `get_exposure`/`set_exposure`, lock position and lock shift, `get_algo_param`/`set_algo_param`, Dec guide mode, `set_guide_output_enabled`
- `get_calibration_data`, `clear_calibration`, `flip_calibration`
- `capture_single_frame`, `save_image`, `get_star_image`, subframes, binning, cooler, `export_config_settings`

The web app covers the rest, as described in the following sections.

## 3. Profiles, gear selection and settings

The API cannot select drivers, create profiles or change most Advanced-dialog settings. The web app edits PHD2's config file directly.

- **Location:** on Linux, PHD2 uses `wxFileConfig`, a plain-text INI file at `~/.PHDGuidingV2` (instance 2 and up: `~/.PHDGuidingV2-instance<N>`; see `phdconfig.cpp:234`). Profiles live under `/profile/<id>/…`.
- **PHD2 must be stopped while the file is edited.** It keeps the config in memory and overwrites the file on exit.
- **Change cycle:**
  1. `systemctl stop phd2`
  2. Edit the INI file.
  3. `systemctl start phd2`
  4. Wait for the API, then call `set_profile` and `set_connected`.
- **Learning the keys:** call `export_config_settings`, or diff the file before and after a change made in the GUI over VNC.
- **No Profile Wizard:** the web app writes all profile keys itself, including the derived ones. Port the small calculations from `GetCalibrationStepSize` and `UpdatePixelScale`: the calibration step from focal length, pixel size, binning, guide speed and declination.
- **Gear:** PHD2's INDI camera and mount drivers, with the INDI server address and device names written into the profile. Then connecting never opens a device chooser. The Indica equipment profile generates these keys ([architecture.md](architecture.md#equipment-profiles)).
- **Compatibility:** this depends on PHD2's internal config layout. Check `ConfigVersion` and retest after each PHD2 upgrade.

## 4. Dark library

PHD2's dark capture is GUI-only, so the web app captures darks itself.

1. Stop guiding and looping in PHD2, then stop `indica-phd2.service`: the guide camera must not be used by two clients at once.
2. Ask the user to cover the scope (web app prompt).
3. Capture N darks per exposure duration through INDI, and combine each set (mean or median).
4. Write `PHD2_dark_lib_<profileId>.fit` (or `PHD2_dark_lib_<instance>_<profileId>.fit` for instance 2 and up) in PHD2's `darks_defects` folder (`myframe.cpp:2576-2589`). Copy PHD2's own layout: one 16-bit image per exposure, with the exposure in the header. Generate one file with PHD2 over VNC first and use it as the reference.
5. Make sure the profile's dark-library settings are enabled, then start `indica-phd2.service`.

The defect map (bad-pixel map) is harder to replicate. Build it in PHD2 over VNC if needed, or skip it.

## 5. Guiding Assistant

Mostly doable with the existing API:
- Call `set_guide_output_enabled false` and start guiding. PHD2 then measures star motion without correcting it.
- Collect `GuideStep` events (`RADistanceRaw`, `DECDistanceRaw`, `Time`, `StarMass`, `SNR`) and compute the same statistics: RMS, peak, drift rate, polar-alignment error estimate from Dec drift, and RA peak-to-peak.
- Turn the results into recommendations (exposure, minimum move, Dec mode) and apply them with `set_algo_param`, or through the config file.
- Re-enable guide output at the end, also if the job fails or is cancelled.

The backlash test needs PHD2's own tool. Run it over VNC if needed.

## 6. Polar alignment

PHD2's polar alignment tools (Static PA, Polar Drift and Drift Align) are GUI-only.

| Method | Where | Notes |
|---|---|---|
| **Drift alignment** (6.2) | Indica web app | PHD2's Drift Align tool, rebuilt on the JSON-RPC API. Needs only PHD2 guiding; no solver and no pole visibility needed, and it measures the actual drift that matters for guiding. 10–30+ minutes. |
| **Three-point plate-solve** (6.1) | External client, e.g. NINA's Three Point Polar Alignment plugin | Fast (minutes). Uses the main camera and mount over Alpaca, and NINA's own plate solver on the PC. |

### 6.1 Plate-solve polar alignment: through NINA

Decided: Indica does no plate solving in Stage 1. Clients like NINA solve on the PC and reach the gear through the Alpaca bridge (`indi_alpaca_server`).

Before plate-solve polar alignment from NINA:
- Stop PHD2 guiding (`stop_capture`) from the web app or NINA, because the routine rotates the RA axis.
- The camera and mount used by NINA must be exposed by the Alpaca bridge in the active equipment profile.

### 6.2 Drift alignment (PHD2's Drift Align tool, on the web)

The web app reproduces PHD2's Drift Align tool (`drift_tool.cpp`) with the existing API: PHD2 guides RA only, the web app measures the Dec drift and computes the error, and draws the same "polar alignment circle" on the live view (section 7).

**How PHD2's tool works** (the behavior to reproduce)
- Two phases: **Azimuth** (star near the meridian and the celestial equator) and **Altitude** (star near the equator, low in the east or west).
- Each phase alternates two modes:
  - **Drift:** guide in RA only, with Dec guiding off (`Scope::StartDecDrift` sets the Dec guide mode to `Off`). Fit a trend line to the Dec offsets and turn its slope into a polar alignment error.
  - **Adjust:** stop guiding but keep looping, put the lock position where the star has drifted to, and draw a circle around it whose radius is the error. The user turns the azimuth or altitude knob until the star sits on the edge of the circle, then starts Drift again to check.
- Repeat until the drift is small enough, then switch phase. Usually one or two rounds of Azimuth → Altitude → Azimuth.

**API mapping**

| Step | How the web app does it |
|---|---|
| Preconditions | `get_connected` (camera and mount), `get_calibrated`. If not calibrated, calibrate first (`guide` with `recalibrate: true`, near the target position). |
| Slew to the phase position | Through INDI. PHD2's defaults, as hour-angle offset and Dec: Azimuth HA 0°, Dec 0°; Altitude 65° from the meridian, Dec 0°. Before slewing, `stop_capture`. Without GoTo, ask the user to point there by hand. |
| Start Drift | Save the current Dec guide mode (`get_dec_guide_mode`), then `set_dec_guide_mode "Off"`. `loop`, `find_star`, `guide`, and wait for `SettleDone`. Clear the drift samples. |
| Collect samples | From each `GuideStep`: `Time` and `DECDistanceRaw` (pixels, along the mount's Dec axis). Convert to arcseconds with `get_pixel_scale`. Ignore steps flagged with a non-zero `ErrorCode` and pause on `StarLost`. |
| Compute the error | See the formulas below. Update the number and the circle on every new step, and show a trend chart of Dec against time. |
| Start Adjust | `loop` (PHD2 drops from guiding to looping and keeps exposing). Record the star's last position as the circle centre: the lock position plus `dx`/`dy` from the last `GuideStep`, or `find_star`. Draw the circle on the live view, centred there, with the radius from the last Drift. |
| Back to Drift | `find_star`, `guide`, wait for `SettleDone`, and start a new sample set. |
| Finish or cancel | `set_dec_guide_mode` back to the saved mode. Always do this, also on error and on web app restart (see below). |

**Formulas** (from `graph.cpp:1526-1548` and `drift_tool.cpp:744-795`)

Let `pixelScale` be the arcseconds per pixel, `δ` the scope's Dec, `φ` the site latitude and `h` the hour-angle offset.

1. **Error from drift** (Barrett, "Determining Polar Axis Alignment Accuracy"):
   - Fit a least-squares line to Dec offset (arcsec) against time over the samples in this Drift.
   - `ddec` = slope × time span, in arcseconds, and `dt` = time span, in minutes.
   - `err_arcmin = 3.82 × ddec / (dt × cos δ)`
   - Only valid for `|δ| ≤ 60°`. If the mount can't report Dec, PHD2 assumes `δ = 0`.
2. **Circle radius in pixels:** `radius_px = |err_arcmin| × 60 / pixelScale × correction`, where `correction` depends on the phase and the scope position:
   - **Azimuth:** `correction = cos(alt) / cos(δ)`, with `alt = 90° − φ + δ` (the star's altitude on the meridian). Use 1 if `|δ| > 60°`.
   - **Altitude:** `correction = sqrt(1 + cos²δ × (cos²h − 1)) / |sin h|` if `|h| > 15°`, otherwise 1.
   - If the site latitude is unknown, use `correction = 1`. PHD2 then draws the circle dotted to show it is uncorrected.
3. **Quality hints:** show the sample count and time span, and an R² or residual RMS for the trend line. A few minutes of drift at the guide exposure rate gives a stable estimate; seeing and periodic error make short runs noisy.

**Which way to turn.** PHD2 doesn't tell the user the direction: the circle shows how far the star must move, and the user finds the direction by watching the star. The web app can do the same. Optionally it can also suggest a direction from the sign of the drift, the phase, east or west, and the hemisphere. Check that suggestion against PHD2's behavior on a real mount before relying on it, because the sign of `DECDistanceRaw` depends on the calibration.

**Safety and cleanup**
- `set_dec_guide_mode` changes the profile setting, not just the session. Persist "drift session active, original Dec mode = X" in the web app's state. Restore the original mode on finish, on cancel, and when the web app or PHD2 restarts after a crash.
- Turn subframes off in the profile used for alignment (section 3). The star moves a long way during Adjust, and the live view needs the full frame.
- During Adjust the star may leave PHD2's search box, and PHD2 may report `StarLost`. That doesn't matter: the circle and the live view belong to the web app, and Drift re-selects the star with `find_star`.
- Keep RA guiding on during Drift. RA tracking errors otherwise smear the star and can move it out of the search box. They don't affect the Dec measurement.

## 7. Live guide-camera view with `save_image`

Yes, this works. `save_image` (`event_server.cpp:1358`) writes the guider's current frame as a 16-bit FITS file to a temporary file in PHD2's data folder and returns `{"filename": …}`. The web app runs on the same Pi, so it can read that path.

**Pipeline**
1. Subscribe to frame events: `LoopingExposures` (looping), `GuideStep` (guiding) and `StarLost`. Each carries a `Frame` number, so skip numbers you have already handled.
2. On a new frame, call `save_image`.
3. Read the FITS file, **delete it immediately**, stretch it (auto-stretch from the median and MAD), downsample it to the client's size, and encode it as JPEG or WebP.
4. Push it to the browser over WebSocket, with the frame number.
5. Draw overlays in the browser from API data: lock position (`get_lock_position`), star position (lock position plus `dx`/`dy` from `GuideStep`), and search region (`get_search_region`).

**Rate and latency.** One image per guide exposure (typically 1–4 s). Latency is the exposure time plus a few hundred milliseconds for save, read and encode. That is fine for framing, star selection and polar alignment, but it is not video.

**Things to handle**
- **Files pile up:** if the web app crashes between save and delete, temporary files accumulate. On startup, delete leftover `save_image_*` files.
- **SD-card wear:** a full guide frame is a few MB, written every exposure (for a 2-megapixel camera at 2 s, roughly 7 GB per hour). Prefer RAM: mount a `tmpfs` on PHD2's data folder (`wxStandardPaths::GetUserLocalDataDir()`, check the exact path on the Pi), and symlink its `darks_defects` subfolder to persistent storage so the dark library survives reboots. Or put the data folder on a USB SSD.
- **Subframes:** with subframes enabled, only the area around the guide star is refreshed. Turn subframes off when the full live view matters (`get_use_subframes`, and the profile setting).
- **Processed image:** the saved frame is the guider's current image, after any dark and defect-map correction. That's good for display.
- **Main-loop cost:** each `save_image` writes the file on PHD2's main thread (tens of ms on a Pi). It adds a little latency to guiding, which is negligible at normal exposure times. Skip frames if the browser can't keep up, rather than queueing `save_image` calls.

For a single star thumbnail, `get_star_image` (base64 in the JSON response) is cheaper and needs no files.

## 8. Coordination rules for shared gear

- **The guide camera belongs to PHD2.** The web app never opens it while PHD2 runs, and the Alpaca bridge should not expose it to NINA (check whether `indi_alpaca_server` can exclude a device; if not, document it). The web app uses `save_image` for pixels, and stops `indica-phd2.service` for dark capture.
- **The mount is shared.** PHD2 sends guide pulses; the web app slews.
  - Before a slew: `stop_capture` (or `set_paused` with full pause).
  - After a slew: `loop`, `find_star`, then `guide` with settle parameters, and wait for `SettleDone`.
  - After a meridian flip, PHD2 flips the calibration if the mount reports pier side. Otherwise call `flip_calibration` or recalibrate.
- **Dithering** goes through PHD2 (`dither`). Wait for `SettleDone` before starting the next main-camera exposure.
- **NINA and other external clients** control PHD2 on port 4400 and the gear through Alpaca, bypassing the web app's command queues ([architecture.md](architecture.md#command-queues)). The rules above apply to them too, and NINA already follows them (it stops guiding before slews and waits for settling after dithers). Avoid changing the same thing from the web app and NINA at the same time.

## 9. Robustness

- **Modal dialogs.** Most PHD2 alerts are a non-modal info bar and block nothing. A few are modal: the first-run Profile Wizard, some `wxMessageBox`es, and device choosers in some drivers. The API keeps answering while a dialog is open (wx runs a nested event loop), but whatever triggered the dialog waits.
  - Always start PHD2 with a valid, complete profile, so the wizard never opens.
  - Use INDI drivers configured by device name (section 3).
  - Watchdog: if `AppState` stops progressing after a command, tell the user and suggest VNC.
- **Startup.** After `systemctl start phd2`, poll the TCP port until it accepts connections, then `set_profile` and `set_connected`.
- **Reconnect.** On API disconnect, reconnect with backoff, then resync with `get_app_state`, `get_connected` and `get_lock_position`.
- **Upgrades.** Pin the PHD2 version. After each upgrade, recheck the config keys, the dark-library format and the API methods the web app uses.

## 10. Backend stack

Moved to [tech-stack.md](tech-stack.md#backend).

## 11. Optional upstream PRs

These remove the fragile parts. Each is much smaller than Phase 1 of the headless plan:

| PR | Replaces |
|---|---|
| Generic `get_setting`/`set_setting` (by config key) | Editing the config file with PHD2 stopped. |
| `create_profile` / `clone_profile` with gear fields | Hand-written profiles and the wizard calculations. |
| A dark-library capture method with progress events | The web app's own dark capture and FITS writing. |
| A "no modal dialogs" option for unattended use (take the default answer, log it, emit an event) | VNC recovery from blocked dialogs. |
| A configurable `save_image` directory, or an in-memory preview method | The tmpfs mount and temp-file handling. |

They correspond to pieces of Phases 2–5 of the headless plan.
