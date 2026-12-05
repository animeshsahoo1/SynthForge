"""Saved configurations (requirement 16): save, version, clone, share as a file, reopen.

One folder per configuration, one JSON file per version::

    <root>/<config_id>/v0001.json, v0002.json ...

A version holds everything needed to rebuild a run: the mode, the schema and the scenario the user built in the UI.
Saving the same content again does not make a new version. A file made by ``export`` can be given to someone else and
read back with ``import_file``.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional

FILE_FORMAT = "synthforge-config"
FILE_VERSION = 1
MODES = ("etl", "pipeline", "api", "form")
MAX_BYTES = 2_000_000
_ID = re.compile(r"^cfg-[0-9a-f]{8}$")


class StoreError(ValueError):
    """A configuration cannot be saved, found or read. ``code`` is for the API's error envelope."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def content_hash(mode: str, schema: Mapping, scenario: Mapping) -> str:
    """Identity of what a configuration says (not when or under which name it was saved)."""
    text = json.dumps({"mode": mode, "schema": schema, "scenario": scenario}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ConfigStore:
    def __init__(self, root: Path):
        self.root = Path(root)

    # ---- reading ----------------------------------------------------------------------------
    def _dir(self, config_id: str) -> Path:
        if not _ID.match(str(config_id)):
            raise StoreError("config-not-found", f"No saved configuration {config_id!r}.")
        return self.root / config_id

    def _files(self, config_id: str) -> list[Path]:
        folder = self._dir(config_id)
        files = sorted(folder.glob("v[0-9][0-9][0-9][0-9].json")) if folder.is_dir() else []
        if not files:
            raise StoreError("config-not-found", f"No saved configuration {config_id!r}.")
        return files

    @staticmethod
    def _read(path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _summary(record: Mapping, versions: int) -> dict:
        return {"id": record["id"], "name": record["name"], "mode": record["mode"], "version": record["version"],
                "versions": versions, "updated_at": record["created_at"], "note": record.get("note", ""),
                "parent": record.get("parent"), "entities": [e["name"] for e in record["schema"].get("entities", [])]}

    def list(self) -> list[dict]:
        """The latest version of every saved configuration, most recently saved first."""
        out = []
        for folder in sorted(self.root.glob("cfg-*")) if self.root.is_dir() else []:
            files = sorted(folder.glob("v[0-9][0-9][0-9][0-9].json"))
            if files:
                out.append(self._summary(self._read(files[-1]), len(files)))
        return sorted(out, key=lambda r: (r["updated_at"], r["id"]), reverse=True)

    def get(self, config_id: str, version: Optional[int] = None) -> dict:
        files = self._files(config_id)
        if version is None:
            return self._read(files[-1])
        path = self._dir(config_id) / f"v{int(version):04d}.json"
        if not path.is_file():
            raise StoreError("version-not-found", f"{config_id} has no version {version}.")
        return self._read(path)

    def versions(self, config_id: str) -> list[dict]:
        return [{"version": r["version"], "created_at": r["created_at"], "note": r.get("note", ""), "hash": r["hash"]}
                for r in (self._read(p) for p in self._files(config_id))]

    # ---- writing ----------------------------------------------------------------------------
    def save(self, name: str, mode: str, schema: Mapping, scenario: Mapping, *, config_id: Optional[str] = None,
             note: str = "", parent: Optional[Mapping] = None) -> dict:
        """A new configuration, or (with ``config_id``) a new version of one. Unchanged content is not saved twice."""
        name = str(name or "").strip()
        if not name:
            raise StoreError("bad-config", "Give the configuration a name.")
        if len(name) > 80:
            raise StoreError("bad-config", "The name is longer than 80 characters.")
        if mode not in MODES:
            raise StoreError("bad-config", f"mode must be one of {', '.join(MODES)}.")
        if not isinstance(schema, Mapping) or not isinstance(scenario, Mapping):
            raise StoreError("bad-config", "A configuration needs a schema and a scenario.")
        if len(json.dumps([schema, scenario])) > MAX_BYTES:
            raise StoreError("bad-config", "The configuration is too large to save.")
        digest = content_hash(mode, schema, scenario)
        if config_id is None:
            config_id = "cfg-" + uuid.uuid4().hex[:8]
            number = 1
        else:
            files = self._files(config_id)
            latest = self._read(files[-1])
            if latest["hash"] == digest and latest["name"] == name:
                return {**latest, "unchanged": True}
            number = len(files) + 1
            parent = latest.get("parent")      # a new version keeps where the configuration came from
        record = {"format": FILE_FORMAT, "format_version": FILE_VERSION, "id": config_id, "name": name, "mode": mode,
                  "version": number, "created_at": _now(), "note": str(note or "")[:200], "parent": dict(parent) if parent else None,
                  "hash": digest, "schema": dict(schema), "scenario": dict(scenario)}
        folder = self.root / config_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"v{number:04d}.json").write_text(json.dumps(record, indent=2, sort_keys=True), encoding="utf-8")
        return {**record, "unchanged": False}

    def clone(self, config_id: str, name: Optional[str] = None, version: Optional[int] = None) -> dict:
        """A new, independent configuration that starts from a version of this one."""
        src = self.get(config_id, version)
        return self.save(name or f"{src['name']} (copy)", src["mode"], src["schema"], src["scenario"],
                         note=f"cloned from {src['name']} v{src['version']}", parent={"id": src["id"], "version": src["version"], "name": src["name"]})

    def delete(self, config_id: str) -> None:
        folder = self._dir(config_id)
        for path in self._files(config_id):
            path.unlink()
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()

    # ---- sharing ----------------------------------------------------------------------------
    def export(self, config_id: str, version: Optional[int] = None) -> dict:
        """The file to hand to someone else: one version, with its identity hash."""
        return self.get(config_id, version)

    def import_file(self, data: Any) -> dict:
        """Read a file made by ``export`` as a new configuration (never overwrites a saved one)."""
        if not isinstance(data, Mapping) or data.get("format") != FILE_FORMAT:
            raise StoreError("bad-config-file", "This is not a SynthForge configuration file.")
        if int(data.get("format_version", 0)) > FILE_VERSION:
            raise StoreError("bad-config-file", "This file comes from a newer SynthForge; update before opening it.")
        came_from = {"id": data.get("id"), "version": data.get("version"), "name": data.get("name")}
        return self.save(data.get("name"), data.get("mode"), data.get("schema"), data.get("scenario"),
                         note=f"imported from a file ({came_from['name']} v{came_from['version']})", parent=came_from)
