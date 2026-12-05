from synthforge.defects.adapters.rng import stream
from packs_util import P01, P02, P03, P04, P05, SAMPLE, clean_rows, pack_config, pack_schema, profile


def test_all_pack_schemas_and_configs_load():
    for name in (P01, P02, P03, P04, P05):
        assert pack_schema(name).entities
        assert pack_config(name).config_id


def test_all_nine_profiles_load():
    ids = sorted(p.stem for p in (SAMPLE / "02_generation_config" / "profiles").glob("*.json"))
    assert len(ids) == 9
    assert all(profile(i)["profile_id"] == i for i in ids)


def test_p01_rows_read_typed():
    rows = clean_rows(P01)
    assert sum(map(len, rows.values())) == 362
    assert len(rows["order_items"]) == 193
    assert isinstance(rows["order_items"][0]["quantity"], int)


def test_p05_clean_rows_rebuilt():
    rows = clean_rows(P05)["registrations"]
    assert len(rows) == 30
    assert rows[12]["first_name"] == "Yuki"
    assert rows[22]["last_name"] == "Rivera"


def test_stream_is_stable_and_independent():
    assert stream(1, "a").random() == stream(1, "a").random()
    assert stream(1, "a").random() != stream(1, "b").random()
    assert stream("2026-11", "x").random() == stream("2026-11", "x").random()


def test_nested_field_lookup():
    schema = pack_schema(P04)
    assert schema.entity("appointment_request").field("vehicle.plate").pattern
