# Indica

Turn a Raspberry Pi with a small touchscreen into a self-contained astrophotography guiding box:

- **INDI** for all gear, from its official releases, and **PHD2** for autoguiding on the Pi: Indica's own build, which is upstream PHD2 plus bug fixes.
- **NINA and other clients** use the box remotely: PHD2 on port 4400 for guiding, and all INDI gear over ASCOM Alpaca.
- A **web app** for phones, tablets and laptops: control every INDI device, see PHD2's status and use PHD2's own GUI in the browser. Full PHD2 control in the web app comes in Stage 2.
- A **console** on the Pi's touchscreen for health checks, Wi-Fi and hotspot, system controls and display settings.

> Status: early development. The touchscreen console runs against a simulated Pi; nothing is installable yet.

## Install (planned)

```bash
curl -sSL https://<owner>.github.io/indica/install.sh | bash
```

## Supported hardware

| | Supported | Reference setup |
|---|---|---|
| Board | Raspberry Pi 4 or 5 (2 GB RAM minimum, 4 GB+ recommended) | Raspberry Pi 5 |
| OS | Raspberry Pi OS Lite, 64-bit | Raspberry Pi OS Lite (64-bit) |
| Display | DSI or HDMI touchscreen, 3.5" to 7", used in portrait | [Waveshare 4.3inch DSI LCD](https://www.waveshare.com/4.3inch-DSI-LCD.htm) (800 × 480, capacitive touch) |

## Documentation

| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | Components, services, ports, permissions and data flow |
| [docs/roadmap.md](docs/roadmap.md) | Stage 1 and Stage 2 milestones, open questions |
| [docs/install.md](docs/install.md) | Installer design |
| [docs/tech-stack.md](docs/tech-stack.md) | Languages, UI frameworks and libraries for the web app, console and backend |
| [docs/console-ui.md](docs/console-ui.md) | Console tabs and screen designs |
| [docs/phd2.md](docs/phd2.md) | PHD2 in Stage 1: running on the Pi, driven by NINA, set up through its GUI in the browser |
| [docs/phd2-workarounds.md](docs/phd2-workarounds.md) | Reference for Stage 2: controlling an unmodified PHD2 from a web app, and workarounds for features without an API |

## Development

Everything runs in Docker; nothing else needs to be installed on the host.

```bash
docker compose run --rm dev pnpm install      # first time, and after dependency changes
docker compose up                             # console UI on http://localhost:5173, web app on http://localhost:5174
```

The console API runs with a **simulated Pi** (`INDICA_BACKEND=simulated`): services, Wi-Fi, hotspot, backlight and updates are all in memory, so no Raspberry Pi is needed. A few behaviors to know:

- The INDI server starts in the *failed* state, so the Restart button is visible.
- Connecting to a Wi-Fi network fails when the password starts with `wrong`.
- PHD2 is guiding, so updates ask before interrupting it.

The web app's API (`web-api`) has no simulation: its PHD2 desktop page needs a real PHD2 and VNC server. Run `tools/phd2-desktop.sh user@host`, which tunnels the Pi's VNC server to `localhost:15900`, where `web-api` looks for it.

On a Raspberry Pi, the console API uses the real system (`INDICA_BACKEND=linux`): systemd service status, `/proc` and `/sys` vitals, the panel backlight and DPMS, NetworkManager for Wi-Fi, static IP and hotspot, and reboot/shutdown. Updates and factory reset are still simulated there. `tools/pi-dev-deploy.sh user@host` builds the console and web app and installs them on a Pi with `installer/setup-system.sh` (asks for the `sudo` password): the `indica` user, its polkit, udev and PAM files, the backend in `/opt/indica`, INDI, PHD2 and GSC from Astroberry's repository, and the services (`indica-console-api`, `indica-console-display`, `indica-web`, `indica-indi`, `indica-phd2`, `indica-phd2-vnc`), as the installer will set them up. The web app is then at `http://<pi>/`. Logs: `journalctl -u 'indica-*'`. `tools/web_check.py <pi>` checks the web app on the Pi in a real browser (see the file for the command); screenshots go to `test-results/web/`. `tools/phd2-desktop.sh user@host` shows PHD2's desktop without the web app (SSH tunnel to its VNC server plus a local noVNC container). `tools/alpaca-conform.py <pi>` tests the Pi's Alpaca devices with ASCOM ConformU in Docker (`tools/conformu/`): Alpaca protocol and ASCOM interface checks, results in `test-results/alpaca/`.

Checks:

```bash
docker compose run --rm dev sh -c "cd backend && uv run pytest && uv run ruff check ."
docker compose run --rm dev pnpm -r build   # also generates the translation modules the checks need
docker compose run --rm dev pnpm -r check
```

Screenshots and smoke tests of the console (with `docker compose up` running) are produced by `tools/console_screenshots.py`; see the file for the command. Output goes to `test-results/console/`.

## Repository layout (planned)

```
apps/
  web/              Web app (SvelteKit, static build)
  console/          Console UI (SvelteKit, static build)
packages/
  ui/               Shared theme tokens and Svelte components
  i18n/             Shared translation catalogs
backend/
  indica/         Python package
    web/            Web API: INDI, PHD2 status and desktop proxy, backup
    console/        Console API: health, network, display, system
    phd2/           PHD2 JSON-RPC client
    indi/           INDI client and indiserver manager
  pyproject.toml
system/
  systemd/          Service units
  polkit/           Permission rules for the console API
  udev/             Backlight permissions
  pam/              Login session for the kiosk
  labwc/, kiosk/    Kiosk compositor configuration and launcher
packaging/
  phd2/             Indica's PHD2 build (from the fork, see docs/install.md)
installer/
  install.sh
  setup-system.sh   User, permissions, files and services (used by the dev deploy for now)
docs/
```

## License

Indica's own code is licensed under the [Apache License 2.0](LICENSE). PHD2, INDI and the other packages it installs keep their own licenses.
