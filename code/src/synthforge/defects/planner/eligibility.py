"""Structural eligibility: schema features and row content only. Never the mode name.

Defect classes add the value-level test (can a suitable value actually be built?) on top of this.
"""
from ..fields import value_at

TYPES = {
    "BLANK_VALUE": {"string", "text", "category", "email", "url"},
    "INVALID_TYPE": {"integer", "decimal", "boolean", "date", "timestamp", "uuid", "email", "url"},
    "MALFORMED_DATE": {"date", "timestamp"},
    "OUT_OF_RANGE": {"integer", "decimal", "date", "timestamp", "array"},
    # The catalog lists string and text; an over-long email or URL that keeps its shape also fails only "length".
    "EXCESSIVE_LENGTH": {"string", "text", "email", "url"},
    "ILLEGAL_CHARACTERS": {"string", "text"},
    "INVALID_ENUM": {"category", "array", "string"},
    "VALUE_OUTLIER": {"integer", "decimal"},
    "ARRAY_DUPLICATE_ITEMS": {"array"},
}
API_ONLY = {"ARRAY_DUPLICATE_ITEMS", "UNKNOWN_FIELD", "MALFORMED_JSON", "WRONG_CONTENT_TYPE", "MISSING_REQUIRED_HEADER",
            "RESPONSE_CONTRACT_BREAK"}
ENTITY_WIDE = {"DUPLICATE_RECORD", "DUPLICATE_KEY", "ORPHAN_RECORD", "UNKNOWN_FIELD", "MALFORMED_JSON",
               "WRONG_CONTENT_TYPE", "MISSING_REQUIRED_HEADER", "RESPONSE_CONTRACT_BREAK"}
# A request is one body: a defect that adds or removes records has nothing to work on (a repeated request is
# IDEMPOTENCY_REPLAY).
ROW_COUNT = {"DUPLICATE_RECORD", "DUPLICATE_KEY", "ORPHAN_RECORD"}
REQUIRED_ONLY = {"NULL_VALUE", "BLANK_VALUE", "MISSING_FIELD"}
NO_ABSENT_KEYS = {"csv", "xlsx"}


def protected_fields(schema, entity: str) -> set:
    """Keys whose change would cascade: keys other tables point at, and keys that tie a line to a summed parent."""
    names = summed_child_keys(schema, entity)
    for r in schema.relationships:
        if r.parent == entity:
            names.update(r.parent_key)
    return names


def derived_targets(schema, entity: str) -> set:
    return {r["target"] for r in schema.rules
            if r["entity"] == entity and r["type"] in ("derived_product", "derived_sum")}


def summed_child_keys(schema, entity: str) -> set:
    """Child keys of a summed relationship: moving such a row would also break the parent's total."""
    names = set()
    for rule in schema.rules:
        if rule["type"] == "derived_sum":
            rel = schema.relationship(rule["relationship"])
            if rel.child == entity:
                names.update(rel.child_key)
    return names


def reason_never(schema, config, planned) -> str | None:
    """Why this rule can never apply to any row, or None."""
    entity = schema.entity(planned.entity)
    defect = planned.defect_id
    if defect == "DUPLICATE_KEY" and not entity.primary_key:
        return "entity has no primary key"
    if defect in ("BROKEN_FOREIGN_KEY", "ORPHAN_RECORD") and not schema.relationships:
        return "schema has no relationships"
    if defect == "MISSING_FIELD" and NO_ABSENT_KEYS & set(config.formats):
        return "a key cannot be absent in CSV or XLSX output"
    if defect == "INCONSISTENT_FIELD_COMBINATION":
        if not any(r["rule_id"] == planned.rule and r["entity"] == entity.name for r in schema.rules):
            return f"schema has no rule {planned.rule!r} on {entity.name}"
        return None
    if defect in API_ONLY and getattr(config, "mode", "api") != "api":
        return f"{defect} needs API mode"
    if defect in ROW_COUNT and getattr(config, "mode", None) == "api":
        return f"{defect} is not available in API mode: each request is one body (use IDEMPOTENCY_REPLAY to send one twice)"
    if planned.field is None:
        return None if defect in ENTITY_WIDE else "target names no field"
    try:
        f = entity.field(planned.field)
    except KeyError as error:
        return str(error.args[0])
    if defect in TYPES and f.type not in TYPES[defect]:
        return f"{defect} does not apply to type {f.type}"
    if defect in REQUIRED_ONLY and not f.required:
        return f"{planned.field} is optional, so no check would fail"
    if defect != "BROKEN_FOREIGN_KEY" and planned.field in protected_fields(schema, entity.name):
        return f"{planned.field} is a key; changing it would cascade"
    if defect in ("VALUE_OUTLIER", "BOUNDARY_VALUE") and planned.field in entity.primary_key:
        return f"{planned.field} is the primary key"
    if defect in ("VALUE_OUTLIER", "BOUNDARY_VALUE") and planned.field in derived_targets(schema, entity.name):
        return f"{planned.field} is derived and would be recalculated"
    if defect == "BROKEN_FOREIGN_KEY":
        if not any(r.child == entity.name and planned.field in r.child_key for r in schema.relationships):
            return f"{planned.field} is not a foreign key"
        if planned.field in summed_child_keys(schema, entity.name):
            return f"{planned.field} links a summed relationship; the parent total would break too"
    if defect == "ILLEGAL_CHARACTERS" and not f.pattern:
        return "field has no pattern"
    if defect == "EXCESSIVE_LENGTH" and f.max_length is None:
        return "field has no max_length"
    if defect == "ARRAY_DUPLICATE_ITEMS" and not f.unique_items:
        return "the array does not require unique items"
    if defect == "INVALID_ENUM" and not (f.enum or (f.items and f.items.enum)):
        return "field has no enumeration"
    if defect == "OUT_OF_RANGE":
        bounded = (f.min_items is not None or f.max_items is not None) if f.type == "array" \
            else (f.min is not None or f.max is not None)
        if not bounded:
            return "field has no limits"
    return None


def structural(ctx, planned, row: dict) -> bool:
    if planned.field is None or planned.defect_id in ("BOUNDARY_VALUE", "EXCESSIVE_LENGTH",
                                                      "INCONSISTENT_FIELD_COMBINATION"):
        return True
    return value_at(row, planned.field) is not None
