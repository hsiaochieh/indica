# Tech stack

## Summary

| Part | Choice |
|---|---|
| Backend (web API and console API) | Python 3, `asyncio`, FastAPI on `uvicorn` ([details](#backend)) |
| Web app | Svelte 5 + SvelteKit (static SPA build), TypeScript, Tailwind CSS v4, shadcn-svelte (Bits UI) |
| Console UI | Same stack as the web app, plus a touch-specific layer: on-screen keyboard, large hit targets, no hover |
| Console display | Stage 1: `labwc` (Wayland compositor, Raspberry Pi OS's default) + Chromium in kiosk mode, on the DSI/HDMI panel. Stage 2: own WPEPlatform launcher |
| Shared code | pnpm workspace; `packages/ui` holds theme tokens and shared components |
| Versions in use | SvelteKit 3, Svelte 5, Vite 8, Tailwind CSS 4, Paraglide JS 3, TypeScript 6 (SvelteKit 3 does not yet accept TypeScript 7.0) |
| Translations | Paraglide JS (inlang), shared message catalogs in `packages/i18n` |

## Why one web stack for both UIs

The console could be a native toolkit (Qt/QML, Flutter via `flutter-pi`, Kivy, LVGL). A web UI in a kiosk browser wins here:

- **One stack, one theme system.** Light, dark and red themes, icons and components are written once and used by both UIs.
- **One backend style.** The console UI talks to the console API over HTTP like the web app talks to the web API.
- **Easy development.** The console runs in a desktop browser at 480 × 800 during development; no Pi needed for UI work.

The cost is memory: Chromium uses roughly 200–300 MB. With PHD2, indiserver and the Python services, that is why 2 GB is the minimum and 4 GB recommended. Stage 2 replaces Chromium with a small launcher of our own built on WPE WebKit's new WPEPlatform API, which uses less memory and can drive the panel directly (see [roadmap.md](roadmap.md#console-launcher-on-wpeplatform)). The UI code doesn't change. `cog`, WPE's ready-made launcher, is reportedly at end of life, so it is not an option.

## Web app

| Need | Choice | Why |
|---|---|---|
| Framework | **Svelte 5 + SvelteKit**, `adapter-static` (SPA, no server rendering) | Small bundles and fast updates, good on phones and when streaming events at guide rate. Static output is served by the Python backend; no Node.js on the Pi. |
| Language | TypeScript | Typed API client shared with the console. |
| Styling | **Tailwind CSS v4** with CSS custom properties for theme tokens | Responsive layout with breakpoints; themes switch by changing `data-theme` on `<html>`. |
| Components | **shadcn-svelte** (built on Bits UI) | Accessible primitives (dialogs, tabs, sliders, selects, toasts). Components are copied into the repo, so they are fully themeable, including the red theme. |
| Icons | Lucide | Consistent, tree-shakable. |
| Charts | **uPlot** | Very fast canvas charts, tiny; handles hours of data (Stage 2 guide graph; device readings such as temperature). Colors read from theme tokens. |
| Image view | Canvas 2D (WebGL later if needed) | INDI camera captures in Stage 1, PHD2 live view in Stage 2: zoom, pan, overlays, red tint in red theme. |
| PHD2 desktop | **noVNC** | VNC client in the browser for PHD2's GUI ([phd2.md](phd2.md#phd2-desktop-in-the-browser)). Bundled in the web app (MPL-2.0). In the red theme the page is overlaid with a red filter, since PHD2's own GUI can't be themed. |
| API client | Generated from the backend's OpenAPI schema; one WebSocket for events | Keeps frontend and backend types in sync. |
| State | Svelte runes and stores | No extra state library needed. |
| Tests | Vitest (unit), Playwright (end-to-end, at phone and desktop sizes) | |

Responsive layout:
- **Phone (portrait):** bottom navigation, one panel at a time, live view full width.
- **Tablet:** side navigation, live view plus one side panel.
- **Desktop:** side navigation, dashboard grid (live view, graph, stats, devices).

Alternatives considered: **Vue 3 + Quasar** (strong mobile components, larger bundles, harder to make a strict red theme) and **React + shadcn/ui** (largest ecosystem, heavier runtime). Either would work; Svelte is the best fit for a small, fast app built by a small team.

## Console UI

Same framework, components and themes as the web app, with touch-specific rules:

| Rule | Detail |
|---|---|
| Target size | Designed for 480 × 800 portrait (4.3"–7"); must still work at 320 × 480 (3.5"). |
| Hit targets | At least 48 × 48 px; primary actions 56 px high and full width. Cold fingers and gloves. |
| No hover, no small text | All state visible without hover; body text 16 px minimum. |
| On-screen keyboard | Built into the UI as our own Svelte component (`packages/ui` `Keyboard`), because the kiosk has no system keyboard. Text layout (letters, two symbol pages) for Wi-Fi passwords, numeric layout for IP addresses. Themed like everything else, including red. A library such as `simple-keyboard` was considered, but its styling fights the theme tokens. |
| Confirmations | Destructive actions (restart, reboot, shutdown, update) use a hold-to-confirm button or a confirm sheet. |
| Navigation | Bottom tab bar, icons with labels (icons only below 360 px width). |
| No scrolling surprises | Each tab fits one screen where possible; lists scroll inside their card. |
| Offline | All assets served locally; no fonts or scripts from the internet. |

## Display stack

- `labwc` runs the kiosk without a desktop environment, which suits Pi OS Lite. It is Raspberry Pi OS's own default compositor, packaged and maintained in the Raspberry Pi repository. `cage` was tried first, but it always showed a mouse cursor on the touch-only panel; labwc hides it (`<mouse><hideCursor>`).
- Portrait: rotate the output with `wlr-randr --transform 90`. Touch is **not** rotated with the output: labwc maps it to the panel (`<touch mapToOutput="DSI-1"/>`) and rotates it with a libinput calibration matrix in its `rc.xml`.
- The reference panel (Waveshare 4.3inch DSI LCD) needs its device-tree overlay in `/boot/firmware/config.txt`; the installer adds it when the user selects that panel. The exact overlay name and parameters come from the panel vendor's documentation and must be verified for Pi 4 and Pi 5.
- Brightness: `/sys/class/backlight/*/brightness` when the panel exposes a backlight device; otherwise a software dimming overlay in the UI.

## Backend


Python, chosen for its astronomy libraries (astropy, numpy); the load (a few connections, an image every few seconds) is light enough that Python's speed doesn't matter. Go remains the fallback if memory or deployment becomes a problem.

**Structure:** one process with one `asyncio` event loop. Every connection (INDI, PHD2 status, VNC proxy, browsers) is a task on that loop. Blocking work runs in threads via `asyncio.to_thread`: FITS reading, image processing and config-file edits. The event loop must never block, or WebSocket clients and PHD2 events stall.

| Need | Library |
|---|---|
| HTTP, WebSocket, static web app | FastAPI (Starlette) on `uvicorn` |
| PHD2 JSON-RPC client | Own small client on `asyncio.open_connection`: line-delimited JSON, request ids matched to responses, events published to subscribers. Stage 1 only listens to events (status); Stage 2 sends commands. |
| PHD2 desktop (noVNC) proxy | A WebSocket endpoint in FastAPI that relays bytes to `wayvnc` on `127.0.0.1:5900` (what `websockify` does), behind the web app login. |
| INDI client | `indipyclient` (pure Python, asyncio), or a small client of our own on `asyncio` streams. Avoid `pyindi-client`: it is a SWIG binding to libindi and painful to build. |
| FITS read/write | `astropy.io.fits` (INDI camera captures in Stage 1; PHD2 frames in Stage 2) |
| Image stretch and downsample | `numpy` |
| JPEG/WebP encoding | Pillow |
| Coordinates and sidereal time (mount panel, Stage 2 drift alignment) | `astropy.coordinates` and `astropy.time`. Import cost is about a second at startup, acceptable for a service. |
| Trend lines and fits (Stage 2: drift alignment, Guiding Assistant) | `numpy.polyfit`, or plain least squares |
| PHD2 config file (Stage 2 fallback only) | Own reader/writer for the wxFileConfig format, not `configparser`. It must keep line order and wx's escaping. Test: reading and writing back a real `~/.PHDGuidingV2` must give an identical file. |
| Service control | `systemctl` as a subprocess, allowed by a narrow polkit rule. |

**Deployment on Pi OS Lite**
- Use a virtual environment managed by `uv`. Pi OS blocks `pip install` into the system Python (PEP 668).
- `numpy`, `astropy` and Pillow have prebuilt aarch64 wheels, so nothing compiles on the Pi.
- Pin dependency versions with a lock file (`uv.lock`).
- Run the backend as its own `systemd` service, as the same non-root user as PHD2. It needs that user's access to PHD2's and INDI's config and data folders (backup, restore, factory reset).

**Testing**
- Unit tests: the PHD2 and INDI clients against recorded streams, the command queues, backup and restore. (Stage 2: the drift and Guiding Assistant maths against values from PHD2's GUI.)
- Integration tests: indiserver with simulator drivers, PHD2 on a virtual display connected to them, and the backend; also NINA-like scripted clients against port 4400 and the Alpaca bridge. Runs on a Linux CI machine.

## Internationalization

Both UIs are translatable from the first release.

| Need | Choice | Why |
|---|---|---|
| Message library | **Paraglide JS** (inlang) | SvelteKit integration, messages compiled to typed functions (a missing key is a build error), and only the messages a page uses end up in its bundle. |
| Catalogs | One JSON file per language in `packages/i18n`, shared by the web app and console | Common words (Connect, Restart, Guiding, …) are translated once. |
| Formats | `Intl.NumberFormat`, `Intl.DateTimeFormat`, `Intl.RelativeTimeFormat` | Numbers, dates and "2 min ago" in the user's locale. Angles keep astronomy notation (`12° 34′ 56″`, `0.62″`) in every language. |
| Backend messages | Message codes with parameters (`{"code": "phd2.not_calibrated"}`), translated in the frontend | The Python backend never builds user-facing text. |
| Translation workflow | English is the source language; translators edit the JSON files (or inlang's editor, or a hosted service such as Weblate later) | |

Rules:
- No text in images or icons; no string concatenation for sentences (use parameters, so word order can change per language).
- Layouts must allow about 40% longer text than English, which matters most on the 320–480 px console.
- Right-to-left languages are not planned, but use logical CSS properties (`margin-inline-start` rather than `margin-left`; Tailwind's `ms-`/`me-`) so they remain possible.
- The console's on-screen keyboard starts with a Latin layout; layouts for other scripts are added per language. Fonts for every supported script are bundled (no internet fonts on the kiosk); CJK fonts are large, so they ship only when a CJK language is supported.
- **First languages:** English (source) and **Traditional Chinese (zh-TW)**.
  - Fonts: Noto Sans TC is bundled for the console, subset to the characters the catalogs use, to keep the package small. The web app uses the browser's system fonts.
  - The console's on-screen keyboard stays Latin-only. Its text fields (Wi-Fi password, hotspot password, IP addresses) are ASCII in practice, and networks are picked from the scan list rather than typed. A Zhuyin/Cangjie input method is not planned.
  - Number and date formats come from `Intl` with the `zh-TW` locale.

## SvelteKit 3 notes

The console was the first app built, and SvelteKit 3 differs from version 2 in ways that matter for this repo:

- **No `svelte.config.js`.** SvelteKit is configured through its Vite plugin: `sveltekit({ adapter: adapter({ fallback: 'index.html' }) })` in `vite.config.ts`.
- **`#lib` instead of `$lib`.** Each app declares `"imports": { "#lib": "./src/lib", "#lib/*": "./src/lib/*" }` in its `package.json`. Subpath imports need file extensions: `#lib/api.ts`, `#lib/state.svelte.ts`, `#lib/paraglide/messages.js`.
- **`tsconfig.json` extends `$app/tsconfig`**, which SvelteKit generates in `node_modules/$app/`.
