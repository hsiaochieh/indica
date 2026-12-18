"""Run the web backend: ``indica-web`` or ``python -m indica.web``."""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "indica.web.app:app",
        host=os.environ.get("INDICA_WEB_HOST", "0.0.0.0"),
        port=int(os.environ.get("INDICA_WEB_PORT", "80")),
    )


if __name__ == "__main__":
    main()
