# STAND-IN: replaced at merge by person 1 (generator rows) and person 3 (writers)
"""Reads a sample pack's CSV files back into typed row dicts (null = None)."""
import csv
import json
from decimal import Decimal
from pathlib import Path


def parse_value(text: str, f):
    if text == "":
        return None
    if f.type == "integer":
        return int(text)
    if f.type == "decimal":
        return Decimal(text)
    if f.type == "boolean":
        return text == "true"
    if f.type == "array":
        return text.split(f.csv_delimiter)
    return text


def read_csv(path, entity) -> list:
    with open(path, encoding="utf-8", newline="") as handle:
        return [{k: parse_value(v, entity.field(k)) for k, v in rec.items()} for rec in csv.DictReader(handle)]


def read_pack_csv(pack_dir, schema) -> dict:
    base = Path(pack_dir) / "output" / "data" / "csv"
    return {e.name: read_csv(base / f"{e.name}.csv", e) for e in schema.entities}


def restore_originals(rows: dict, ledger_path, schema) -> dict:
    """Rebuild clean rows for a pack with no clean twin (P05) by undoing its ledger's value changes."""
    with open(ledger_path, encoding="utf-8", newline="") as handle:
        for entry in csv.DictReader(handle):
            entity = schema.entity(entry["entity"])
            row = rows[entity.name][int(entry["record_position"]) - 1]
            f = entity.field(entry["field"])
            text = entry["original_value"]
            if text in ("<null>", "<absent>"):
                row[f.name] = None
            elif f.type == "array":
                row[f.name] = json.loads(text)
            else:
                row[f.name] = parse_value(text, f)
    return rows
