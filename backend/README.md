# indica (Python backend)

Python package for Indica's services. Currently contains the **console API** (`indica.console`),
which serves the touchscreen console. See [../docs/architecture.md](../docs/architecture.md).

Run in the dev container (from the repository root):

```bash
docker compose up console-api                          # API on http://localhost:8081
docker compose run --rm dev sh -c "cd backend && uv run pytest"
```

`INDICA_BACKEND=simulated` (the default in development) uses an in-memory simulation of the Pi:
services, Wi-Fi, hotspot, backlight and updates. The Linux implementation (systemd, NetworkManager,
sysfs backlight, apt helpers) plugs in behind the same `ConsoleBackend` interface.
