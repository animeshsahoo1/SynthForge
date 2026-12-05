"""Quality-mix percentages. Most specific wins: rule > field > entity > dataset > profile."""
from decimal import ROUND_HALF_UP, Decimal

CLASS_KEYS = {"bad": "bad_pct", "anomaly": "anomaly_pct", "boundary_valid": "boundary_valid_pct"}


def round_half_up(value) -> int:
    return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def budget(base_rows: int, pct) -> int:
    return round_half_up(Decimal(base_rows) * Decimal(str(pct)) / 100)


def _number(mix: dict, key: str):
    value = mix.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None  # missing, or a template placeholder such as "<0-100>"
    if not 0 <= value <= 100:
        raise ValueError(f"{key} must be between 0 and 100, got {value}")
    return value


def resolve(quality_mix: dict, profile: dict, entity: str, case_class: str):
    """(percentage, level it came from) for one entity and class."""
    key = CLASS_KEYS[case_class]
    for level, mix in (("entity", quality_mix.get("entities", {}).get(entity, {})),
                       ("dataset", quality_mix.get("dataset", {})),
                       ("profile", profile.get("quality_mix", {}))):
        value = _number(mix, key)
        if value is not None:
            return value, level
    return 0, "default"


def scoped(quality_mix: dict, entity: str, target: dict, case_class: str):
    """Field- or schema-rule-level percentage that applies to this target, as (scope key, pct), or None.

    The samples never set these; the keys quality_mix.fields["entity.field"] and quality_mix.rules["R01"]
    are our assumption until person 1 fixes the config model (gap G12).
    """
    for group, name in (("rules", target.get("rule")), ("fields", f"{entity}.{target.get('field')}")):
        value = _number(quality_mix.get(group, {}).get(name, {}), CLASS_KEYS[case_class])
        if value is not None:
            return f"{group}:{name}", value
    return None
