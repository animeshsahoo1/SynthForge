import csv
from collections import Counter

import pytest

from synthforge.defects.adapters.api_rows import read_api_pack
from synthforge.defects.ledger import read_ledger, write_ledger
from synthforge.defects.providers import api
from helpers import catalog
from oracle import findings
from packs_util import P04, pack_config, pack_dir, pack_schema, profile


def run(seed=None):
    schema, config = pack_schema(P04), pack_config(P04)
    if seed is not None:
        config.seed = seed
    return schema, api.run(schema, config, catalog(), read_api_pack(pack_dir(P04), schema), profile("negative"),
                           pack_id=P04)


def sample_outcomes():
    with open(pack_dir(P04) / "output" / "data" / "expected_validation_outcomes.csv", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_clean_bodies_are_clean():
    schema = pack_schema(P04)
    rows = read_api_pack(pack_dir(P04), schema)
    assert {k: len(v) for k, v in rows.items()} == {"appointment_request": 28, "appointment_created": 4}
    assert findings(schema, rows) == []


def test_p04_ledger_and_outcomes_match_the_sample():
    _, result = run()
    assert result.shortfalls == []
    sample = read_ledger(pack_dir(P04) / "output" / "anomaly_ledger.csv")
    shape = lambda ledger: Counter((e.config_rule_id, e.defect_id, e.entity, e.field, e.expected_check) for e in ledger)
    assert shape(result.ledger) == shape(sample)
    outcome = lambda c: (c["endpoint"], c["case_class"], str(c["expected_status"]), c["expected_errors"],
                         c["config_rule_ids"])
    assert Counter(map(outcome, result.cases)) == Counter(map(outcome, sample_outcomes()))
    assert [c["case_id"] for c in result.cases] == [o["case_id"] for o in sample_outcomes()]


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_every_case_fails_exactly_as_expected(seed):
    schema, result = run(seed)
    assert result.shortfalls == []
    for case in result.cases:
        found = [check for _, _, check in findings_for(schema, case)]
        wanted = [e.split(":", 1)[1] for e in case["expected_errors"].split(";") if e]
        assert found == wanted, case


def findings_for(schema, case):
    rows = {e.name: [] for e in schema.entities}
    rows[case["entity"]] = [case["body"]]
    return findings(schema, rows)


def test_deterministic(tmp_path):
    write_ledger(tmp_path / "a.csv", run()[1].ledger)
    write_ledger(tmp_path / "b.csv", run()[1].ledger)
    assert (tmp_path / "a.csv").read_bytes() == (tmp_path / "b.csv").read_bytes()


def test_bodies_carry_only_their_fields_and_the_case_tag():
    """A request body holds the schema's fields plus the internal _case_id (the case it belongs to). The generator's
    _row_id and _position are gone: they identify generator rows and mean nothing in a request."""
    schema, result = run()
    assert result.cases
    for case in result.cases:
        body = case["body"]
        assert body["_case_id"] == case["case_id"]
        assert not {"_row_id", "_position", "_batch"} & set(body)
        assert set(body) - {"_case_id"} <= {f.name for f in schema.entity(case["entity"]).fields}
