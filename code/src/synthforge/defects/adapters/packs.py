# STAND-IN: development helper to read the organisers' sample packs; dropped at merge
import os
from pathlib import Path

from . import config, native, rows, schema

SAMPLE = Path(os.environ.get(
    "SYNTHFORGE_SAMPLE_DIR",
    Path(__file__).resolve().parents[5] / "docs" / "Data and FAQs" / "UC08_SynthForge_Sample_Data" / "SynthForge_Sample_Data",
))
P01 = "P01_retail_orders_valid"
P02 = "P02_retail_orders_mixed_quality"
P03 = "P03_shipment_events_pipeline"
P04 = "P04_appointments_api_negative"
P05 = "P05_event_registration_boundary"


def pack_dir(name: str) -> Path:
    return SAMPLE / "03_sample_packs" / name


def pack_config(name: str):
    return config.load_config(pack_dir(name) / "input" / "generation_config.json")


def pack_schema(name: str):
    return schema.load_schema(SAMPLE / pack_config(name).raw["schema"]["path"])


def profile(profile_id: str) -> dict:
    return config.load_json(SAMPLE / "02_generation_config" / "profiles" / f"{profile_id}.json")


def clean_rows(name: str) -> dict:
    """Clean input for a CSV pack: P02 uses P01's rows; P05 is rebuilt from its ledger."""
    s = pack_schema(name)
    if name in (P01, P02):
        data = rows.read_pack_csv(pack_dir(P01), s)
    elif name == P05:
        data = rows.read_pack_csv(pack_dir(P05), s)
        data = rows.restore_originals(data, pack_dir(P05) / "output" / "anomaly_ledger.csv", s)
    else:
        raise ValueError(f"no clean CSV rows for {name}")
    return {e.name: native.native_rows(data[e.name], e) for e in s.entities}
