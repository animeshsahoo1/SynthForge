"""Form-style bad inputs: opt-in, each caught by its expected check, and added without disturbing other cases."""
from collections import Counter

import pytest

from synthforge.defects import engine
from synthforge.defects.adapters.config import parse_config
from synthforge.defects.defects.value.simple import near_miss
from synthforge.defects.defects.value.valid import multibyte
from synthforge.defects.fields import problem
from synthforge.defects.planner import inputs
from helpers import catalog
from oracle import findings
from packs_util import P05, clean_rows, pack_config, pack_schema, profile

STYLES = {"enum_wrong_case", "enum_padded", "blank_spaces", "blank_tab", "email_no_at", "email_no_domain",
          "email_no_local", "email_two_ats", "url_no_scheme", "url_bad_scheme", "chars_markup", "chars_digits",
          "chars_accented", "multibyte_max_length"}


def run(**overrides):
    raw = {k: v for k, v in pack_config(P05).raw.items() if k not in ("defects", "boundary_cases")}
    raw.update({"boundary_pairs": "off", "bad_inputs": "all", **overrides})
    config = parse_config({k: v for k, v in raw.items() if v is not None})
    schema, rows = pack_schema(P05), clean_rows(P05)
    plan = engine.make_plan(schema, config, catalog(), rows, profile(config.profile))
    return schema, engine.inject(schema, config, catalog(), rows, plan)


def many_rows():
    """The sample form has 30 rows; "all" needs more free ones than that."""
    return run(quality_mix={"dataset": {"bad_pct": 0, "boundary_valid_pct": 0}})


def test_off_unless_asked():
    _, result = run(bad_inputs=None)
    assert "bad_inputs" not in result.report
    assert not any("input style" in e.notes for e in result.ledger)


def test_unknown_setting_is_refused():
    with pytest.raises(ValueError, match="bad_inputs"):
        inputs.mode(parse_config({"bad_inputs": "yes"}))


def test_every_style_is_placed_once_there_is_room():
    _, result = many_rows()
    assert {i["style"] for i in result.report["bad_inputs"]} <= STYLES
    short = [s for s in result.report["shortfalls"] if s["rule_id"].startswith("IN")]
    assert len({i["style"] for i in result.report["bad_inputs"]}) >= 8
    assert short  # 30 rows cannot hold every style on every field, and that is said


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
@pytest.mark.parametrize("setting", ["all", "within_budget"])
def test_only_the_planned_checks_fail(seed, setting):
    schema, result = run(bad_inputs=setting, seed=seed)
    want = Counter((e.entity, int(e.record_position) - 1, e.expected_check) for e in result.ledger
                   if e.expected_check != "none")
    got = Counter(tuple(found)[:3] for found in findings(schema, result.rows))
    assert got == want


def test_within_budget_leaves_out_what_does_not_fit_and_says_so():
    _, result = run(bad_inputs="within_budget", quality_mix={"dataset": {"bad_pct": 10, "boundary_valid_pct": 0}})
    bad = [i for i in result.report["bad_inputs"] if i["case_class"] == "bad"]
    assert len(bad) == 3  # 10 per cent of 30 rows
    assert any("no room in the percentages" in s["reason"] for s in result.report["shortfalls"])


def test_named_defects_come_first_in_the_budget():
    named = [{"id": "D1", "defect_id": "BLANK_VALUE", "target": {"entity": "registrations", "field": "last_name"},
              "count": 3}]
    _, result = run(bad_inputs="within_budget", defects=named,
                    quality_mix={"dataset": {"bad_pct": 10, "boundary_valid_pct": 0}})
    assert sum(e.config_rule_id == "D1" for e in result.ledger) == 3
    assert not [i for i in result.report["bad_inputs"] if i["case_class"] == "bad"]


def test_ledger_notes_name_the_style_and_reruns_are_identical():
    _, first = many_rows()
    _, again = many_rows()
    assert [e.as_record() for e in first.ledger] == [e.as_record() for e in again.ledger]
    marked = [e for e in first.ledger if e.config_rule_id.startswith("IN")]
    assert marked and all("input style" in e.notes for e in marked)


@pytest.mark.parametrize("style,value,expected", [("wrong_case", "STUDENT", "Student"), ("wrong_case", "S1", "s1"),
                                                  ("padded", "VEGAN", " VEGAN "), ("wrong_case", "42", None)])
def test_near_miss(style, value, expected):
    assert near_miss(value, [value], style) == expected


@pytest.mark.parametrize("length", [1, 12, 13, 80, 500])
def test_multibyte_counts_characters(length):
    schema = pack_schema(P05)
    text = multibyte(length)
    assert len(text) == length and text == text.rstrip()
    comments = schema.entity("registrations").field("comments")
    assert problem(multibyte(comments.max_length), comments) is None
    assert len(multibyte(comments.max_length).encode("utf-8")) > comments.max_length
