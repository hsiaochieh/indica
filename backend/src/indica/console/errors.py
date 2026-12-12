"""API errors carry a message code and parameters; the UI translates them."""

from __future__ import annotations

from typing import Any


class ApiError(Exception):
    """An error reported to the client as ``{"error": {"code": ..., "params": {...}}}``."""

    def __init__(self, code: str, status: int = 400, **params: Any) -> None:
        super().__init__(code)
        self.code = code
        self.status = status
        self.params = params
