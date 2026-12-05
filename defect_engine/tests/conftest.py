import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from packs_util import SAMPLE  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _require_samples():
    if not SAMPLE.is_dir():
        pytest.skip(f"sample data not found at {SAMPLE}; set SYNTHFORGE_SAMPLE_DIR")
