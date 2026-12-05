"""Gap A: every ISO 3166-1 country code can be generated; period seeding (November alone equals November
inside a full-year run); a derived_sum child with a flat volume gives a clear error instead of a crash."""

from __future__ import annotations

from collections import Counter

import pytest

from synthforge.generate import ConfigError, generate, resolve_volumes
from synthforge.generate.countries import CODES, COUNTRIES, NAMES


def schema(fields, rules=(), entities=None, relationships=()):
    return {"schema_id": "g", "schema_version": "1.0.0",
            "entities": entities or [{"name": "t", "primary_key": ["id"], "fields": [
                {"name": "id", "type": "uuid", "required": True}, *fields]}],
            "relationships": list(relationships), "rules": list(rules)}


def config(volume, **extra):
    return {"schema": {"path": "x"}, "seed": 7, "volume": volume, **extra}


# ------------------------------------------------------------------ countries

def test_country_table_is_complete_and_clean():
    assert len(CODES) == 249 == len(set(CODES))
    assert all(len(c) == 2 and c.isupper() and c.isalpha() for c in CODES)
    assert {"US", "GB", "IN", "DE", "FR", "SG", "AU", "ZW", "AX", "XK" if "XK" in CODES else "ZA"} <= set(CODES)
    assert NAMES["IN"] == "India" and all(name for _, name in COUNTRIES)


def test_semantic_country_code_covers_every_country():
    s = schema([{"name": "c", "type": "string", "semantic_type": "country.code"}])
    seen = {r["c"] for r in generate(s, config({"t": 6000}), "t")}
    assert seen == set(CODES)                                    # all 249 appear in 6000 rows


def test_semantic_country_name():
    s = schema([{"name": "c", "type": "string", "semantic_type": "country.name", "max_length": 80}])
    assert {r["c"] for r in generate(s, config({"t": 300}), "t")} <= set(NAMES.values())


@pytest.mark.parametrize("field,expect_code", [
    ({"name": "country_code", "type": "string"}, True),
    ({"name": "country_code", "type": "string", "max_length": 2}, True),
    ({"name": "COUNTRY_CODE", "type": "string", "min_length": 2, "max_length": 3}, True),
    ({"name": "country", "type": "string", "max_length": 2}, True),
    ({"name": "country", "type": "string", "max_length": 60}, False),        # probably a name: untouched
    ({"name": "country_code", "type": "string", "max_length": 1}, False),     # cannot hold a code
    ({"name": "country_code", "type": "string", "min_length": 3}, False),
    ({"name": "country_code", "type": "string", "pattern": "^Z[A-Z]$"}, False),   # pattern wins
    ({"name": "country_code", "type": "category", "enum": ["US", "GB"]}, False),  # enum narrows
    ({"name": "home_country_code", "type": "string", "max_length": 2}, False),
])
def test_country_name_heuristic(field, expect_code):
    rows = list(generate(schema([field]), config({"t": 200}), "t"))
    values = {r[field["name"]] for r in rows}
    if expect_code:
        assert values <= set(CODES) and len(values) > 50
    else:
        assert not (values <= set(CODES) and len(values) > 50)
    if field.get("enum"):
        assert values <= set(field["enum"])
    if field.get("pattern"):
        assert all(v.startswith("Z") for v in values)


def test_country_codes_are_seeded():
    s = schema([{"name": "country_code", "type": "string"}])
    a = [r["country_code"] for r in generate(s, config({"t": 50}), "t")]
    assert a == [r["country_code"] for r in generate(s, config({"t": 50}), "t")]
    assert a != [r["country_code"] for r in generate(s, dict(config({"t": 50}), seed=8), "t")]


# ------------------------------------------------------------------ period seeding

EVENTS = schema([{"name": "at", "type": "timestamp", "required": True},
                 {"name": "day", "type": "date"},
                 {"name": "amount", "type": "decimal", "min": 1, "max": 99, "scale": 2}])


def period(start, end, per_day={"min": 0, "max": 6}, field="t.at"):
    return config({}, period_seeding={"field": field, "start": start, "end": end, "per_day": per_day})


def strip(rows):
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]


def test_november_alone_equals_november_in_full_year():
    year = strip(generate(EVENTS, period("2026-01-01", "2026-12-31"), "t"))
    nov = strip(generate(EVENTS, period("2026-11-01", "2026-11-30"), "t"))
    assert nov and nov == [r for r in year if r["at"].month == 11]


def test_one_day_and_overlapping_ranges_agree():
    a = strip(generate(EVENTS, period("2026-03-01", "2026-03-20"), "t"))
    b = strip(generate(EVENTS, period("2026-03-10", "2026-04-05"), "t"))
    one = strip(generate(EVENTS, period("2026-03-15", "2026-03-15"), "t"))
    assert [r for r in a if r["at"].day >= 10] == [r for r in b if r["at"].month == 3 and r["at"].day <= 20]
    assert one == [r for r in a if r["at"].day == 15]


def test_rows_stay_on_their_day_and_counts_are_exact():
    cfg = period("2026-02-01", "2026-02-28", per_day=3)
    rows = list(generate(EVENTS, cfg, "t"))
    assert resolve_volumes(EVENTS, cfg)["t"] == 84 == len(rows)
    per_day = Counter(r["at"].date().isoformat() for r in rows)
    assert set(per_day.values()) == {3} and len(per_day) == 28
    assert [r["_position"] for r in rows] == list(range(1, 85))
    assert all(r["at"].tzinfo is not None for r in rows)


def test_date_field_period_and_range_from_date_range():
    cfg = config({}, date_range={"field": "t.day", "start": "2026-05-01", "end": "2026-05-03"},
                 period_seeding={"field": "t.day", "per_day": 2})
    rows = list(generate(EVENTS, cfg, "t"))
    assert [r["day"].isoformat() for r in rows] == ["2026-05-01"] * 2 + ["2026-05-02"] * 2 + ["2026-05-03"] * 2


def test_zero_per_day_gives_empty_entity():
    assert list(generate(EVENTS, period("2026-01-01", "2026-01-31", per_day=0), "t")) == []


def test_seed_changes_period_rows():
    a = strip(generate(EVENTS, period("2026-01-01", "2026-01-10"), "t"))
    b = strip(generate(EVENTS, dict(period("2026-01-01", "2026-01-10"), seed=99), "t"))
    assert a != b


@pytest.mark.parametrize("ps,msg", [
    ({"field": "at", "start": "2026-01-01", "end": "2026-01-02", "per_day": 1}, "entity.field"),
    ({"field": "t.at", "start": "2026-02-01", "end": "2026-01-01", "per_day": 1}, "after end"),
    ({"field": "t.at", "start": "nope", "end": "2026-01-01", "per_day": 1}, "ISO dates"),
    ({"field": "t.at", "per_day": 1}, "ISO dates"),
    ({"field": "t.at", "start": "2026-01-01", "end": "2026-01-02", "per_day": -1}, "per_day"),
    ({"field": "t.at", "start": "2026-01-01", "end": "2026-01-02", "per_day": True}, "per_day"),
    ({"field": "t.at", "start": "2026-01-01", "end": "2026-01-02", "per_day": {"min": 5, "max": 2}}, "per_day"),
    ({"field": "t.amount", "start": "2026-01-01", "end": "2026-01-02", "per_day": 1}, "date or timestamp"),
    ({"field": "zz.at", "start": "2026-01-01", "end": "2026-01-02", "per_day": 1}, "no such entity"),
])
def test_bad_period_settings_are_refused(ps, msg):
    with pytest.raises(ConfigError, match=msg):
        list(generate(EVENTS, config({}, period_seeding=ps), "t"))


def test_period_entity_with_volume_is_refused():
    cfg = config({"t": 5}, period_seeding={"field": "t.at", "start": "2026-01-01", "end": "2026-01-02", "per_day": 1})
    with pytest.raises(ConfigError, match="period seeded"):
        list(generate(EVENTS, cfg, "t"))


def test_period_child_keeps_valid_foreign_keys():
    s = schema([], entities=[
        {"name": "p", "primary_key": ["id"], "fields": [{"name": "id", "type": "uuid", "required": True}]},
        {"name": "t", "primary_key": ["id"], "fields": [{"name": "id", "type": "uuid", "required": True},
                                                       {"name": "pid", "type": "uuid", "required": True},
                                                       {"name": "at", "type": "timestamp", "required": True}]}],
        relationships=[{"relationship_id": "R1", "parent": "p", "parent_key": ["id"], "child": "t",
                        "child_key": ["pid"], "cardinality": "one_to_many"}])
    cfg = config({"p": 10}, period_seeding={"field": "t.at", "start": "2026-06-01", "end": "2026-06-30",
                                            "per_day": {"min": 1, "max": 3}})
    parents = {r["id"] for r in generate(s, cfg, "p")}
    june = strip(generate(s, cfg, "t"))
    assert june and all(r["pid"] in parents for r in june)
    week = strip(generate(s, dict(cfg, period_seeding=dict(cfg["period_seeding"], end="2026-06-07")), "t"))
    assert week == [r for r in june if r["at"].day <= 7]


# ------------------------------------------------------------------ derived_sum with a flat volume

def test_derived_sum_with_flat_child_volume_gives_clear_error():
    s = schema([], entities=[
        {"name": "o", "primary_key": ["id"], "fields": [{"name": "id", "type": "uuid", "required": True},
                                                       {"name": "total", "type": "decimal", "scale": 2}]},
        {"name": "i", "primary_key": ["id"], "fields": [{"name": "id", "type": "uuid", "required": True},
                                                       {"name": "oid", "type": "uuid", "required": True},
                                                       {"name": "amt", "type": "decimal", "min": 1, "max": 9,
                                                        "scale": 2}]}],
        relationships=[{"relationship_id": "R1", "parent": "o", "parent_key": ["id"], "child": "i",
                        "child_key": ["oid"], "cardinality": "one_to_many"}],
        rules=[{"rule_id": "R01", "type": "derived_sum", "entity": "o", "target": "total", "relationship": "R1",
                "child_field": "amt"}])
    with pytest.raises(ConfigError, match=r"volume\.i: rule R01 \(derived_sum\) needs i counted per parent"):
        list(generate(s, config({"o": 3, "i": 9}), "o"))
    ok = config({"o": 3, "i": {"relationship": "R1", "per_parent": {"min": 1, "max": 3}}})
    orders = list(generate(s, ok, "o"))
    items = list(generate(s, ok, "i"))
    for o in orders:
        assert o["total"] == sum(i["amt"] for i in items if i["oid"] == o["id"])
