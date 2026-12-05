"""The four demo modes the UI offers, and where their schema and base config live (``samples/<folder>/``).

UI mode -> folder: ``etl`` and ``form`` are dataset mode, ``pipeline`` and ``api`` are the other two modes.
The base config holds everything the UI cannot edit (distributions, pipeline and api sections, boundary parameters);
the scenario from the UI is laid on top of it (see ``scenario.py``).
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

ROOT = Path(os.environ.get("SYNTHFORGE_ROOT") or Path(__file__).resolve().parents[4])
SAMPLES = Path(os.environ.get("SYNTHFORGE_SAMPLES_DIR") or ROOT / "samples")

MODES = ("etl", "pipeline", "api", "form")
CONFIG_NAMES = {"etl": "config_demo.json"}  # default: config.json


class SampleMissing(LookupError):
    pass


def folder(mode: str) -> Path:
    if mode not in MODES:
        raise SampleMissing(f"unknown mode {mode!r}; choose one of {', '.join(MODES)}")
    return SAMPLES / mode


@lru_cache(maxsize=None)
def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def base_config(mode: str, size: str = "small") -> dict:
    """The mode's sample config. ``size="big"`` is the large-volume variant (``config_big.json``, same schema)."""
    if size not in ("small", "big"):
        raise SampleMissing(f"unknown sample size {size!r}; choose small or big")
    path = folder(mode) / ("config_big.json" if size == "big" else CONFIG_NAMES.get(mode, "config.json"))
    if not path.is_file():
        raise SampleMissing(f"no sample config for mode {mode!r} ({path.relative_to(ROOT) if path.is_relative_to(ROOT) else path})")
    return json.loads(json.dumps(_load(path)))  # a copy: callers change it


def sample_schema(mode: str) -> dict:
    config = base_config(mode)
    name = Path((config.get("schema") or {}).get("path", "")).name
    path = folder(mode) / name
    if not name or not path.is_file():
        candidates = sorted(folder(mode).glob("*.canonical.json"))
        if not candidates:
            raise SampleMissing(f"no sample schema for mode {mode!r}")
        path = candidates[0]
    return json.loads(json.dumps(_load(path)))


def load_drift_schema(config: dict) -> dict | None:
    """The schema a pipeline's events drift to (SCHEMA_DRIFT ``to_schema``), looked up from the repo root or samples."""
    for rule in config.get("defects", []):
        name = (rule.get("params") or {}).get("to_schema")
        if rule.get("defect_id") != "SCHEMA_DRIFT" or not name:
            continue
        for base in (ROOT, SAMPLES, SAMPLES / "pipeline"):
            for candidate in (base / name, base / Path(name).name):
                if candidate.is_file():
                    return json.loads(candidate.read_text(encoding="utf-8"))
    return None
