"""Every limit of the registration form gets a boundary value that passes, or a stated reason why none can."""
from collections import Counter

import pytest

from synthforge.defects import engine
from synthforge.defects.adapters.config import parse_config
from synthforge.defects.defects.value.limits import fit
from synthforge.defects.fields import problem
from synthforge.defects.planner import coverage
from helpers import catalog, context
from oracle import findings
from packs_util import P05, clean_rows, pack_config, pack_schema, profile

REACHABLE = {
    "first_name min_length", "first_name max_length", "last_name min_length", "last_name max_length",
    "email max_length", "date_of_birth min", "company min_length", "company max_length", "website max_length",
    "sessions min_items", "sessions max_items", "comments max_length", "submitted_at min", "submitted_at max",
    "event_date min", "event_date max", "R01 required", "R01 empty", "R02 required", "R02 empty",
    "R03 edge", "R04 edge",
}


def cases(seed=None):
    ctx = context(P05, boundary_cases=[], defects=[], **({} if seed is None else {"seed": seed}))
    return coverage.boundary_cases(ctx)


def test_every_limit_is_listed():
    schema = pack_schema(P05)
    names = [name for name, _ in coverage.limits(schema, schema.entity("registrations"))]
    assert set(names) == REACHABLE | {"date_of_birth max"}
    assert len(names) == len(set(names))


def test_unreachable_limits_say_why():
    made, unreachable = cases()
    assert len(made) == len(REACHABLE)
    assert [s.reason for s in unreachable] == [
        "registrations date_of_birth max unreachable (date_of_birth: it would break rule R03)"]


@pytest.mark.parametrize("seed", [None, 1, 2, 3, 4])
def test_every_reachable_limit_passes(seed):
    made, _ = cases(seed)
    raw = dict(pack_config(P05).raw)
    raw.update(boundary_cases=[], defects=[], quality_mix={}, **({} if seed is None else {"seed": seed}))
    config = parse_config(raw)
    config.boundary_cases = made
    schema, rows = pack_schema(P05), clean_rows(P05)
    plan = engine.make_plan(schema, config, catalog(), rows, profile("boundary"))
    result = engine.inject(schema, config, catalog(), rows, plan)
    assert result.report["shortfalls"] == []
    assert Counter(e.config_rule_id for e in result.ledger) == Counter(r.id for r in made)
    assert {e.expected_check for e in result.ledger} == {"none"}
    assert findings(schema, result.rows) == []
    for rule, entry in zip(made, sorted(result.ledger, key=lambda e: e.config_rule_id)):
        row = result.rows["registrations"][int(entry.record_position) - 1]
        case = rule.params.get("case")
        if case == "empty":
            assert row[entry.field] is None
        elif case == "required":
            assert row[entry.field]
        elif rule.params["side"].endswith("_length"):
            f = schema.entity("registrations").field(entry.field)
            assert len(row[entry.field]) == getattr(f, rule.params["side"])


def test_conditional_edges_target_the_right_rows():
    made, _ = cases()
    raw = dict(pack_config(P05).raw)
    raw.update(boundary_cases=[], defects=[], quality_mix={})
    config = parse_config(raw)
    config.boundary_cases = made
    schema, rows = pack_schema(P05), clean_rows(P05)
    result = engine.inject(schema, config, catalog(), rows, engine.make_plan(schema, config, catalog(), rows, {}))
    kinds = {r.id: (r.params.get("rule"), r.params.get("case")) for r in made}
    for entry in result.ledger:
        rule, case = kinds[entry.config_rule_id]
        if case:
            who = result.rows["registrations"][int(entry.record_position) - 1]["attendee_type"]
            required = {"R01": {"PROFESSIONAL", "SPEAKER"}, "R02": {"STUDENT"}}[rule]
            assert (who in required) == (case == "required"), (rule, case, who)
            assert entry.notes.startswith(f"{rule} edge: ")


@pytest.mark.parametrize("name, length", [("email", 100), ("email", 30), ("website", 120), ("website", 40),
                                          ("company", 1), ("comments", 500)])
def test_fit_keeps_the_type(name, length):
    f = pack_schema(P05).entity("registrations").field(name)
    for current in (None, "", "ab@example.test" if name == "email" else "https://example.com"):
        value = fit(current, length, f)
        assert len(value) == length
        assert problem(value, f) in (None, "length")


@pytest.mark.parametrize("seed", range(20, 40))
def test_profile_runs_use_the_new_limits_cleanly(seed):
    schema, rows = pack_schema(P05), clean_rows(P05)
    config = parse_config({"config_id": "auto", "seed": seed, "profile": "boundary"})
    result = engine.inject(schema, config, catalog(), rows,
                           engine.make_plan(schema, config, catalog(), rows, profile("boundary")))
    want = Counter((e.entity, int(e.record_position) - 1, e.expected_check) for e in result.ledger
                   if e.expected_check not in ("none", "outlier"))
    assert Counter(findings(schema, result.rows)) == want
    assert any(e.case_class == "boundary_valid" for e in result.ledger)
