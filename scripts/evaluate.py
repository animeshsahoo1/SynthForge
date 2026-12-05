"""Evaluate the sample configs end to end and write docs/EVALUATION.md.

    python scripts/evaluate.py                      the four configs in samples/configs/
    python scripts/evaluate.py my_config.json --md report.md --json report.json
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code" / "src"))

from synthforge.report.evaluate import main  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--md" not in args:
        args += ["--md", str(ROOT / "docs" / "EVALUATION.md"), "--json", str(ROOT / "docs" / "evaluation.json")]
    sys.exit(main(args))
