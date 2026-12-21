# Roadmap

## Stage 1: device hub with PHD2, web app and console

Goal: a single-command install that turns a Pi with a touchscreen into a box that:
- runs INDI for all gear, and exposes it to NINA and other clients over Alpaca;
- runs PHD2 on the Pi (Indica's build: upstream plus bug fixes, no new features), driven by NINA over port 4400 and set up through its own GUI in the browser ([phd2.md](phd2.md));
- has a web app for INDI devices and the box itself, and a console on the touchscreen.

The web app does **not** control PHD2 in Stage 1; it shows its status and embeds its desktop. That avoids all the workarounds PHD2's current API would need ([phd2-workarounds.md](phd2-workarounds.md)).

### Milestones

| # | Milestone | Done when |
|---|---|---|
| M0 | **Repository and CI** | Monorepo builds (pnpm workspace, Python package with `uv`); lint and tests run in CI; arm64 build job for packages. |
| M1 | **System layer** | systemd units; indiserver with FIFO control and the Alpaca bridge; PHD2 on an invisible display (headless labwc) with wayvnc on localhost; polkit/udev rules. A Pi boots into running services with no UI; NINA guides through PHD2 on the Pi and reaches the gear over Alpaca. Hardware checks below are done. |
| M2 | **Installer and releases** | `install.sh` sets up a fresh Pi OS Lite on Pi 4 and Pi 5 with the reference panel; re-running is safe. Release manifests, apt pinning, update and factory-reset helpers. |
| M3 | **Console** | All four tabs ([console-ui.md](console-ui.md)): health and restart, Wi-Fi, static IP, hotspot with auto-fallback, theme, brightness and language, reboot/shutdown, release-based updates, web app password, factory reset, versions. |
| M4 | **Web app core** | Dashboard, INDI generic property panels, mount pad, camera with single captures and image view, focuser and filter wheel panels, PHD2 status, PHD2 desktop (noVNC), themes, i18n (English, zh-TW), command queues, optional login, shutdown and set-time. |
| M5 | **Equipment, settings, backup** | Equipment profiles (INDI drivers + site), INDI driver management, site and time, backup download and restore, logs. |
| M6 | **Release** | Hardware test matrix (Pi 4, Pi 5, reference panel, no panel), NINA test plan for both guiding options, user docs (including how to set up a PHD2 profile on INDI), signed apt repo, versioned release. |

M3 and M4 can run in parallel once M1 is done.

### Hardware and integration checks (part of M1)

1. The Waveshare 4.3inch DSI LCD's boot configuration on Pi 4 and Pi 5. *Pi 4: done, auto-detected ([install.md](install.md#panels)).*
2. Portrait rotation, with touch input following the rotated screen. *Pi 4: done; touch needs its own libinput calibration matrix.*
3. Brightness through the panel's backlight device, or the software dimming fallback.
4. PHD2 on the invisible display (headless labwc, originally planned with `cage`) as a service (the draft unit in [phd2-workarounds.md §1](phd2-workarounds.md#1-display-two-compositors)), at a usable resolution (for example 1280 × 800). *Pi 4: done (PHD2 2.6.14, 1280 × 800, JSON-RPC on 4400; about 120 MB). Through JSON-RPC as NINA drives it, PHD2 connects to the INDI CCD and Telescope Simulators, selects a star, calibrates, guides and settles (2026-12-19). The CCD Simulator needs its `SCOPE_INFO` focal length set (it draws GSC stars only then) and stars of at least PHD2's minimum HFD (1.5 px): 800 mm with its 5.2 µm pixels and 3.5″ seeing works; 240 mm makes stars under a pixel.*
5. wayvnc on that display, bound to localhost, and noVNC through the web backend's WebSocket proxy, on a laptop and a phone. *Pi 4: wayvnc on 127.0.0.1:5900; the web app's PHD2 desktop page (noVNC through `indica-web`'s WebSocket proxy) works in Chromium on a laptop-size and a phone-size screen (2026-12-19). On a phone in portrait PHD2's 1280 × 800 display is too small to use: landscape or full screen. noVNC warns that it needs a secure context (HTTPS) and may misbehave without one; not seen yet. Real phones still to try.*
6. Hotspot and auto-fallback with the Pi 4 and Pi 5 Wi-Fi. *Pi 4: hotspot on/off and connected-device list done; auto-fallback not yet tried on hardware.*
7. Memory use with everything running on a 2 GB board.
8. `indipyclient`, or our own small INDI client.
9. Pi OS's PHD2 and INDI packages: which drivers are missing, and whether `indi_alpaca_server` is included. *Done: Pi OS has no PHD2, and its INDI (1.9.9) has no Alpaca bridge; INDI comes from Astroberry's repository, with all 3rd-party drivers, and PHD2 is Indica's own build since 2026-12-21 ([install.md](install.md#where-phd2-and-indi-come-from)).*
10. NINA against `indi_alpaca_server`: mount, camera, focuser, filter wheel, discovery; and whether a device (the guide camera) can be left out. *Pi 4, simulators, ConformU (`tools/alpaca-conform.py`): the bridge answers on 11111 and to discovery on UDP 32227, but is not ready for NINA. The camera does not connect through Alpaca and stays in Download after an image; the telescope lacks mandatory members (`CanFindHome`, `CanSetPark`, …) and answers "not implemented" with HTTP 400. INDI 2.2.5 (Astroberry) also serves no focuser and numbers devices across types (telescope 1, camera 2); 2.2.6 fixes those two. Filter wheels and domes are not bridged yet (planned upstream). NINA not tried yet.*
11. NINA's PHD2 guider against PHD2 on the Pi (option A): connect, start/stop guiding, dither and settle, meridian flip, and connecting PHD2's equipment from NINA.
12. PHD2 on a PC through Alpaca (option B): through ASCOM Platform on Windows, and with PHD2's own Alpaca drivers if the release includes them. Guiding over the Pi's hotspot at a realistic distance.

### Design rule for Stage 2

Stage 1 code is written so that Stage 2 can add PHD2 control without reworking it:

- The PHD2 client in the backend is a full JSON-RPC client from the start; Stage 1 only uses it for events.
- The command queue design already allows a `phd2` target.
- At connect time the backend probes PHD2's capabilities (an API-version or capabilities method). Without it (an official PHD2, or Indica's Stage 1 build) the web app keeps the Stage 1 behavior (status and desktop); with it, PHD2 control is enabled. The version string does not decide this. Users can therefore run the official PHD2 after Stage 2.

## Stage 2: PHD2 in the web app and a lighter console

Goals:
- Full PHD2 control in the web app, built on APIs added to Indica's PHD2 build, so phone-only guiding works without NINA.
- Replace Chromium on the touchscreen with a lighter WPEPlatform launcher.

### PHD2 build: approach

1. **Upstream first.** Propose each change to the PHD2 project as a small, separate pull request:
   1. API version and capabilities method (lets the backend detect everything below).
   2. Generic settings get/set over JSON-RPC.
   3. Profile create/clone/delete with gear fields.
   4. An unattended mode: no modal dialogs, defaults taken and reported as events.
   5. A frame stream or in-memory preview method, for the live view.
   6. Dark library and defect map capture as API jobs with progress events.
2. **Carry patches until merged.** Indica builds PHD2 from its fork, a pinned commit of upstream's `master` plus the patch series, and ships it as the `phd2` package with an Indica version suffix. *In place since 2026-12-21, with bug fixes only (`packaging/phd2/`, [install.md](install.md#where-phd2-and-indi-come-from)); the build still has to move into CI.* Users can switch back to an official build.
3. **Headless mode.** Longer term, the `phd2 --headless` design (no wx GUI initialized, `wxAppConsole` event loop) from the PHD2 headless plan. This removes the invisible display. It is a large refactor, so it only happens with buy-in from the PHD2 maintainers.

### PHD2 in the web app

Built on the APIs above, with designs from [phd2-workarounds.md](phd2-workarounds.md) where they still apply:

| Feature | Notes |
|---|---|
| PHD2 control | Loop, auto-select or tap-to-select a star, calibrate, guide, stop, dither, pause; exposure, algorithm and Dec mode settings. Through the `phd2` command queue. |
| Live view and guide graph | Frame stream with lock position, star and search-box overlays; uPlot guide graph and stats. |
| Profiles from equipment profiles | The Indica equipment profile generates the PHD2 profile (INDI camera and mount, device names, focal length, pixel size, calibration step). |
| Settings | Generated forms from PHD2's settings API. |
| Tools | Dark library and defect map (PHD2 jobs), Guiding Assistant ([§5](phd2-workarounds.md#5-guiding-assistant)), drift alignment ([§6.2](phd2-workarounds.md#62-drift-alignment-phd2s-drift-align-tool-on-the-web)). |
| Prompts | PHD2's dialogs as web prompts, from the unattended mode. |

The PHD2 desktop (noVNC) stays available as a fallback.

### Console launcher on WPEPlatform

Replace Chromium on the touchscreen with a small launcher of our own on WPE WebKit's WPEPlatform API (`cog`, WPE's ready-made launcher, is reportedly at end of life).

- **Why:** much lower memory use than Chromium, which matters next to PHD2 and indiserver on 2 GB boards; and WPEPlatform's DRM backend can drive the panel directly, so the console may not need a compositor (labwc) at all.
- **Scope:** a small C program that opens one full-screen web view on `http://127.0.0.1:8081`, with:
  - portrait rotation, with touch input mapped to the rotated screen
  - screen blanking and wake-on-touch
  - reload and recovery if the console API restarts
  - no navigation away from the console URL
- **Prerequisites to check first:**
  - WPEPlatform has been released as a stable API (expected around WPE WebKit 2.52–2.54).
  - Pi OS's WPE WebKit build includes WPEPlatform; otherwise we package WPE WebKit ourselves.
  - GPU acceleration works on Pi 4 (V3D 4.2) and Pi 5 (V3D 7.1).
- **Fallback:** Chromium stays available as a package option until the launcher has been proven on all supported panels.

### Done when

- Guiding can be set up and run entirely from the web app on a phone, without NINA or the PHD2 desktop.
- PHD2 runs without a display server (headless mode), or the invisible display is kept only for the PHD2 desktop fallback.
- The same web app works against both the official and the Indica PHD2 builds, using capability detection.
- The console runs on the WPEPlatform launcher on all supported panels, with Chromium as a fallback.

## Decisions

| Topic | Decision |
|---|---|
| Guiding | PHD2 (INDI has no guider of its own; the internal guider belongs to KStars/Ekos). Stage 1: PHD2 on the Pi (Indica's build), driven by NINA (option A, default); PHD2 on the PC through Alpaca is also supported (option B) ([phd2.md](phd2.md)). PHD2 control in the web app is Stage 2. |
| Gear | Everything through INDI. PHD2 on the Pi connects to INDI directly, not through Alpaca. |
| Imaging scope | The web app does device control and single captures. Sequences, plate solving and plate-solve polar alignment come from external clients such as NINA, through INDI's Alpaca bridge (`indi_alpaca_server`) and PHD2's port 4400. |
| PHD2 setup | Through PHD2's own GUI in the browser (noVNC to wayvnc on localhost, behind the web app login). |
| Equipment profiles | Stage 1: INDI driver list + site ([architecture.md](architecture.md#equipment-profiles)). Stage 2 adds the generated PHD2 profile. |
| PHD2 and INDI packages | INDI: Astroberry's apt repository (INDI's recommendation for Raspberry Pi OS). PHD2: Indica's own build from its fork, upstream's `master` plus bug fixes (since 2026-12-21; Astroberry's 2.6.14 before). For releases, the tested `.deb` files of both go into the Indica apt repository ([install.md](install.md#where-phd2-and-indi-come-from)). |
| Supported OS | The current Raspberry Pi OS Lite (64-bit) release only. |
| Versions | Pinned per Indica release; the console updates to a chosen release, with rollback ([install.md](install.md#releases-and-version-pinning)). |
| Web app access | Open by default; optional password, set on the console only. |
| System controls | Web app: shutdown and set time. Console: everything else ([architecture.md](architecture.md#what-the-web-app-can-do-to-the-system)). |
| Concurrent clients | State changes from web clients go through per-target command queues, one at a time ([architecture.md](architecture.md#command-queues)). |
| Backup | Download and restore in the web app; factory reset on the console ([architecture.md](architecture.md#backup-restore-and-factory-reset)). |
| Languages | i18n from the start; English (source) and Traditional Chinese (zh-TW) in the first release ([tech-stack.md](tech-stack.md#internationalization)). |
| Hosting | GitHub only: Pages for `install.sh` and the apt repository, Releases for release manifests and source archives ([install.md](install.md#hosting)). |
| Name | **Working name: Indica** ("INDI hub providing Alpaca") for the development stage, chosen 2026-12-12. The final product name is decided later; not translated in the zh-TW interface. |
| License | Apache-2.0 for Indica's own code. PHD2 patches stay BSD-3-Clause, PHD2's license, so they can go upstream; packaged PHD2 and INDI keep their own licenses. |

## Open questions

| Question | Notes |
|---|---|
| Final product name | "Indica" is the working name. **Potential candidate: Starrydock** (free on GitHub, PyPI, npm and .com as of 2026-12-05). Considered and rejected: Stellarminal (close to StellarMate and Stellarium), Skyterm (an open-source terminal astronomy program already uses it), Nightdesk (GitHub account taken, common name), the Atlas family (crowded in astronomy), Greek deities and star signs (crowded, astrology connotations), Goodseeing (insider term, .com taken). Avoid "Starry Night"-like names (a trademark for astronomy software). Before publishing: register the GitHub organization and PyPI/npm names, and run TIPO and USPTO trademark searches (classes 9 and 42). Decide before the first public release, since the name appears in package names, the system user, service names and the hostname. |
