"""Schema assistant, rule based (no LLM): read a schema, suggest what is missing, apply what you accept.

Each suggestion is ``{"id", "kind", "where", "message", "patch"}``. ``patch`` is a list of operations
(``set_field``: entity, field, values; ``set_entity``: entity, values; ``add_relationship``;
``add_rule``) that ``apply`` performs on a copy of the schema. Suggestions are deterministic (same
schema, same list) and are only advice: nothing changes unless you apply it. ``kind`` is one of
type, key, relationship, rule, constraint, privacy (privacy ones have no patch: rename or drop the field).

    python -m synthforge.assistant schema.json [--apply S01,S04 --out new.json]
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from typing import Any, Mapping

from synthforge.privacy import _SENSITIVE_NAMES

START_END = [("start", "end"), ("starts", "ends"), ("from", "to"), ("check_in", "check_out"), ("opened", "closed"),
             ("created", "updated"), ("ordered", "shipped"), ("shipped", "delivered"), ("issued", "due"),
             ("loaned", "returned"), ("begin", "finish"), ("valid_from", "valid_to"), ("departure", "arrival")]
STATUS_WORDS = ("status", "state", "stage", "type", "kind", "category", "tier", "level", "priority", "channel",
                "method", "mode", "currency", "gender_option", "role")
MONEY = re.compile(r"(?i)(amount|price|cost|fee|total|subtotal|balance|rate|charge|tax)")
DATE_WORDS = re.compile(r"(?i)(_on|_date|^date|_day|dob|birth)$|^date_")
TS_WORDS = re.compile(r"(?i)(_at|_time|_ts|timestamp)$")


def _stem(name: str) -> str:
    return re.sub(r"(_at|_on|_date|_time|_ts)$", "", name.lower())


def suggest(schema: Mapping[str, Any]) -> list[dict]:
    out: list[dict] = []

    def add(kind, where, message, patch=None):
        out.append({"id": f"S{len(out) + 1:02d}", "kind": kind, "where": where, "message": message,
                    "patch": patch or []})

    entities = schema.get("entities", [])
    pk_names = {e["name"]: list(e.get("primary_key") or []) for e in entities}
    related = {(r["child"], tuple(r["child_key"])) for r in schema.get("relationships", [])}
    ruled = {(r.get("entity"), r.get("type"), r.get("left"), r.get("right"), r.get("target"), r.get("field"))
             for r in schema.get("rules", [])}
    rule_n = [len(schema.get("rules", []))]
    rel_n = [len(schema.get("relationships", []))]

    def next_rule():
        rule_n[0] += 1
        taken = {r.get("rule_id") for r in schema.get("rules", [])}
        while f"R{rule_n[0]:02d}" in taken:
            rule_n[0] += 1
        return f"R{rule_n[0]:02d}"

    for e in entities:
        name, fields = e["name"], e.get("fields", [])
        by = {f["name"]: f for f in fields}
        # ---------------------------------------------------------- keys
        if not e.get("primary_key"):
            cand = next((f["name"] for f in fields if f["name"] in (f"{name.rstrip('s')}_id", "id", f"{name}_id")),
                        None) or next((f["name"] for f in fields if f["name"].endswith("_id")), None)
            if cand:
                add("key", name, f"{name} has no primary key; {cand} looks like one.",
                    [{"op": "set_entity", "entity": name, "values": {"primary_key": [cand]}},
                     {"op": "set_field", "entity": name, "field": cand, "values": {"required": True}}])
                pk_names[name] = [cand]
            else:
                add("key", name, f"{name} has no primary key and no *_id field: add one so duplicates can be found.")
        for k in pk_names.get(name, []):
            if k in by and not by[k].get("required"):
                add("key", f"{name}.{k}", f"primary key column {k} should be required.",
                    [{"op": "set_field", "entity": name, "field": k, "values": {"required": True}}])
        # ---------------------------------------------------------- per field
        for f in fields:
            fname, t, low = f["name"], f.get("type", "string"), f["name"].lower()
            where = f"{name}.{fname}"
            if _SENSITIVE_NAMES.search(low):
                add("privacy", where, f"'{fname}' names personal or secret data. Synthetic test data does not need "
                    "it: rename it to something neutral or drop it (the privacy gate blocks such names).")
            if t == "string" and ("email" in low) and not f.get("pattern"):
                add("type", where, f"{fname} looks like an email address: use type email (fictional "
                    "@example.test values).", [{"op": "set_field", "entity": name, "field": fname,
                                                "values": {"type": "email"}}])
            elif t == "string" and re.search(r"(^|_)(url|website|link|homepage)$", low):
                add("type", where, f"{fname} looks like a URL: use type url.",
                    [{"op": "set_field", "entity": name, "field": fname, "values": {"type": "url"}}])
            elif t == "string" and re.search(r"(^|_)(uuid|guid)$", low):
                add("type", where, f"{fname} looks like a UUID: use type uuid.",
                    [{"op": "set_field", "entity": name, "field": fname, "values": {"type": "uuid"}}])
            elif t == "string" and (DATE_WORDS.search(low) or TS_WORDS.search(low)) and not f.get("pattern"):
                kind = "timestamp" if TS_WORDS.search(low) else "date"
                add("type", where, f"{fname} looks like a {kind}: a {kind} field gets real, comparable values.",
                    [{"op": "set_field", "entity": name, "field": fname, "values": {"type": kind}}])
            elif t == "string" and re.search(r"(^|_)country(_code)?$", low) and not f.get("enum") \
                    and not f.get("semantic_type"):
                add("constraint", where, f"{fname} looks like a country code: any ISO 3166-1 alpha-2 code "
                    "(add an enum to narrow it).",
                    [{"op": "set_field", "entity": name, "field": fname,
                      "values": {"semantic_type": "country.code", "pattern": "^[A-Z]{2}$", "max_length": 2}}])
            elif t == "string" and any(low == w or low.endswith("_" + w) for w in STATUS_WORDS) and not f.get("enum"):
                add("type", where, f"{fname} reads like a fixed list of values: make it a category with an enum "
                    "(the enum below is a placeholder to edit).",
                    [{"op": "set_field", "entity": name, "field": fname,
                      "values": {"type": "category", "enum": ["VALUE_A", "VALUE_B", "VALUE_C"]}}])
            elif t in ("string", "text") and f.get("max_length") is None and not f.get("enum") and not f.get("pattern"):
                limit = 2000 if t == "text" else 120
                add("constraint", where, f"{fname} has no max_length: without one the length check and the "
                    f"EXCESSIVE_LENGTH defect have nothing to test (suggested {limit}).",
                    [{"op": "set_field", "entity": name, "field": fname, "values": {"max_length": limit}}])
            if t == "decimal" and f.get("scale") is None:
                add("constraint", where, f"{fname} is a decimal without a scale: amounts usually have 2.",
                    [{"op": "set_field", "entity": name, "field": fname, "values": {"scale": 2}}])
            if t in ("decimal", "integer") and MONEY.search(low) and f.get("min") is None:
                add("constraint", where, f"{fname} looks like money: a min of 0 gives the range check a floor.",
                    [{"op": "set_field", "entity": name, "field": fname, "values": {"min": 0}}])
            if t in ("integer",) and re.search(r"(qty|quantity|count|number_of|nights|days)$", low) and f.get("min") is None:
                add("constraint", where, f"{fname} is a count: min 1 (or 0) and a max make range defects testable.",
                    [{"op": "set_field", "entity": name, "field": fname, "values": {"min": 1}}])
        # ---------------------------------------------------------- rules inside the entity
        dates = [f["name"] for f in fields if f.get("type") in ("date", "timestamp")
                 or DATE_WORDS.search(f["name"].lower()) or TS_WORDS.search(f["name"].lower())]
        for a_word, b_word in START_END:
            a = next((d for d in dates if _stem(d) == a_word or _stem(d).endswith("_" + a_word)), None)
            b = next((d for d in dates if _stem(d) == b_word or _stem(d).endswith("_" + b_word)), None)
            if a and b and a != b and not any(r[0] == name and r[1] == "compare" and {r[2], r[3]} == {a, b} for r in ruled):
                rid = next_rule()
                add("rule", name, f"{b} should not be before {a}: add a compare rule.",
                    [{"op": "add_rule", "rule": {"rule_id": rid, "entity": name, "type": "compare", "left": b,
                                                 "operator": ">=", "right": a, "description": f"{b} on or after {a}."}}])
        qty = next((f["name"] for f in fields if re.search(r"(qty|quantity|nights|units|days)$", f["name"].lower())), None)
        unit = next((f["name"] for f in fields if re.search(r"(unit_price|price|rate|daily_fee|unit_cost)$",
                                                             f["name"].lower()) and f["name"] != qty), None)
        total = next((f["name"] for f in fields if re.search(r"(line_total|total|amount|line_fee|subtotal)$",
                                                             f["name"].lower()) and f["name"] not in (qty, unit)), None)
        if qty and unit and total and not any(r[0] == name and r[1] == "derived_product" for r in ruled):
            rid = next_rule()
            add("rule", name, f"{total} looks like {qty} x {unit}: add a derived_product rule.",
                [{"op": "add_rule", "rule": {"rule_id": rid, "entity": name, "type": "derived_product", "target": total,
                                             "operands": [qty, unit], "description": f"{total} equals {qty} x {unit}."}}])
        born = next((f["name"] for f in fields if re.search(r"(birth_date|date_of_birth|dob|born_on)$", f["name"].lower())), None)
        joined = next((d for d in dates if d != born and re.search(r"(signup|joined|registered|created|applied)",
                                                                   d.lower())), None)
        if born and joined and not any(r[0] == name and r[1] == "min_age" for r in ruled):
            rid = next_rule()
            add("rule", name, f"people usually have to be adults on {joined}: add a min_age rule (18 years).",
                [{"op": "add_rule", "rule": {"rule_id": rid, "entity": name, "type": "min_age", "field": born,
                                             "reference": joined, "years": 18}}])
        status = next((f for f in fields if f.get("type") == "category" and f["name"].lower() in ("status", "state")
                       and f.get("enum")), None)
        if status:
            for f in fields:
                stem = _stem(f["name"])
                hit = next((v for v in status["enum"] if str(v).lower().startswith(stem) and len(stem) >= 4), None)
                if hit and not f.get("required") and f["name"] != status["name"] \
                        and not any(r[0] == name and r[1] == "status_dependent" for r in ruled):
                    rid = next_rule()
                    later = [v for v in status["enum"] if v != hit]
                    add("rule", name, f"{f['name']} probably has a value only when {status['name']} is {hit}: add a "
                        "status_dependent rule (edit the lists).",
                        [{"op": "add_rule", "rule": {"rule_id": rid, "entity": name, "type": "status_dependent",
                                                     "field": status["name"],
                                                     "cases": [{"in": [hit], "required": [f["name"]]}]}}])
                    break
    # -------------------------------------------------------------- relationships
    for e in entities:
        for f in e.get("fields", []):
            if not f["name"].endswith("_id") or (e["name"], (f["name"],)) in related:
                continue
            for other, keys in pk_names.items():
                if other != e["name"] and keys == [f["name"]]:
                    rel_n[0] += 1
                    rid = f"REL{rel_n[0]}"
                    add("relationship", f"{e['name']}.{f['name']}",
                        f"{e['name']}.{f['name']} matches the key of {other}: add a relationship so every value "
                        "points at a real row (and broken links can be planted).",
                        [{"op": "add_relationship", "relationship": {
                            "relationship_id": rid, "parent": other, "parent_key": [f["name"]], "child": e["name"],
                            "child_key": [f["name"]], "cardinality": "one_to_many",
                            "optional_parent": not f.get("required", False)}}])
    return out


def apply(schema: Mapping[str, Any], suggestions: list[dict], ids: list[str] | None = None) -> dict:
    """A copy of the schema with the chosen suggestions applied (all with a patch when ``ids`` is None)."""
    new = copy.deepcopy(dict(schema))
    for s in suggestions:
        if ids is not None and s["id"] not in ids:
            continue
        for op in s["patch"]:
            kind = op["op"]
            if kind in ("set_field", "set_entity"):
                ent = next(e for e in new["entities"] if e["name"] == op["entity"])
                if kind == "set_entity":
                    ent.update(op["values"])
                else:
                    next(f for f in ent["fields"] if f["name"] == op["field"]).update(op["values"])
            elif kind == "add_relationship":
                new.setdefault("relationships", []).append(op["relationship"])
            elif kind == "add_rule":
                new.setdefault("rules", []).append(op["rule"])
            else:
                raise ValueError(f"unknown patch operation {kind!r}")
    return new


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m synthforge.assistant", description="Rule-based schema suggestions.")
    ap.add_argument("schema")
    ap.add_argument("--apply", help="comma-separated suggestion ids to apply, or 'all'")
    ap.add_argument("--out", help="where to write the changed schema (default: print it)")
    args = ap.parse_args(argv)
    with open(args.schema, encoding="utf-8") as handle:
        schema = json.load(handle)
    found = suggest(schema)
    if not args.apply:
        print(json.dumps(found, indent=2))
        return 0
    ids = None if args.apply == "all" else [x.strip() for x in args.apply.split(",") if x.strip()]
    unknown = sorted(set(ids or []) - {s["id"] for s in found})
    if unknown:
        print(f"error: no suggestion {', '.join(unknown)}", file=sys.stderr)
        return 1
    text = json.dumps(apply(schema, found, ids), indent=2) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)
    return 0


__all__ = ["suggest", "apply", "main"]
