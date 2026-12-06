"""Gap E: configuration management (requirement 16): save, version, clone, diff, share as files, rerun."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from synthforge.report.rerun import compare_runs
from synthforge.store.cli import ConfigStore, StoreError, diff, main, set_path

ROOT = Path(__file__).resolve().parents[3]
CONFIG = json.loads((ROOT / "samples/etl/config_small_defects.json").read_text()) \
    if (ROOT / "samples/etl/config_small_defects.json").is_file() else None
SCHEMA = json.loads((ROOT / "samples/etl/library_loans.canonical.json").read_text())


@pytest.fixture
def cfg():
    c = json.loads((ROOT / "samples/etl/config_small_defects.json").read_text())
    c["outputs"] = {"formats": ["csv", "json"]}
    return c


@pytest.fixture
def store(tmp_path):
    return ConfigStore(tmp_path / "configs")


def test_save_versions_and_no_duplicates(store, cfg):
    assert store.ids() == [] and store.save(cfg, SCHEMA, "first") == 1
    assert store.save(cfg, SCHEMA) == 1                                   # identical: same version
    assert store.save({**cfg, "config_version": "9.9"}, SCHEMA) == 1      # bookkeeping fields do not count
    changed = {**cfg, "seed": 42}
    assert store.save(changed, note="new seed") == 2                     # schema carried over from v1
    assert store.get(cfg["config_id"])["seed"] == 42 and store.get(cfg["config_id"], 1)["seed"] == cfg["seed"]
    assert store.get(cfg["config_id"], 2)["config_version"] == "2"
    assert store.schema(cfg["config_id"], 2) == SCHEMA
    vs = store.versions(cfg["config_id"])
    assert [v["version"] for v in vs] == [1, 2] and [v["note"] for v in vs] == ["first", "new seed"]
    assert store.ids() == [cfg["config_id"]]
    assert store.save(changed, {**SCHEMA, "schema_version": "2.0.0"}) == 3   # a new schema is a new version
    files = sorted(p.name for p in (store.root / cfg["config_id"]).iterdir())
    assert files == ["index.json", "v1.json", "v1.schema.json", "v2.json", "v2.schema.json", "v3.json", "v3.schema.json"]


BAD_CONFIGS = [
    ({"config_id": "../etc", "seed": 1, "schema": {}}, "config_id"),
    ({"config_id": "", "seed": 1, "schema": {}}, "config_id"),
    ({"seed": 1, "schema": {}}, "config_id"),
    ({"config_id": "ok", "schema": {}}, "not valid"),                           # seed missing
    ({"config_id": "ok", "seed": 1, "schema": {}, "note": "password=hunter2secret token=ghp_abcdefghijklmnopqrstuvwxyz0123456789"},
     "privacy"),
    ("not a dict", "JSON object"),
]


def test_save_refuses_with_a_reason(store):
    for bad, msg in BAD_CONFIGS:
        with pytest.raises(StoreError, match=msg):
            store.save(bad)


def test_missing_config_version_and_schema(tmp_path, store, cfg):
    with pytest.raises(StoreError, match="no saved config"):
        store.get("nope")
    store.save(cfg, SCHEMA)
    with pytest.raises(StoreError, match="no version 7"):
        store.get(cfg["config_id"], 7)
    other = ConfigStore(tmp_path / "noschema")
    other.save(cfg)
    with pytest.raises(StoreError, match="without its schema"):
        other.rerun(cfg["config_id"], tmp_path / "x")


def test_clone_with_changes_and_lineage(store, cfg):
    store.save(cfg, SCHEMA)
    assert store.clone(cfg["config_id"], "my-copy", changes={"seed": 5, "volume.members": 10}) == 1
    copy = store.get("my-copy")
    assert copy["config_id"] == "my-copy" and copy["seed"] == 5 and copy["volume"]["members"] == 10
    assert copy["cloned_from"] == {"config_id": cfg["config_id"], "version": 1}
    assert store.schema("my-copy") == SCHEMA
    with pytest.raises(StoreError, match="already exists"):
        store.clone(cfg["config_id"], "my-copy")


def check_pure_diff():
    """Pure diff of two configs (run from the store diff test)."""
    a = {"seed": 1, "volume": {"x": 5}, "defects": [{"id": "D1", "count": 2}, {"id": "D2", "count": 1}], "f": [1, 2]}
    b = {"seed": 2, "volume": {"x": 5, "y": 3}, "defects": [{"id": "D2", "count": 4}, {"id": "D1", "count": 2}],
         "f": [1], "new": True}
    got = {(d["path"], d["change"]): (d["old"], d["new"]) for d in diff(a, b)}
    assert got == {("seed", "changed"): (1, 2), ("volume.y", "added"): (None, 3),
                   ("defects.D2.count", "changed"): (1, 4), ("f[1]", "removed"): (2, None), ("new", "added"): (None, True)}
    assert diff(a, a) == [] and diff({"x": 1}, {"x": 1.0}) == [{"path": "x", "change": "changed", "old": 1, "new": 1.0}]
    assert diff({"d": [{"id": "A"}, {"id": "A"}]}, {"d": [{"id": "A"}]})[0]["path"] == "d[1]"   # repeated ids: by position


def test_store_diff_and_set_path(store, cfg):
    check_pure_diff()
    store.save(cfg, SCHEMA)
    store.save({**cfg, "seed": 99})
    assert store.diff((cfg["config_id"], 1), (cfg["config_id"], 2)) == [
        {"path": "seed", "change": "changed", "old": cfg["seed"], "new": 99}]
    d = {"a": 1}
    set_path(d, "a.b.c", 3)
    assert d == {"a": {"b": {"c": 3}}}


def test_export_import_round_trip(tmp_path, store, cfg):
    store.save(cfg, SCHEMA)
    shared = store.export(cfg["config_id"])
    other = ConfigStore(tmp_path / "elsewhere")
    cid, v = other.import_file(json.dumps(shared))
    assert (cid, v) == (cfg["config_id"], 1) and other.get(cid) == store.get(cid) and other.schema(cid) == SCHEMA
    cid2, v2 = other.import_file({**cfg, "config_id": "bare"})           # a bare config also imports
    assert (cid2, v2) == ("bare", 1) and other.schema("bare") is None
    for bad, msg in (("{not json", "not JSON"), (json.dumps([1, 2]), "no config"),
                     ("INSERT INTO customers VALUES ('Jane', 'jane@corp.com');", "privacy")):
        with pytest.raises(StoreError, match=msg):
            other.import_file(bad)


def test_rerun_is_identical_and_variation_is_recorded(tmp_path, store, cfg):
    store.save(cfg, SCHEMA)
    a, va = store.rerun(cfg["config_id"], tmp_path / "a")
    b, vb = store.rerun(cfg["config_id"], tmp_path / "b")
    assert va == vb == 1 and a.manifest["fingerprint"] == b.manifest["fingerprint"]
    assert compare_runs(a.pack_root / "output", b.pack_root / "output")["identical"]
    c, vc = store.rerun(cfg["config_id"], tmp_path / "c", changes={"seed": 777})
    assert vc == 2 and c.manifest["fingerprint"] != a.manifest["fingerprint"]
    assert store.get(cfg["config_id"], 2)["derived_from"] == {"config_id": cfg["config_id"], "version": 1}
    old, _ = store.rerun(cfg["config_id"], tmp_path / "d", version=1)     # an old version still reruns exactly
    assert old.manifest["fingerprint"] == a.manifest["fingerprint"]


def test_cli(tmp_path, cfg, capsys):
    root = tmp_path / "cs"
    (tmp_path / "c.json").write_text(json.dumps(cfg))
    (tmp_path / "s.json").write_text(json.dumps(SCHEMA))
    run = lambda *a: (main(["--root", str(root), *a]), capsys.readouterr())
    code, out = run("save", str(tmp_path / "c.json"), "--schema", str(tmp_path / "s.json"), "--note", "cli")
    assert code == 0 and json.loads(out.out) == {"config_id": cfg["config_id"], "version": 1}
    assert json.loads(run("list")[1].out) == [cfg["config_id"]]
    assert json.loads(run("clone", cfg["config_id"], "c2")[1].out)["version"] == 1
    assert json.loads(run("diff", cfg["config_id"], "c2@1")[1].out)[0]["path"] == "config_id"
    run("export", cfg["config_id"], str(tmp_path / "e.json"))
    assert json.loads((tmp_path / "e.json").read_text())["format"] == "synthforge-config/1"
    code, out = run("rerun", cfg["config_id"], str(tmp_path / "pack"), "--seed", "12")
    assert code == 0 and json.loads(out.out)["version"] == 2
    assert json.loads(run("versions", cfg["config_id"])[1].out)[1]["derived_from"]["version"] == 1
    code, out = run("show", "ghost")
    assert code == 1 and "no saved config" in out.err
