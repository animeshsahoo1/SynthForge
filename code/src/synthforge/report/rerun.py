"""Reproducibility check between two output folders."""

import hashlib
from pathlib import Path


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare_runs(first, second):
    """Reproducibility check: compare SHA-256 of data files and the ledger."""
    def hashes(root):
        root = Path(root)
        paths = [p for p in (root / "data").rglob("*") if p.is_file()]
        paths += [p for p in [root / "anomaly_ledger.csv"] if p.is_file()]
        return {p.relative_to(root).as_posix(): _sha256(p) for p in paths}

    a, b = hashes(first), hashes(second)
    different = sorted(name for name in set(a) | set(b) if a.get(name) != b.get(name))
    return {"identical": bool(a) and not different, "files": len(set(a) | set(b)),
            "different": different}
