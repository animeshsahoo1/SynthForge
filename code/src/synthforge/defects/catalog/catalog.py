"""The organisers' defect catalog."""
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CatalogEntry:
    defect_id: str
    name: str
    case_class: str  # bad | anomaly | boundary_valid
    compatible_types: str
    targeting: str
    parameters: dict
    expected_check: str


def load_catalog(path) -> dict:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return {
        d["defect_id"]: CatalogEntry(d["defect_id"], d["name"], d["class"], d["compatible_types"], d["targeting"],
                                     d["parameters"], d["expected_check"])
        for d in raw["defects"]
    }
