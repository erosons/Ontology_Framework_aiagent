"""The answer the gate gives for one request."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Effect(StrEnum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


@dataclass(frozen=True)
class Decision:
    effect: Effect
    code: str
    reason: str
    masked_columns: tuple[str, ...] = ()
    max_rows: int | None = None
    data_classes: tuple[str, ...] = field(default=())
