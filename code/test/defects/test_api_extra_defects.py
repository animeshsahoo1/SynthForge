"""The eight API-mode bonus defects: each is planted, written as the right request and caught by the validator."""

import copy
import json

import pytest

from synthforge.api.samples import base_config, sample_schema
from synthforge.planner import default_stages, make_api_plan
from synthforge.runner import run
from synthforge.validate import validate

SCHEMA = sample_schema("api")
BASE = base_config("api")

# defect id, rule parameters, check it must raise, status the server should answer
CASES = [
    ("ARRAY_DUPLICATE_ITEMS", {"target": {"entity": "booking_request", "field": "extras"}}, "array_unique", 422),
    ("UNKNOWN_FIELD", {"target": {"entity": "booking_request"}, "params": {"name": "discount_pct"}}, "unknown_field", 422),
    ("MALFORMED_JSON", {"target": {"entity": "booking_request"}, "params": {"variant": "trailing_comma"}}, "malformed_json", 400),
    ("WRONG_CONTENT_TYPE", {"target": {"entity": "booking_request"}, "params": {"value": "text/plain"}}, "content_type", 415),
    ("MISSING_REQUIRED_HEADER", {"target": {"entity": "booking_request"}, "params": {"header": "Idempotency-Key"}}, "missing_header", 400),
    ("IDEMPOTENCY_REPLAY", {"target": {"entity": "booking_request"}}, "idempotency_replay", 409),
    ("BATCH_SIZE_VIOLATION", {"target": {"batch": "extra"}, "params": {"side": "above"}}, "batch_size", 413),
]


def config_with(defect_id, rule, count=1, **extra):
    cfg = copy.deepcopy(BASE)
    cfg["defects"] = [{"id": "D01", "defect_id": defect_id, "count": count, **rule}]
    cfg["api"]["batch"]["invalid_items_from"] = []
    cfg["api"]["response_contract_cases"]["invalid_from"] = ["D01"] if defect_id == "RESPONSE_CONTRACT_BREAK" else []
    cfg.update(extra)
    return cfg


def pack(tmp_path, cfg):
    out = tmp_path / "pack"
    result = run(SCHEMA, cfg, out, default_stages(validate=lambda root: validate(root, SCHEMA, cfg)))
    return out, result.manifest["results"]["summary"]


@pytest.mark.parametrize("defect_id,rule,check,status", CASES)
def test_defect_is_planted_with_its_check_and_status(defect_id, rule, check, status):
    result = make_api_plan(SCHEMA, config_with(defect_id, rule))
    assert [e.defect_id for e in result.ledger] == [defect_id] and result.ledger[0].expected_check == check
    assert result.shortfalls == []
    if defect_id == "BATCH_SIZE_VIOLATION":
        assert result.batches[0]["expected_status"] == status and len(result.batches[0]["items"]) == 26
    else:
        assert [c["expected_status"] for c in result.cases if c["case_class"] == "invalid"] == [status]


@pytest.mark.parametrize("defect_id,rule,check,status", CASES)
def test_written_pack_passes_the_validator(tmp_path, defect_id, rule, check, status):
    _, summary = pack(tmp_path, config_with(defect_id, rule))
    assert summary["status"] == "PASS" and summary["missed_defects"] == 0 and summary["unexplained_findings"] == 0
    assert summary["ledger_entries"] == 1


def test_response_contract_break_both_variants(tmp_path):
    for variant, check in (("missing_required", "required"), ("wrong_type", "type")):
        cfg = config_with("RESPONSE_CONTRACT_BREAK", {"target": {"entity": "booking_confirmation"},
                                                     "params": {"variant": variant}})
        result = make_api_plan(SCHEMA, cfg)
        assert [e.expected_check for e in result.ledger] == [check]
        _, summary = pack(tmp_path / variant, cfg)
        assert summary["status"] == "PASS" and summary["missed_defects"] == 0


def test_requests_carry_what_the_defect_changed(tmp_path):
    out, _ = pack(tmp_path, config_with("WRONG_CONTENT_TYPE", CASES[3][1]))
    lines = [json.loads(l) for l in (out / "output" / "data" / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
    types = [l["request"]["headers"]["Content-Type"] for l in lines]
    assert types.count("text/plain") == 1 and types.count("application/json") == len(types) - 1


def test_malformed_body_is_text_that_is_not_json(tmp_path):
    out, _ = pack(tmp_path, config_with("MALFORMED_JSON", CASES[2][1]))
    lines = [json.loads(l) for l in (out / "output" / "data" / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
    bodies = [l["request"]["body"] for l in lines if isinstance(l["request"]["body"], str)]
    assert len(bodies) == 1
    with pytest.raises(ValueError):
        json.loads(bodies[0])


@pytest.mark.parametrize("variant", ["trailing_comma", "truncated", "single_quotes", "unquoted_key"])
def test_every_malformed_variant_is_really_broken(variant):
    from synthforge.runner.modes import malform

    with pytest.raises(ValueError):
        json.loads(malform({"a": 1, "b": "x", "c": [1, 2]}, variant))


def test_replay_repeats_the_key_and_body(tmp_path):
    out, _ = pack(tmp_path, config_with("IDEMPOTENCY_REPLAY", CASES[5][1]))
    lines = [json.loads(l) for l in (out / "output" / "data" / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
    by_key = {}
    for l in lines:
        by_key.setdefault(l["request"]["headers"]["Idempotency-Key"], []).append(l)
    twice = [v for v in by_key.values() if len(v) == 2]
    assert len(twice) == 1 and twice[0][0]["request"]["body"] == twice[0][1]["request"]["body"]
    responses = {json.loads(l)["case_id"]: json.loads(l)["response"]["status"]
                 for l in (out / "output" / "data" / "responses.jsonl").read_text(encoding="utf-8").splitlines()}
    assert responses[twice[0][1]["case_id"]] == 409 and responses[twice[0][0]["case_id"]] == 201


def test_oversize_batch_is_written_apart_with_a_413(tmp_path):
    out, _ = pack(tmp_path, config_with("BATCH_SIZE_VIOLATION", CASES[6][1]))
    data = out / "output" / "data"
    assert len(json.loads((data / "batch_request_oversize.json").read_text(encoding="utf-8"))["body"]["items"]) == 26
    assert json.loads((data / "batch_response_oversize.json").read_text(encoding="utf-8"))["status"] == 413
    assert "BATCH-02" in (data / "expected_validation_outcomes.csv").read_text(encoding="utf-8")


def test_validator_misses_a_defect_that_was_repaired(tmp_path):
    """Test the tester: fix the planted header in the written file and the ledger row is reported as missed."""
    cfg = config_with("WRONG_CONTENT_TYPE", CASES[3][1])
    out, _ = pack(tmp_path, cfg)
    path = out / "output" / "data" / "requests.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace("text/plain", "application/json"), encoding="utf-8")
    summary = validate(out, SCHEMA, cfg, write=False)["summary"]
    assert summary["status"] == "FAIL" and summary["missed_defects"] == 1


def test_validator_finds_a_malformed_body_nobody_planted(tmp_path):
    cfg = config_with("UNKNOWN_FIELD", CASES[1][1])
    out, _ = pack(tmp_path, cfg)
    path = out / "output" / "data" / "requests.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["request"]["body"] = json.dumps(first["request"]["body"])[:-1] + ",}"
    lines[0] = json.dumps(first)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary = validate(out, SCHEMA, cfg, write=False)["summary"]
    assert summary["unexplained_findings"] >= 1


def test_api_only_defects_are_refused_in_dataset_mode():
    from synthforge.planner import make_plan

    schema = json.loads(open("samples/etl/library_loans.canonical.json", encoding="utf-8").read())
    cfg = json.loads(open("samples/etl/config.json", encoding="utf-8").read())
    cfg["defects"] = [{"id": "D01", "defect_id": "MALFORMED_JSON", "target": {"entity": "members"}, "count": 1}]
    plan = make_plan(schema, cfg)
    assert plan.ledger == [] and "API mode" in plan.report["shortfalls"][0]["reason"]


def test_full_sample_config_passes():
    cfg = base_config("api")
    result = make_api_plan(SCHEMA, cfg)
    assert result.shortfalls == []
    assert {e.defect_id for e in result.ledger} >= {d for d, *_ in CASES} | {"RESPONSE_CONTRACT_BREAK"}
