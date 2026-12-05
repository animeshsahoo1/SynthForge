"""Column layout for flat formats (CSV, SQL, XLSX) from a canonical entity definition.

Input is the organisers' canonical JSON shape (a plain dict), so this module does not
depend on the pydantic model; pass `model.model_dump()` once that exists.
Nested objects become dotted columns (`location.city`); arrays stay one column.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .render import DEFAULT_ARRAY_DELIMITER, is_meta_key


class _Missing:
    def __repr__(self) -> str:
        return "MISSING"


MISSING: Any = _Missing()   # key absent from the row (different from None = null)


@dataclass(frozen=True)
class Column:
    name: str                 # dotted name used as the header
    path: tuple[str, ...]     # keys to walk in the row
    field_type: str
    array_delimiter: str = DEFAULT_ARRAY_DELIMITER


def entity_columns(entity: Mapping[str, Any]) -> list[Column]:
    return _columns(entity.get("fields", []), ())


def _columns(fields: list[Mapping[str, Any]], prefix: tuple[str, ...]) -> list[Column]:
    out: list[Column] = []
    for f in fields:
        path = prefix + (f["name"],)
        if f.get("type") == "object" and f.get("fields"):
            out.extend(_columns(f["fields"], path))
        else:
            delim = (f.get("csv_delimiter") or (f.get("items") or {}).get("csv_delimiter")
                     or DEFAULT_ARRAY_DELIMITER)
            out.append(Column(".".join(path), path, f.get("type", "string"), delim))
    return out


class FlatLayout:
    """Columns of one entity, and how a row maps onto them."""

    def __init__(self, entity: Mapping[str, Any]):
        self.columns = entity_columns(entity)
        self.names = [c.name for c in self.columns]
        self.known_top_level = {c.path[0] for c in self.columns}
        # For each column: the shallowest object depth at which it is the first leaf.
        # If an object field holds a non-object (WRONG_NESTING), its raw value goes to
        # the object's first leaf column so the defect is still visible.
        seen: set[tuple[str, ...]] = set()
        self._first_depth: dict[int, int] = {}
        for idx, col in enumerate(self.columns):
            for depth in range(1, len(col.path)):
                prefix = col.path[:depth]
                if prefix not in seen:
                    seen.add(prefix)
                    self._first_depth.setdefault(idx, depth)

    def values(self, row: Mapping[str, Any]) -> list[Any]:
        """One value per column; MISSING where the key is absent."""
        out = []
        for idx, col in enumerate(self.columns):
            value: Any = row
            result: Any = MISSING
            for depth, key in enumerate(col.path):
                if isinstance(value, Mapping):
                    if key not in value:
                        break
                    value = value[key]
                    if depth == len(col.path) - 1:
                        result = value
                else:
                    if self._first_depth.get(idx, len(col.path)) <= depth:
                        result = value
                    break
            out.append(result)
        return out

    def unknown_keys(self, row: Mapping[str, Any]) -> list[str]:
        return [k for k in row if not is_meta_key(k) and k not in self.known_top_level]
