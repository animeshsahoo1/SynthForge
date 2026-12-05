# STAND-IN: replaced at merge by person 1 (synthforge.model)
"""Generation config and profile loading."""
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class DefectRule:
    id: str
    defect_id: str
    target: dict
    count: int | None = None
    percentage: float | None = None
    record_positions: list | None = None
    weight: float | None = None
    params: dict = field(default_factory=dict)


@dataclass
class Config:
    config_id: str
    seed: object
    mode: str
    profile: str
    quality_mix: dict
    defects: list
    boundary_cases: list
    anomaly_checks: list
    formats: list
    raw: dict


def parse_config(raw: dict) -> Config:
    def rule(d: dict, default_defect: str | None = None) -> DefectRule:
        known = {k: d[k] for k in DefectRule.__dataclass_fields__ if k in d}
        if default_defect:
            known.setdefault("defect_id", default_defect)
        return DefectRule(**known)

    return Config(
        config_id=raw.get("config_id", "config"),
        seed=raw.get("seed", 0),
        mode=raw.get("mode", "dataset"),
        profile=raw.get("profile", "custom"),
        quality_mix=raw.get("quality_mix", {}),
        defects=[rule(d) for d in raw.get("defects", [])],
        boundary_cases=[rule(d, "BOUNDARY_VALUE") for d in raw.get("boundary_cases", [])],
        anomaly_checks=raw.get("anomaly_checks", []),
        formats=raw.get("outputs", {}).get("formats", []),
        raw=raw,
    )


def load_json(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_config(path) -> Config:
    return parse_config(load_json(path))
