"""Config management (requirement 16): save, version, clone, share as files, rerun.

Files on disk, no database::

    <root>/<config_id>/v1.json            the config as saved (config_version set to "1")
    <root>/<config_id>/v1.schema.json     the schema it was saved with, so a rerun never depends on a path
    <root>/<config_id>/index.json         one line per version: sha256, note, cloned_from / derived_from

Saving a config identical to the latest version keeps that version (no duplicate). Every config and
schema passes the privacy gate before it is stored. A rerun of a stored version gives the same pack
(same seed, same schema snapshot); ``rerun(..., changes=...)`` is an intentional variation: it is saved
as a new version that names the one it came from, then run.

Command line::

    python -m synthforge.store [--root configs] list | versions ID | show ID [-v N]
    python -m synthforge.store save config.json [--schema s.json] [--note TEXT]
    python -m synthforge.store clone ID NEW_ID [-v N] | diff ID[@N] ID[@N]
    python -m synthforge.store export ID [-v N] OUT.json | import FILE.json
    python -m synthforge.store rerun ID [-v N] OUT_DIR [--seed S]
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Mapping, Optional

from synthforge import privacy

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
EXPORT_FORMAT = "synthforge-config/1"


class StoreError(ValueError):
    """A config cannot be stored or found; the message says why."""


def _canonical(data: Any) -> str:
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def _sha(data: Any) -> str:
    return hashlib.sha256(_canonical(data).encode("utf-8")).hexdigest()


def _content(config: Mapping[str, Any]) -> dict:
    """What a version is compared on: the config without its bookkeeping fields."""
    return {k: v for k, v in config.items() if k not in ("config_version", "cloned_from", "derived_from")}


def diff(a: Any, b: Any, path: str = "") -> list[dict]:
    """Every difference between two configs: ``{"path", "change": added|removed|changed, "old", "new"}``.

    Objects are compared key by key; lists of objects with an ``id`` (defect rules) are matched by id,
    other lists position by position.
    """
    out: list[dict] = []
    if isinstance(a, Mapping) and isinstance(b, Mapping):
        for key in sorted(set(a) | set(b), key=str):
            p = f"{path}.{key}" if path else str(key)
            if key not in a:
                out.append({"path": p, "change": "added", "old": None, "new": b[key]})
            elif key not in b:
                out.append({"path": p, "change": "removed", "old": a[key], "new": None})
            else:
                out += diff(a[key], b[key], p)
        return out
    if isinstance(a, list) and isinstance(b, list):
        if all(isinstance(x, Mapping) and "id" in x for x in a + b):
            ia, ib = {x["id"]: x for x in a}, {x["id"]: x for x in b}
            return diff(ia, ib, path) if (len(ia) == len(a) and len(ib) == len(b)) else _list_diff(a, b, path)
        return _list_diff(a, b, path)
    if a != b or type(a) is not type(b):
        out.append({"path": path, "change": "changed", "old": a, "new": b})
    return out


def _list_diff(a, b, path):
    out = []
    for i in range(max(len(a), len(b))):
        p = f"{path}[{i}]"
        if i >= len(a):
            out.append({"path": p, "change": "added", "old": None, "new": b[i]})
        elif i >= len(b):
            out.append({"path": p, "change": "removed", "old": a[i], "new": None})
        else:
            out += diff(a[i], b[i], p)
    return out


def set_path(config: dict, path: str, value: Any) -> None:
    """Set ``a.b.c`` in a nested dict, creating objects on the way (used for intentional variations)."""
    node = config
    parts = path.split(".")
    for part in parts[:-1]:
        if not isinstance(node.get(part), dict):
            node[part] = {}
        node = node[part]
    node[parts[-1]] = value


class ConfigStore:
    def __init__(self, root: Path | str):
        self.root = Path(root)

    # ---------------------------------------------------------------- paths and index
    def _dir(self, config_id: str) -> Path:
        if not isinstance(config_id, str) or not _ID.match(config_id):
            raise StoreError(f"config_id {config_id!r} must be 1-100 letters, digits, '.', '_' or '-' "
                             "and start with a letter or digit")
        return self.root / config_id

    def _index(self, config_id: str) -> list[dict]:
        path = self._dir(config_id) / "index.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []

    def ids(self) -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(p.name for p in self.root.iterdir() if (p / "index.json").is_file())

    def versions(self, config_id: str) -> list[dict]:
        return self._index(config_id)

    def latest(self, config_id: str) -> int:
        index = self._index(config_id)
        if not index:
            raise StoreError(f"no saved config {config_id!r}")
        return index[-1]["version"]

    # ---------------------------------------------------------------- save and read
    def save(self, config: Mapping[str, Any], schema: Optional[Mapping[str, Any]] = None, note: str = "",
             lineage: Optional[dict] = None) -> int:
        """Store a config (and the schema it runs on); returns its version number."""
        if not isinstance(config, Mapping):
            raise StoreError("a config is a JSON object")
        config_id = config.get("config_id")
        folder = self._dir(config_id)
        from synthforge.model import Config
        try:
            Config.model_validate(config)
        except Exception as exc:  # pydantic's message lists every problem
            raise StoreError(f"config is not valid: {exc}") from exc
        for label, data in (("config", config), ("schema", schema)):
            if data is None:
                continue
            gate = privacy.check_upload(json.dumps(data, default=str), f"{label}.json")
            if not gate.ok:
                reasons = "; ".join(i.message for i in gate.issues if i.severity == "block")
                raise StoreError(f"{label} refused by the privacy gate: {reasons}")
        index = self._index(config_id)
        content_sha = _sha(_content(config))
        schema_sha = _sha(schema) if schema is not None else (index[-1].get("schema_sha256") if index else None)
        if index and index[-1]["sha256"] == content_sha and index[-1].get("schema_sha256") == schema_sha \
                and not lineage:
            return index[-1]["version"]
        version = (index[-1]["version"] if index else 0) + 1
        stored = copy.deepcopy(dict(config))
        stored["config_version"] = str(version)
        for key in ("cloned_from", "derived_from"):
            stored.pop(key, None)
        if lineage:
            stored.update(lineage)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"v{version}.json").write_text(json.dumps(stored, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if schema is None and index and (folder / f"v{index[-1]['version']}.schema.json").is_file():
            schema = json.loads((folder / f"v{index[-1]['version']}.schema.json").read_text(encoding="utf-8"))
        if schema is not None:
            (folder / f"v{version}.schema.json").write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n",
                                                            encoding="utf-8")
        index.append({"version": version, "sha256": content_sha, "schema_sha256": schema_sha, "note": note,
                      **(lineage or {})})
        (folder / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
        return version

    def get(self, config_id: str, version: Optional[int] = None) -> dict:
        version = version or self.latest(config_id)
        path = self._dir(config_id) / f"v{version}.json"
        if not path.is_file():
            raise StoreError(f"{config_id} has no version {version} (versions: "
                             f"{[v['version'] for v in self._index(config_id)]})")
        return json.loads(path.read_text(encoding="utf-8"))

    def schema(self, config_id: str, version: Optional[int] = None) -> Optional[dict]:
        version = version or self.latest(config_id)
        path = self._dir(config_id) / f"v{version}.schema.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    # ---------------------------------------------------------------- clone, diff, share
    def clone(self, config_id: str, new_id: str, version: Optional[int] = None,
              changes: Optional[Mapping[str, Any]] = None, note: str = "") -> int:
        """Copy a stored version to a new config id (version 1), optionally changing ``a.b.c`` paths."""
        if new_id in self.ids():
            raise StoreError(f"config {new_id!r} already exists")
        version = version or self.latest(config_id)
        config = self.get(config_id, version)
        config["config_id"] = new_id
        for path, value in (changes or {}).items():
            set_path(config, path, value)
        return self.save(config, self.schema(config_id, version), note or f"clone of {config_id} v{version}",
                         {"cloned_from": {"config_id": config_id, "version": version}})

    def diff(self, a: tuple[str, Optional[int]], b: tuple[str, Optional[int]]) -> list[dict]:
        return diff(_content(self.get(*a)), _content(self.get(*b)))

    def export(self, config_id: str, version: Optional[int] = None) -> dict:
        """One shareable file: the config, its schema and where it came from."""
        version = version or self.latest(config_id)
        return {"format": EXPORT_FORMAT, "config": self.get(config_id, version),
                "schema": self.schema(config_id, version)}

    def import_file(self, data: Mapping[str, Any] | str | bytes, note: str = "imported") -> tuple[str, int]:
        """Store a shared file (an export, or a bare config). Returns (config_id, version)."""
        if isinstance(data, (str, bytes)):
            try:
                data = json.loads(data)
            except ValueError as exc:  # not JSON: say whether it looked like data, else why it did not parse
                gate = privacy.check_upload(data, "import.json")
                found = [i.message for i in gate.issues if i.severity == "block" and i.check != "parse"]
                if found:
                    raise StoreError("refused by the privacy gate: " + "; ".join(found)) from exc
                raise StoreError(f"not JSON: {exc}") from exc
            # the config and schema inside pass the privacy gate one by one in save()
        if isinstance(data, Mapping) and data.get("format") == EXPORT_FORMAT:
            config, schema = data.get("config"), data.get("schema")
        else:
            config, schema = data, None
        if not isinstance(config, Mapping):
            raise StoreError("the file holds no config object")
        return config["config_id"] if "config_id" in config else "", self.save(config, schema, note)

    # ---------------------------------------------------------------- rerun
    def rerun(self, config_id: str, out_dir: Path | str, version: Optional[int] = None,
              changes: Optional[Mapping[str, Any]] = None, stages=None, make_zip: bool = False, note: str = ""):
        """Run a stored version again. With ``changes`` (e.g. ``{"seed": 7}``) it is an intentional variation:
        saved first as a new version that names its source, then run. Returns (RunResult, version run)."""
        from synthforge.runner import run

        version = version or self.latest(config_id)
        config, schema = self.get(config_id, version), self.schema(config_id, version)
        if schema is None:
            raise StoreError(f"{config_id} v{version} was saved without its schema; save it again with one")
        if changes:
            varied = copy.deepcopy(config)
            for path, value in changes.items():
                set_path(varied, path, value)
            version = self.save(varied, schema, note or f"variation of v{version}: {', '.join(changes)}",
                                {"derived_from": {"config_id": config_id, "version": version}})
            config = self.get(config_id, version)
        if stages is None:
            from synthforge.planner import default_stages
            stages = default_stages()
        return run(schema, config, Path(out_dir), stages, make_zip=make_zip), version


# -------------------------------------------------------------------- command line

def _ref(text: str) -> tuple[str, Optional[int]]:
    if "@" in text:
        name, v = text.rsplit("@", 1)
        return name, int(v.lstrip("v"))
    return text, None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m synthforge.store", description="Save, version, clone and rerun configs.")
    ap.add_argument("--root", type=Path, default=Path("configs"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("versions"); p.add_argument("id")
    p = sub.add_parser("show"); p.add_argument("id"); p.add_argument("-v", type=int)
    p = sub.add_parser("save"); p.add_argument("config", type=Path); p.add_argument("--schema", type=Path)
    p.add_argument("--note", default="")
    p = sub.add_parser("clone"); p.add_argument("id"); p.add_argument("new_id"); p.add_argument("-v", type=int)
    p = sub.add_parser("diff"); p.add_argument("a"); p.add_argument("b")
    p = sub.add_parser("export"); p.add_argument("id"); p.add_argument("out", type=Path); p.add_argument("-v", type=int)
    p = sub.add_parser("import"); p.add_argument("file", type=Path)
    p = sub.add_parser("rerun"); p.add_argument("id"); p.add_argument("out", type=Path); p.add_argument("-v", type=int)
    p.add_argument("--seed")
    args = ap.parse_args(argv)
    store = ConfigStore(args.root)
    try:
        if args.cmd == "list":
            result: Any = store.ids()
        elif args.cmd == "versions":
            result = store.versions(args.id)
        elif args.cmd == "show":
            result = store.get(args.id, args.v)
        elif args.cmd == "save":
            config = json.loads(args.config.read_text(encoding="utf-8"))
            schema_path = args.schema or Path((config.get("schema") or {}).get("path", ""))
            schema = json.loads(schema_path.read_text(encoding="utf-8")) if schema_path.is_file() else None
            result = {"config_id": config.get("config_id"), "version": store.save(config, schema, args.note)}
        elif args.cmd == "clone":
            result = {"config_id": args.new_id, "version": store.clone(args.id, args.new_id, args.v)}
        elif args.cmd == "diff":
            result = store.diff(_ref(args.a), _ref(args.b))
        elif args.cmd == "export":
            args.out.write_text(json.dumps(store.export(args.id, args.v), indent=2) + "\n", encoding="utf-8")
            result = {"written": str(args.out)}
        elif args.cmd == "import":
            cid, v = store.import_file(args.file.read_text(encoding="utf-8"))
            result = {"config_id": cid, "version": v}
        else:
            changes = {"seed": int(args.seed) if args.seed and args.seed.isdigit() else args.seed} if args.seed else None
            res, v = store.rerun(args.id, args.out, args.v, changes)
            result = {"version": v, "pack": str(res.pack_root), "fingerprint": res.manifest["fingerprint"]}
    except StoreError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, default=str))
    return 0


__all__ = ["ConfigStore", "StoreError", "diff", "set_path", "main"]
