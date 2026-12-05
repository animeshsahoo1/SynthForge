"""Read written data files back into {entity: [record, ...]}.

A missing key stays absent and null becomes None. Values are left as written;
checks.py decides whether they parse as the declared type.
"""

import csv
import json
import re
from datetime import date, datetime, time
from decimal import Decimal
from xml.etree import ElementTree

# Preference order for the format that drives the findings.
FORMATS = ["json", "jsonl", "csv", "xlsx", "xml", "sql_insert", "parquet"]
TYPED_FORMATS = {"json", "jsonl", "parquet"}


def _from_flat(row, fields, prefix=""):
    """Rebuild nested objects and arrays from dotted, delimited text columns."""
    record, known = {}, set()
    for field in fields:
        name = prefix + field["name"]
        if field["type"] == "object":
            nested_columns = [k for k in row if k.startswith(name + ".")]
            known.update(nested_columns)
            if nested_columns:
                nested = _from_flat(row, field["fields"], name + ".")
                filled = any(v is not None for v in nested.values())
                record[field["name"]] = nested if filled else None
            continue
        if name not in row:
            continue
        known.add(name)
        value = row[name]
        if value == "" or value is None:
            value = None
        elif field["type"] == "array":
            value = str(value).split(field.get("csv_delimiter", "|"))
        record[field["name"]] = value
    if not prefix:
        record.update({k: v for k, v in row.items() if k not in known})
    return record


def _cell(value, field_type=None):
    """Text form of a typed spreadsheet or Parquet value."""
    if isinstance(value, datetime):
        if field_type != "timestamp" and value.time() == time(0):
            return value.date().isoformat()
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return None if value is None else str(value)


def read_csv(path, fields):
    with open(path, encoding="utf-8-sig", newline="") as handle:
        records = []
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [
            f["name"] for f in fields
            if f["name"] not in header and not (
                f["type"] == "object" and any(h.startswith(f["name"] + ".") for h in header))
        ]
        if missing:
            raise ValueError(f"missing columns: {', '.join(missing)}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"line {reader.line_num}: column count differs from header")
            records.append(_from_flat(row, fields))
        return records


def read_json(path):
    with open(path, encoding="utf-8-sig") as handle:
        data = json.load(handle, parse_float=Decimal)
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise ValueError("expected an array of objects")
    return data


def read_jsonl(path):
    with open(path, encoding="utf-8-sig") as handle:
        records = [json.loads(line, parse_float=Decimal) for line in handle if line.strip()]
    if not all(isinstance(r, dict) for r in records):
        raise ValueError("every line must be an object")
    return records


def read_xlsx(path, entities):
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    result = {}
    for name, entity in entities.items():
        if name not in book.sheetnames:
            continue
        types = {f["name"]: f["type"] for f in entity["fields"]}
        rows = book[name].iter_rows(values_only=True)
        header = next(rows, ())
        result[name] = [
            _from_flat({h: _cell(v, types.get(h)) for h, v in zip(header, row)},
                       entity["fields"])
            for row in rows
        ]
    book.close()
    return result


def _xml_value(element, field):
    if element.get("nil") == "true":
        return None
    if field and field["type"] == "array":
        return [_xml_value(item, field.get("items")) for item in element]
    if len(element):
        nested = {f["name"]: f for f in (field or {}).get("fields", [])}
        return {child.tag: _xml_value(child, nested.get(child.tag)) for child in element}
    return element.text or ""


def read_xml(path, fields):
    # Parses only files this tool wrote, never uploads.
    by_name = {f["name"]: f for f in fields}
    root = ElementTree.parse(path).getroot()
    return [
        {child.tag: _xml_value(child, by_name.get(child.tag)) for child in record}
        for record in root
    ]


_SQL_TOKEN = re.compile(r"\s*('(?:[^']|'')*'|[^,()'\s;]+|[(),;])")
_SQL_COMMENT_OR_STRING = re.compile(r"('(?:[^']|'')*')|--[^\n]*")


def read_sql(path):
    with open(path, encoding="utf-8-sig") as handle:
        text = _SQL_COMMENT_OR_STRING.sub(lambda m: m.group(1) or "", handle.read())
    tokens = iter(_SQL_TOKEN.findall(text))

    def group():
        items = []
        for token in tokens:
            if token == ")":
                return items
            if token != ",":
                items.append(token)
        raise ValueError("unterminated list in SQL file")

    def literal(token):
        if token.upper() == "NULL":
            return None
        if token.startswith("'"):
            return token[1:-1].replace("''", "'")
        return token.lower() if token.upper() in ("TRUE", "FALSE") else token

    result = {}
    for token in tokens:
        if token.upper() != "INSERT":
            continue
        next(tokens)  # INTO
        table = next(tokens).strip('"')
        next(tokens)  # (
        columns = [c.strip('"') for c in group()]
        next(tokens)  # VALUES
        next(tokens)  # (
        values = [literal(v) for v in group()]
        if len(columns) != len(values):
            raise ValueError(f"column and value counts differ in {table}")
        result.setdefault(table, []).append(dict(zip(columns, values)))
    return result


def read_parquet(path):
    import pyarrow.parquet as parquet

    native = (str, int, bool, Decimal, list, dict, type(None))
    return [
        {k: v if isinstance(v, native) else _cell(v) for k, v in row.items()}
        for row in parquet.read_table(path).to_pylist()
    ]


def read_format(directory, format_name, entities):
    """Return ({entity: records}, [file results]) for one data/<format> folder."""
    data, files = {}, []
    for path in sorted(p for p in directory.iterdir()
                       if p.is_file() and not p.name.startswith(".")):
        name = path.stem
        try:
            if format_name == "xlsx":
                found = read_xlsx(path, entities)
            elif format_name == "sql_insert":
                # text columns, as in CSV: rebuild arrays ("a|b") and nested objects ("ship.city")
                found = {table: [_from_flat(r, entities[table]["fields"]) for r in rows] if table in entities else rows
                         for table, rows in read_sql(path).items()}
            elif name not in entities:
                raise ValueError("file does not match any entity in the schema")
            elif format_name == "csv":
                found = {name: read_csv(path, entities[name]["fields"])}
            elif format_name == "xml":
                found = {name: read_xml(path, entities[name]["fields"])}
            else:
                reader = {"json": read_json, "jsonl": read_jsonl, "parquet": read_parquet}
                found = {name: reader[format_name](path)}
        except Exception as error:  # an unreadable file fails the run, not the process
            files.append({"file": path.name, "format": format_name, "records": 0,
                          "parsed_ok": False, "error": f"{type(error).__name__}: {error}"})
            continue
        data.update(found)
        files.append({"file": path.name, "format": format_name,
                      "records": sum(map(len, found.values())), "parsed_ok": True})
    return data, files
