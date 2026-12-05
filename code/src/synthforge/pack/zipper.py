"""Deterministic ZIP of a pack: sorted entries, fixed date, fixed permissions."""

from __future__ import annotations

import zipfile
from pathlib import Path

FIXED_DATE = (2026, 1, 1, 0, 0, 0)


def write_zip(pack_root: Path, zip_path: Path) -> Path:
    pack_root, zip_path = Path(pack_root), Path(zip_path)
    # Sort by the path as plain text: Path ordering ignores capitals on Windows, which would change the ZIP bytes.
    files = sorted((p for p in pack_root.rglob("*") if p.is_file() and p.resolve() != zip_path.resolve()),
                   key=lambda p: p.relative_to(pack_root).as_posix())
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in files:
            info = zipfile.ZipInfo(p.relative_to(pack_root).as_posix(), date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 3
            zf.writestr(info, p.read_bytes())
    return zip_path
