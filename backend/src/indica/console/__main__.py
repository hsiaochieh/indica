"""Run the console API: ``indica-console-api`` or ``python -m indica.console``."""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "indica.console.app:app",
        host=os.environ.get("INDICA_CONSOLE_HOST", "127.0.0.1"),
        port=int(os.environ.get("INDICA_CONSOLE_PORT", "8081")),
    )


if __name__ == "__main__":
    main()
