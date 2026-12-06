"""Saved configurations: save, version, clone, share as a file, reopen (requirement 16)."""

import json

import pytest

from synthforge.store import ConfigStore, StoreError

SCHEMA = {"schema_id": "s", "entities": [{"name": "t", "fields": [{"name": "id", "type": "string"}]}]}
SCENARIO = {"profileId": "valid", "seed": "1", "volume": {"t": 10}}


@pytest.fixture
def store(tmp_path):
    return ConfigStore(tmp_path / "store")


def test_save_gives_version_one_and_lists_it(store):
    saved = store.save("My config", "etl", SCHEMA, SCENARIO)
    assert saved["version"] == 1 and saved["id"].startswith("cfg-") and saved["unchanged"] is False
    [row] = store.list()
    assert (row["name"], row["mode"], row["version"], row["versions"], row["entities"]) == ("My config", "etl", 1, 1, ["t"])


def test_saving_a_change_makes_a_new_version_and_the_old_one_stays_readable(store):
    first = store.save("c", "etl", SCHEMA, SCENARIO)
    second = store.save("c", "etl", SCHEMA, {**SCENARIO, "seed": "2"}, config_id=first["id"], note="other seed")
    assert second["version"] == 2 and second["note"] == "other seed"
    assert store.get(first["id"])["scenario"]["seed"] == "2"                 # latest by default
    assert store.get(first["id"], 1)["scenario"]["seed"] == "1"               # earlier version untouched
    assert [v["version"] for v in store.versions(first["id"])] == [1, 2]
    assert store.versions(first["id"])[0]["hash"] != store.versions(first["id"])[1]["hash"]


def test_saving_the_same_content_again_does_not_make_a_version(store):
    first = store.save("c", "etl", SCHEMA, SCENARIO)
    again = store.save("c", "etl", SCHEMA, SCENARIO, config_id=first["id"])
    assert again["unchanged"] is True and again["version"] == 1 and len(store.versions(first["id"])) == 1


def test_a_rename_alone_is_a_new_version(store):
    first = store.save("old name", "etl", SCHEMA, SCENARIO)
    renamed = store.save("new name", "etl", SCHEMA, SCENARIO, config_id=first["id"])
    assert renamed["version"] == 2 and store.list()[0]["name"] == "new name"


def test_clone_is_independent_and_remembers_where_it_came_from(store):
    a = store.save("base", "api", SCHEMA, SCENARIO)
    store.save("base", "api", SCHEMA, {**SCENARIO, "seed": "9"}, config_id=a["id"])
    b = store.clone(a["id"], version=1)
    assert b["id"] != a["id"] and b["name"] == "base (copy)" and b["version"] == 1
    assert b["scenario"]["seed"] == "1" and b["parent"] == {"id": a["id"], "version": 1, "name": "base"}
    store.save("base (copy)", "api", SCHEMA, {**SCENARIO, "seed": "5"}, config_id=b["id"])
    assert store.get(a["id"])["scenario"]["seed"] == "9"                       # the original did not move
    assert store.get(b["id"])["parent"]["id"] == a["id"]                       # a new version keeps the origin


def test_export_then_import_gives_the_same_content_as_a_new_configuration(store, tmp_path):
    a = store.save("shared", "form", SCHEMA, SCENARIO)
    text = json.dumps(store.export(a["id"]))
    other = ConfigStore(tmp_path / "somebody-else")
    got = other.import_file(json.loads(text))
    assert got["id"] != a["id"] and got["hash"] == a["hash"] and got["name"] == "shared" and got["version"] == 1
    assert "imported from a file" in got["note"]


def test_delete_removes_every_version(store):
    a = store.save("x", "etl", SCHEMA, SCENARIO)
    store.save("x", "etl", SCHEMA, {**SCENARIO, "seed": "2"}, config_id=a["id"])
    store.delete(a["id"])
    assert store.list() == []
    with pytest.raises(StoreError, match="No saved configuration"):
        store.get(a["id"])


def test_bad_saves_are_refused_with_a_reason(store):
    cases = [
        (("", "etl", SCHEMA, SCENARIO), "Give the configuration a name"),
        (("x" * 81, "etl", SCHEMA, SCENARIO), "longer than 80"),
        (("x", "nope", SCHEMA, SCENARIO), "mode must be"),
        (("x", "etl", None, SCENARIO), "needs a schema and a scenario"),
        (("x", "etl", SCHEMA, None), "needs a schema and a scenario"),
    ]
    for args, message in cases:
        with pytest.raises(StoreError, match=message):
            store.save(*args)
    assert store.list() == []


def test_unknown_or_unsafe_ids_are_not_found(store):
    for bad in ["cfg-nope", "../etc", "cfg-12345678", ""]:
        with pytest.raises(StoreError) as caught:
            store.get(bad)
        assert caught.value.code == "config-not-found", bad


def test_a_version_that_does_not_exist_is_not_found(store):
    a = store.save("x", "etl", SCHEMA, SCENARIO)
    with pytest.raises(StoreError) as caught:
        store.get(a["id"], 7)
    assert caught.value.code == "version-not-found"


@pytest.mark.parametrize("data,message", [
    ({"hello": 1}, "not a SynthForge configuration file"),
    ([1, 2], "not a SynthForge configuration file"),
    ({"format": "synthforge-config", "format_version": 99}, "newer SynthForge"),
    ({"format": "synthforge-config", "format_version": 1, "name": "x", "mode": "etl"}, "needs a schema and a scenario"),
])
def test_bad_files_are_refused(store, data, message):
    with pytest.raises(StoreError, match=message):
        store.import_file(data)
