import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests import helpers.py and packs_util.py by name

from packs_util import SAMPLE  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _require_samples():
    if not SAMPLE.is_dir():
        pytest.skip(f"sample data not found at {SAMPLE}; set SYNTHFORGE_SAMPLE_DIR")


@pytest.fixture(autouse=True, params=["text", "native"])
def row_shape(request):
    """Run every test twice: rows as the organisers' files give them (text dates), and as the generator gives them
    (real date and datetime objects, with the _row_id and _position tags)."""
    from synthforge.defects.adapters import native
    native.NATIVE = request.param == "native"
    yield request.param
    native.NATIVE = False
