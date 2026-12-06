"""Text dates and real date objects must give the same defects: nothing is silently lost on either shape."""
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))

from run_defect_pack import run  # noqa: E402
from synthforge.defects.adapters import native  # noqa: E402
from packs_util import P01, P02, P03, P04, P05  # noqa: E402


def outcome(pack, seed):
    result = run(pack, seed)
    if hasattr(result, "report"):
        shortfalls = result.report["shortfalls"]
    else:
        shortfalls = result.shortfalls
    return {"ledger_rows": len(result.ledger),
            "by_check": sorted(Counter((e.defect_id, e.expected_check, e.case_class) for e in result.ledger).items()),
            "shortfalls": len(shortfalls)}


@pytest.mark.parametrize("seed", [None, 3])
def test_text_and_real_dates_give_the_same_defects(seed):
    """Per pack (checked in a loop) and seed: same ledger rows, same defect and check mix, same shortfalls."""
    for pack in (P01, P02, P03, P04, P05):
        native.NATIVE = False
        as_text = outcome(pack, seed)
        native.NATIVE = True
        as_objects = outcome(pack, seed)
        assert as_objects == as_text, f"{pack} seed={seed}"
