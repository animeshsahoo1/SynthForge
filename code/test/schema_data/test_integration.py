"""How other modules call module 1: plain dicts in, rows out, same results, through the runner too."""

import json
from pathlib import Path

import pytest

from synthforge.generate import ConfigError, clear_cache, generate, get_context, resolve_volumes
from synthforge.generate.conformance import check_rows
from synthforge.model import Config, Schema
from synthforge.schema_service import SchemaImportError

DEMO = Path(__file__).resolve().parents[3] / "samples" / "etl"


@pytest.fixture(scope="module")
def schema_dict():
    return json.loads((DEMO / "library_loans.canonical.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def config_dict():
    return json.loads((DEMO / "config.json").read_text(encoding="utf-8"))


def all_rows(schema, config):
    names = [e["name"] if isinstance(e, dict) else e.name for e in (schema["entities"] if isinstance(schema, dict) else schema.entities)]
    return {n: list(generate(schema, config, n)) for n in names}


# ---- the call shape of Stages.generate and make_plan -----------------------------------------------------

def test_plain_dicts_and_models_give_the_same_rows(schema_dict, config_dict):
    """The runner passes JSON dicts; typed models give identical rows."""
    from_dicts = all_rows(schema_dict, config_dict)
    from_models = all_rows(Schema.model_validate(schema_dict), Config.model_validate(config_dict))
    assert from_dicts == from_models


def test_dict_output_is_clean_and_counts_match(schema_dict, config_dict):
    """Rows generated from dicts pass every check, and resolve_volumes(dicts) is exact."""
    data = all_rows(schema_dict, config_dict)
    schema, config = Schema.model_validate(schema_dict), Config.model_validate(config_dict)
    assert check_rows(schema, data, config, counts=resolve_volumes(schema_dict, config_dict)) == []


def test_calls_for_the_same_run_share_one_context(schema_dict, config_dict):
    """Entity-by-entity calls (and later output formats) reuse the key pools instead of rebuilding them."""
    clear_cache()
    first = get_context(schema_dict, config_dict)
    list(generate(schema_dict, config_dict, "loans"))
    assert get_context(json.loads(json.dumps(schema_dict)), json.loads(json.dumps(config_dict))) is first
    clear_cache()
    assert get_context(schema_dict, config_dict) is not first


def test_a_changed_seed_is_a_different_run(schema_dict, config_dict):
    """The cache is keyed on the whole config: another seed never gets the old rows."""
    other = dict(config_dict, seed=config_dict["seed"] + 1)
    assert [r["member_id"] for r in generate(schema_dict, config_dict, "members")] != \
           [r["member_id"] for r in generate(schema_dict, other, "members")]


def test_rows_can_be_edited_without_changing_later_runs(schema_dict, config_dict):
    """Module 2 mutates rows to inject defects; that must not leak into the next generate() call."""
    rows = list(generate(schema_dict, config_dict, "members"))
    rows[0]["email"] = "tampered"
    assert list(generate(schema_dict, config_dict, "members"))[0]["email"] != "tampered"


# ---- errors other modules will see --------------------------------------------------------------------------

def test_bad_dicts_give_readable_errors(schema_dict, config_dict):
    """A broken schema or config dict raises SchemaImportError or ConfigError with 'where: reason' lines."""
    broken = json.loads(json.dumps(schema_dict))
    broken["entities"][0]["fields"][0]["type"] = "blob"
    with pytest.raises(SchemaImportError, match=r"entities\[0\]\.fields\[0\]\.type"):
        resolve_volumes(broken, config_dict)
    with pytest.raises(ConfigError, match="seed"):
        resolve_volumes(schema_dict, dict(config_dict, seed=True))
    with pytest.raises(ConfigError, match="volume.members: -4 is negative"):
        resolve_volumes(schema_dict, dict(config_dict, volume=dict(config_dict["volume"], members=-4)))


def test_unknown_entity_fails_before_any_row(schema_dict, config_dict):
    """generate() for an entity that is not in the schema raises at once, not at the first row."""
    with pytest.raises(KeyError):
        generate(schema_dict, config_dict, "ghosts")


# ---- through module 3's runner (runs once the runner is merged into this branch) ---------------------------

def test_runner_writes_exactly_what_resolve_volumes_promised(schema_dict, config_dict, tmp_path):
    """Module 3's run() with our generate: record counts equal resolve_volumes, and the same seed repeats the pack."""
    try:
        from synthforge.runner import Stages, run
    except ImportError:
        pytest.skip("module 3's runner is not merged into this branch yet")
    stages = Stages(generate=generate)
    config = dict(config_dict, outputs={"formats": ["csv", "json", "jsonl"], "file_naming": "data/<format>/<entity>.<ext>"})
    first = run(schema_dict, config, tmp_path / "a", stages)
    second = run(schema_dict, config, tmp_path / "b", stages)
    assert first.manifest["record_counts"] == resolve_volumes(schema_dict, config)
    assert first.manifest["fingerprint"] == second.manifest["fingerprint"]
    other = run(schema_dict, dict(config, seed=1), tmp_path / "c", stages)
    assert other.manifest["fingerprint"] != first.manifest["fingerprint"]


# ---- the command-line preview -----------------------------------------------------------------------------

def test_preview_command_succeeds_on_the_demo_and_refuses_a_bad_config(tmp_path, capsys):
    """`python -m synthforge.generate` exits 0 with a clean accuracy check, and 2 listing the problems for a bad config."""
    from synthforge.generate.__main__ import main
    assert main([str(DEMO / "config.json"), "--rows", "1"]) == 0
    assert "ACCURACY CHECK: 0 problems" in capsys.readouterr().out
    bad = json.loads((DEMO / "config.json").read_text(encoding="utf-8"))
    bad["volume"]["members"] = -5
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    assert main([str(path), "--schema", str(DEMO / "library_loans.canonical.json")]) == 2
    assert "volume.members: -5 is negative" in capsys.readouterr().out
