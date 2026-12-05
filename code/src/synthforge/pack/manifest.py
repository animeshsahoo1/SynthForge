"""Manifest in the organisers' shape (see P02 output/manifest.json).

`results` is null here; module 4's validator fills it after re-reading the files.
`generated_at` is only included when the caller passes one, so reruns stay identical.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Iterable, Mapping

from synthforge.writers.base import FileInfo, sha256_file
from synthforge.writers.render import to_json

GENERATOR = {"name": "synthforge", "version": "0.1.0"}


def fingerprint(outputs: Iterable[Mapping[str, Any]]) -> str:
    """One hash for the whole pack: SHA-256 over sorted 'path sha256' lines."""
    lines = sorted(f"{o['path']} {o['sha256']}" for o in outputs)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def expected_quality(ledger: Iterable[Mapping[str, Any]], record_counts: Mapping[str, int]) -> dict[str, Any]:
    """What the validator should find, as in the organisers' manifests: the validity rate per entity
    (rows written minus rows that carry a ``bad`` entry with a real expected check; anomaly and boundary
    rows, the original of a duplicate pair and a missing batch do not lower it) and the number of
    deliberate findings (ledger rows whose expected check is not ``none``)."""
    ledger = list(ledger)
    bad: dict[str, set] = {}
    for row in ledger:
        where = row.get("record_position")
        if (row.get("case_class") == "bad" and row.get("expected_check") not in (None, "", "none")
                and where not in (None, "")):          # a missing batch has no row; a duplicate's original is valid
            bad.setdefault(row.get("entity"), set()).add(str(where))
    rate = {}
    for entity, total in record_counts.items():
        rate[entity] = round((total - len(bad.get(entity, ()))) / total, 4) if total else 1.0
    findings = sum(1 for row in ledger if row.get("expected_check") not in (None, "", "none"))
    return {"validity_rate": rate, "deliberate_findings": findings}


def build_manifest(*, layout, schema: Mapping[str, Any], config: Mapping[str, Any],
                   files: list[FileInfo], record_counts: Mapping[str, int],
                   applied_rules: list[Mapping[str, Any]] | None = None,
                   expected_quality: Mapping[str, Any] | None = None,
                   generated_at: str | None = None) -> dict[str, Any]:
    outputs = []
    for i, f in enumerate(sorted(files, key=lambda f: layout.relative(f["path"])), start=1):
        outputs.append({"file_id": f"F{i:03d}", "path": layout.relative(f["path"]), "format": f["format"],
                        "entity": f.get("entity"), "records": f["records"], "bytes": f["bytes"],
                        "sha256": f["sha256"]})
        for extra in ("load", "foreign_key_violations", "role"):     # database outputs; the clean twin
            if f.get(extra) is not None:
                outputs[-1][extra] = f[extra]
    manifest: dict[str, Any] = {
        "manifest_version": "1.0",
        "pack_id": config.get("pack_id") or config.get("config_id"),
        "config_id": config.get("config_id"),
        "config_file": layout.relative(layout.config_path),
        "config_sha256": sha256_file(layout.config_path),
        "schema": {"schema_id": schema.get("schema_id"), "schema_version": schema.get("schema_version"),
                   "file": layout.relative(layout.schema_path), "sha256": sha256_file(layout.schema_path)},
        "seed": config.get("seed"),
        "profile": config.get("profile"),
        "generator": dict(GENERATOR),
    }
    if generated_at is not None:
        manifest["generated_at"] = generated_at
    manifest.update({
        "record_counts": dict(record_counts),
        "applied_rules": list(applied_rules or []),
        "expected_quality": dict(expected_quality or {}),
        "results": None,
        "outputs": outputs,
        "fingerprint": fingerprint(outputs),
    })
    return manifest


def write_manifest(path: Path, manifest: Mapping[str, Any]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes((to_json(manifest, indent=2) + "\n").encode("utf-8"))
