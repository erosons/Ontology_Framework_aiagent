"""Turn data classes into Unity Catalog tags, so platform rules can use the same meaning.

This writes SQL text for a person to review. It does not run anything.
"""

from __future__ import annotations

from ..backends import PART
from ..policy import PolicyEngine

TAG = "ontogate_class"


def _quoted(name: str) -> str:
    for part in name.split("."):
        if not PART.match(part):
            raise ValueError(f"unsafe name: {part!r}")
    return ".".join(f"`{part}`" for part in name.split("."))


def tag_statements(engine: PolicyEngine) -> list[str]:
    lines = []
    for res in engine.resources.values():
        table = _quoted(res.table)
        if res.data_class:
            lines.append(f"ALTER TABLE {table} SET TAGS ('{TAG}' = '{res.data_class}');")
        for column, data_class in res.columns.items():
            if data_class:
                lines.append(
                    f"ALTER TABLE {table} ALTER COLUMN {_quoted(column)} "
                    f"SET TAGS ('{TAG}' = '{data_class}');"
                )
    return lines
