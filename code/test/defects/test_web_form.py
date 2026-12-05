"""Web form mode end to end: generator, engine, writers and validator, on two different forms."""
import json
from collections import Counter
from pathlib import Path

import pytest

from synthforge.planner import default_stages
from synthforge.runner import run
from synthforge.validate import validate
from packs_util import P05, SAMPLE, pack_config, pack_dir

FORMS = Path(__file__).resolve().parent / "fixtures" / "forms"


def registration():
    config = dict(pack_config(P05).raw)
    schema = json.loads((SAMPLE / config["schema"]["path"]).read_text(encoding="utf-8"))
    return schema, json.loads(json.dumps(config))


def library():
    return (json.loads((FORMS / "library_card.canonical.json").read_text(encoding="utf-8")),
            json.loads((FORMS / "library_card.config.json").read_text(encoding="utf-8")))


def everything(form):
    schema, config = form()
    config.pop("defects", None)
    config.pop("boundary_cases", None)
    config.update(boundary_pairs="all", bad_inputs="all",
                  volume={e["name"]: 160 for e in schema["entities"]}, outputs={"formats": ["csv", "json", "xlsx"]})
    return schema, config


def build(schema, config, folder, **options):
    return run(schema, config, folder, default_stages(validate=lambda root: validate(root, schema, config)), **options)


def ledger(result_folder):
    import csv
    with open(next(result_folder.rglob("anomaly_ledger.csv")), encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.mark.parametrize("form", [registration, library])
def test_every_limit_and_style_passes_the_validator(form, tmp_path):
    schema, config = everything(form)
    result = build(schema, config, tmp_path / "pack", make_zip=False)
    summary = result.manifest["results"]["summary"]
    assert (summary["status"], summary["missed_defects"], summary["unexplained_findings"]) == ("PASS", 0, 0)
    notes = " ".join(row["notes"] for row in ledger(tmp_path / "pack"))
    assert "just outside limit" in notes and "input style enum_wrong_case" in notes
    assert "multi-byte" in notes


@pytest.mark.parametrize("form", [registration, library])
def test_same_config_gives_identical_zip_bytes(form, tmp_path):
    schema, config = everything(form)
    config["outputs"] = {"formats": ["csv", "json"]}
    first = run(schema, config, tmp_path / "a", default_stages(), make_zip=True).zip_path.read_bytes()
    second = run(schema, config, tmp_path / "b", default_stages(), make_zip=True).zip_path.read_bytes()
    assert first == second


def test_sample_form_config_matches_the_sample_ledger(tmp_path):
    schema, config = registration()
    result = build(schema, config, tmp_path / "pack", make_zip=False)
    assert result.manifest["results"]["summary"]["status"] == "PASS"

    def shape(rows):
        return Counter((r["case_class"], r["defect_id"], r["field"], r["expected_check"]) for r in rows)

    assert shape(ledger(tmp_path / "pack")) == shape(ledger(pack_dir(P05) / "output"))
