"""The custom profile is a template of <placeholders>; unfilled blanks must mean 'not set', never crash."""
import json

from synthforge.defects.planner.profile import clean
from packs_util import SAMPLE


def test_the_organisers_custom_template_loses_its_placeholders():
    """quality_mix shares and the placeholder defect suggestion disappear; real keys stay."""
    custom = json.loads((SAMPLE / "02_generation_config" / "profiles" / "custom.json").read_text(encoding="utf-8"))
    cleaned = clean(custom)
    assert cleaned["quality_mix"] == {} and cleaned["suggested_defects"] == []
    assert cleaned["profile_id"] == "custom"


def test_real_values_are_kept_and_partial_placeholders_dropped():
    """A filled-in copy is untouched; a half-filled one keeps what is real."""
    filled = {"quality_mix": {"bad_pct": 10, "anomaly_pct": 5},
              "suggested_defects": [{"defect_id": "NULL_VALUE", "weight": 2, "params": {}}]}
    assert clean(filled) == filled
    half = {"quality_mix": {"bad_pct": 10, "anomaly_pct": "<0-100>"},
            "suggested_defects": [{"defect_id": "OUT_OF_RANGE", "weight": "<number>", "params": {"mode": "<mode>"}}]}
    assert clean(half) == {"quality_mix": {"bad_pct": 10},
                           "suggested_defects": [{"defect_id": "OUT_OF_RANGE", "params": {}}]}


def test_missing_or_empty_profile_is_fine():
    """None and {} come back as an empty profile."""
    assert clean(None) == {} and clean({}) == {}
