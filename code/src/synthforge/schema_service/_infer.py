"""Helpers the JSON Schema, OpenAPI and CSV importers share: naming, key and stream guesses, rule text."""

from __future__ import annotations

import re
from typing import Any, Mapping, Optional

from .result import ImportReport

_VERSION = re.compile(r"^v?\d+(\.\d+){1,3}$")
_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
_COMPARE = re.compile(rf"^({_IDENT})\s*(>=|<=|>|<)\s*({_IDENT})$")
_ORDER_WORDS = re.compile(rf"^({_IDENT}) is (on or )?(after|before) ({_IDENT})\.?$", re.I)
_DURATION = re.compile(rf"^({_IDENT})\s*-\s*({_IDENT})\s*<=\s*(\d+)\s*(?:minutes?|mins?)$", re.I)
_RULE_IN_TEXT = re.compile(r"\bRule\s+(R\d+)\s*:\s*(.+?)(?=\s*\(|\.\s|\.$|$)", re.S)


def snake(name: str) -> str:
    """'AppointmentRequest' -> 'appointment_request'; 'Shipment tracking' -> 'shipment_tracking'."""
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(name))
    text = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_").lower()
    return text or "records"


def is_version(text: str) -> bool:
    return bool(_VERSION.match(text or ""))


def name_and_version_from_id(identifier: str) -> tuple[Optional[str], Optional[str]]:
    """'https://x.test/schemas/shipment_event/1.0.0' -> ('shipment_event', '1.0.0')."""
    parts = [p for p in re.split(r"[/#]", identifier or "") if p]
    parts = [p[:-5] if p.endswith(".json") else p for p in parts]
    version = None
    if parts and is_version(parts[-1]):
        version = parts.pop().lstrip("v")
    name = snake(parts[-1]) if parts and not parts[-1].startswith("http") and ":" not in parts[-1] else None
    return name, version


# ---- keys and streams -----------------------------------------------------------------------------

def guess_primary_key(entity: str, fields: list[Mapping[str, Any]], report: ImportReport) -> list[str]:
    """A key is not part of JSON Schema, OpenAPI or a template: look for 'Unique ...' or an id named after the entity."""
    for f in fields:
        if f.get("required") and re.search(r"\bunique\b", str(f.get("description", "")), re.I) \
                and f.get("type") in ("uuid", "string", "integer"):
            report.guess(f"{entity}: primary key {f['name']} guessed from its description ('{f['description'][:40]}')")
            return [f["name"]]
    first = entity.split("_")[0]
    wanted = {"id", f"{entity}_id", f"{first}_id", f"{entity.rstrip('s')}_id"}
    for f in fields:
        if f["name"] in wanted and f.get("type") in ("uuid", "integer", "string"):
            report.guess(f"{entity}: primary key {f['name']} guessed from its name")
            return [f["name"]]
    return []


def guess_stream(entity: str, fields: list[Mapping[str, Any]], key: list[str], report: ImportReport) -> Optional[dict]:
    """An entity with an event time and an ingest time is an event stream; fill the stream block from the names."""
    by_name = {f["name"]: f for f in fields}
    if not all(by_name.get(n, {}).get("type") == "timestamp" for n in ("event_time", "ingest_time")):
        return None
    stream: dict[str, Any] = {"event_time_field": "event_time", "ingest_time_field": "ingest_time"}
    if key:
        stream["event_key"] = key[0]
    if "checkpoint_id" in by_name:
        stream["checkpoint_field"] = "checkpoint_id"
    if "schema_version" in by_name:
        stream["schema_version_field"] = "schema_version"
    stream["delivery_fields"] = [f["name"] for f in fields if re.search(r"delivery field", str(f.get("description", "")), re.I)]
    report.guess(f"{entity}: treated as an event stream (event_time and ingest_time found); stream settings guessed from field names")
    return stream


# ---- rules written as text ------------------------------------------------------------------------

def parse_rule_text(rule_id: str, text: str, entity: str, field_names: set[str]) -> Optional[dict]:
    """'end_time > start_time' or 'end_time - start_time <= 240 minutes' -> a canonical rule; None if not understood."""
    text = " ".join(str(text).split())
    m = _COMPARE.match(text)
    if m and m.group(1) in field_names and m.group(3) in field_names:
        left, op, right = m.groups()
        return {"rule_id": rule_id, "entity": entity, "type": "compare", "left": left, "operator": op,
                "right": right, "description": f"{left} {op} {right}"}
    m = _ORDER_WORDS.match(text)
    if m and m.group(1) in field_names and m.group(4) in field_names:
        left, orequal, word, right = m.groups()
        op = (">" if word.lower() == "after" else "<") + ("=" if orequal else "")
        return {"rule_id": rule_id, "entity": entity, "type": "compare", "left": left, "operator": op,
                "right": right, "description": f"{left} {op} {right}"}
    m = _DURATION.match(text)
    if m and m.group(1) in field_names and m.group(2) in field_names:
        end, start, minutes = m.group(1), m.group(2), int(m.group(3))
        return {"rule_id": rule_id, "entity": entity, "type": "max_duration_minutes", "start": start, "end": end,
                "value": minutes, "description": f"{end} - {start} <= {minutes} minutes"}
    return None


def rules_from_list(items: Any, entity: str, field_names: set[str], report: ImportReport, used: set[str]) -> list[dict]:
    """``x-rules: [{id: R01, rule: 'a > b'}]``. Rules that are not understood are reported, not dropped silently."""
    out: list[dict] = []
    if not isinstance(items, list):
        return out
    for n, item in enumerate(items, 1):
        if isinstance(item, Mapping) and item.get("type"):  # already canonical-shaped
            rule = {"entity": entity, **item}
            rule.setdefault("rule_id", item.get("id", f"R{n:02d}"))
            rule.pop("id", None)
            out.append(rule)
            used.add(rule["rule_id"])
            continue
        rule_id = str((item or {}).get("id") or f"R{n:02d}") if isinstance(item, Mapping) else f"R{n:02d}"
        text = (item.get("rule") if isinstance(item, Mapping) else item) or ""
        rule = parse_rule_text(rule_id, text, entity, field_names)
        if rule is None:
            report.skip(f"{rule_id}: '{text}' is not a rule the importer understands; add it in the rule designer")
        else:
            out.append(rule)
            used.add(rule_id)
    return out


def rules_from_description(description: str, entity: str, field_names: set[str], report: ImportReport,
                           used: set[str]) -> list[dict]:
    """Rules named in prose: 'Rule R01: ingest_time >= event_time (not expressible in JSON Schema).'"""
    out = []
    for rule_id, text in _RULE_IN_TEXT.findall(description or ""):
        if rule_id in used:
            continue
        rule = parse_rule_text(rule_id, text.strip(), entity, field_names)
        if rule is None:
            report.skip(f"{rule_id}: '{text.strip()}' is written in the description only; add it in the rule designer")
        else:
            out.append(rule)
            used.add(rule_id)
    return out
