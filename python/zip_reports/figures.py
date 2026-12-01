"""One figure produced by a zip-report run."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Made:
    name: str
    caption: str
