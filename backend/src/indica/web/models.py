"""API models of the web backend (camelCase JSON, like the console API)."""

from __future__ import annotations

from pydantic import Field

from ..console.models import ApiModel, Phd2AppState


class Phd2Status(ApiModel):
    state: Phd2AppState | None
    """PHD2's AppState, or None when PHD2 does not answer on its port."""
    desktop: bool
    """Whether the PHD2 desktop (wayvnc) is reachable."""


class ClipboardText(ApiModel):
    text: str = Field(min_length=1, max_length=100_000)
