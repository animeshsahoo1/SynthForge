"""Boundary pairs: the value on a limit passes, its partner just outside fails, and nothing else is flagged."""
import copy
from collections import Counter

import pytest

from synthforge.defects import engine
from synthforge.defects.adapters.config import parse_config
from synthforge.defects.fields import parse_date
from helpers import catalog
from oracle import findings
from packs_util import P01, P05, clean_rows, pack_config, pack_schema, profile


def run(pack=P05, seed=3, name="boundary", copies=1, **extra):
    schema = pack_schema(pack)
    rows = clean_rows(pack)
    if copies > 1:  # more form rows, with their own keys and addresses
        base = rows["registrations"]
        rows["registrations"] = [{**copy.deepcopy(r), "registration_id": f"REG-{n * 100 + i:06d}",
                                  "email": f"u{n}.{r['email']}"} for n in range(copies) for i, r in enumerate(base, 1)]
    config = parse_config({"config_id": "pairs", "seed": seed, "profile": name,
                           "outputs": pack_config(P05).raw["outputs"], **extra})
    plan = engine.make_plan(schema, config, catalog(), rows, profile(name))
    return schema, engine.inject(schema, config, catalog(), rows, plan)


def reconciles(schema, result):
    want = Counter((e.entity, int(e.record_position) - 1, e.expected_check) for e in result.ledger
                   if e.expected_check not in ("none", "outlier"))
    got = Counter(findings(schema, result.rows))
    assert got == want, (want - got, got - want)


@pytest.mark.parametrize("seed", range(1, 11))
def test_boundary_profile_stays_within_the_percentages(seed):
    schema, result = run(seed=seed)
    reconciles(schema, result)
    mix = result.report["quality_mix"][0]
    assert mix["boundary_rows"] <= 9 and mix["bad_rows"] <= 9
    done = [p for p in result.report["pairs"] if p["passes"] and p["fails"]]
    assert len(done) == 9
    assert any(s["rule_id"] == "PAIRS" and "boundary_pairs" in s["reason"] for s in result.report["shortfalls"])


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_cover_all_gives_every_limit_both_sides_where_possible(seed):
    schema, result = run(seed=seed, copies=2, boundary_pairs="all")
    reconciles(schema, result)
    table = {p["limit"]: p for p in result.report["pairs"]}
    assert len(table) == 23
    assert [s["rule_id"] for s in result.report["shortfalls"]] == ["BVA"]  # only date_of_birth max
    assert {n for n, p in table.items() if not p["passes"]} == {"date_of_birth max"}
    assert {n for n, p in table.items() if p["passes"] and not p["fails"]} == {
        "company min_length", "sessions min_items", "R01 empty"}
    for name, pair in table.items():
        if pair["passes"]:
            assert pair["passes"]["expected_check"] == "none"
        if pair["fails"]:
            assert pair["fails"]["expected_check"] != "none"
        elif pair["passes"]:
            assert pair["note"].startswith("no failing side: ")


def test_the_failing_side_is_just_outside():
    schema, result = run(copies=2, boundary_pairs="all")
    table = {p["limit"]: p for p in result.report["pairs"]}
    rows = result.rows["registrations"]

    def row(side):
        return rows[int(side["record_position"]) - 1]

    for limit, length in (("first_name max_length", 40), ("email max_length", 100), ("website max_length", 120),
                          ("comments max_length", 500)):
        pair = table[limit]
        assert len(row(pair["passes"])[pair["passes"]["field"]]) == length
        assert len(row(pair["fails"])[pair["fails"]["field"]]) == length + 1
        assert pair["fails"]["expected_check"] == "length"
    assert row(table["date_of_birth min"]["fails"])["date_of_birth"] == "1939-12-31"
    assert len(row(table["sessions max_items"]["fails"])["sessions"]) == 4
    born = row(table["R03 edge"]["fails"])
    age_day = parse_date(born["date_of_birth"])
    assert (age_day.year, age_day.month, age_day.day) == (2010, 12, 11)
    assert row(table["R01 required"]["fails"])["company"] is None
    student_id = row(table["R02 empty"]["fails"])
    assert student_id["attendee_type"] != "STUDENT" and student_id["student_id"]


def test_ledger_notes_link_the_two_sides():
    _, result = run()
    notes = {e.config_rule_id: e.notes for e in result.ledger}
    for pair in result.report["pairs"]:
        if pair["passes"] and pair["fails"]:
            passes, fails = pair["passes"]["rule_id"], pair["fails"]["rule_id"]
            assert f"fails with {fails}" in notes[passes] and f"passes with {passes}" in notes[fails]


def test_pairs_can_be_switched_off_and_a_typo_is_refused():
    _, result = run(boundary_pairs="off")
    assert "pairs" not in result.report and result.ledger
    with pytest.raises(ValueError, match="boundary_pairs"):
        run(boundary_pairs="every")


def test_other_profiles_and_explicit_configs_are_untouched():
    _, mixed = run(name="negative")
    assert "pairs" not in mixed.report
    schema, config = pack_schema(P05), pack_config(P05)
    plan = engine.make_plan(schema, config, catalog(), clean_rows(P05), profile(config.profile))
    assert plan.pairs == ()


@pytest.mark.parametrize("how", ["within_budget", "all"])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_pairs_also_work_on_relational_data(how, seed):
    schema, result = run(P01, seed=seed, boundary_pairs=how)
    reconciles(schema, result)
    assert result.ledger


def test_deterministic():
    first, second = run(copies=2, boundary_pairs="all")[1], run(copies=2, boundary_pairs="all")[1]
    assert first.rows == second.rows and first.report == second.report
