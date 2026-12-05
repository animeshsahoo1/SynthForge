"""Where every file of a pack goes. Fixed names only, never timestamps."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping

from synthforge.writers import EXTENSIONS
from synthforge.writers.render import to_json

NOTICE = """# Synthetic data notice

Every value in this pack was generated from a fictional schema definition by SynthForge.
No real customer, employee or production data was used, loaded or sampled.
Emails use example.test, websites example.com, phone numbers +1-555-0100 to +1-555-0199.
Some records contain deliberate defects; each one is listed in output/anomaly_ledger.csv.
"""


class PackLayout:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.input_dir = self.root / "input"
        self.output_dir = self.root / "output"
        self.data_dir = self.output_dir / "data"
        self.config_path = self.input_dir / "generation_config.json"
        self.schema_path = self.input_dir / "schema.canonical.json"
        self.ledger_path = self.output_dir / "anomaly_ledger.csv"
        self.manifest_path = self.output_dir / "manifest.json"
        self.notice_path = self.root / "SYNTHETIC_DATA_NOTICE.md"

    def data_path(self, fmt: str, entity: str) -> Path:
        return self.data_dir / fmt / f"{entity}.{EXTENSIONS.get(fmt, fmt)}"

    def sql_path(self, schema_id: str) -> Path:
        return self.schema_file("sql_insert", f"{schema_id}_inserts")

    def schema_file(self, fmt: str, schema_id: str) -> Path:
        """One file for all entities: output/data/<fmt>/<stem>.<ext> (sql_insert, xlsx, sqlite, postgres).
        Pass writers.schema_file_stem(fmt, schema) as the stem to get the samples' names."""
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", str(schema_id)).lstrip(".") or "data"
        return self.data_dir / fmt / f"{safe}.{EXTENSIONS.get(fmt, fmt)}"

    def relative(self, path: Path | str) -> str:
        """Pack-relative path with forward slashes, as written in the manifest."""
        return Path(path).resolve().relative_to(self.root.resolve()).as_posix()

    def write_inputs(self, schema: Mapping[str, Any], config: Mapping[str, Any]) -> None:
        """Copy the schema and config used, so the download is self-contained and rerunnable."""
        self.input_dir.mkdir(parents=True, exist_ok=True)
        for path, obj in ((self.config_path, config), (self.schema_path, schema)):
            path.write_bytes((to_json(obj, indent=2) + "\n").encode("utf-8"))
        self.notice_path.write_bytes(NOTICE.encode("utf-8"))
