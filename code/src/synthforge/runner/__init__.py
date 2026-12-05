"""Runner (module 3): plan -> generate -> inject -> write -> manifest -> (validate).

Stage functions (build-plan agreement 5). Real modules plug in through `Stages`;
until they land, stand-ins from `runner.standins` are used.

  make_plan(schema, config) -> plan                                         (person 2)
  generate(schema, config, entity_name) -> Iterable[row dict]               (person 1)
  inject(schema, config, plan, entity_name, rows) -> (Iterable[row], list)  (person 2)
        the list receives ledger rows (dicts, LEDGER_COLUMNS) as rows are consumed
  validate(pack_root) -> results dict | None                                (person 4)

Streaming: an entity of up to `config.runner.cache_rows_up_to` rows (default 200,000) is
generated once and reused for every format. Larger entities are never held in memory:
generation and injection are seeded, so each extra format regenerates them. The ledger
is taken from the first pass only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from synthforge.pack import PackLayout, build_manifest, expected_quality, write_ledger, write_manifest, write_zip
from synthforge.writers import (CHECK_PACK_FORMATS, ENTITY_WRITERS, SCHEMA_WRITERS, FileInfo, entity_order,
                               normalize_format, schema_file_stem, write_entity, write_sql_checks)

from . import standins
from .parallel import chunk_rows, make_pool, parallel_rows, worker_count


DEFAULT_CACHE_ROWS = 200_000   # per entity; above this, extra formats regenerate from the seed


@dataclass
class Stages:
    make_plan: Callable[[Mapping, Mapping], Any] = standins.make_plan
    generate: Callable[[Mapping, Mapping, str], Iterable[dict]] = standins.generate
    inject: Callable[..., tuple[Iterable[dict], list]] = standins.inject
    validate: Callable[[Path], Mapping[str, Any] | None] | None = None
    # optional, for parallel generation (runner.parallel); None = single process only
    volume: Callable[[Mapping, Mapping, str], int] | None = standins.volume
    generate_chunk: Callable[..., Iterable[dict]] | None = standins.generate_chunk

    def __post_init__(self) -> None:
        # a custom generate without its own chunk functions must not be paired with the stand-in's
        if self.generate is not standins.generate and self.generate_chunk is standins.generate_chunk:
            self.generate_chunk = None
            self.volume = None


@dataclass
class RunResult:
    pack_root: Path
    manifest: dict
    files: list[FileInfo]
    ledger_rows: int
    skipped_formats: list[str] = field(default_factory=list)
    zip_path: Path | None = None


def output_formats(config: Mapping[str, Any]) -> list[str]:
    outputs = config.get("outputs") or {}
    formats = outputs.get("formats") if isinstance(outputs, Mapping) else None
    out: list[str] = []
    for f in formats or config.get("formats") or ["csv", "json"]:
        name = normalize_format(f)            # "sql" -> "sql_insert", as the samples call it
        if name not in out:                   # asking twice writes once
            out.append(name)
    return out


def run(schema: Mapping[str, Any], config: Mapping[str, Any], out_dir: Path,
        stages: Stages | None = None, make_zip: bool = False,
        progress: Callable[[str], None] | None = None, drift_schema: Mapping[str, Any] | None = None) -> RunResult:
    """Write a pack. ``config["mode"]`` picks the kind: dataset (default), api or pipeline.

    ``drift_schema`` is the schema a pipeline's events drift to, when a SCHEMA_DRIFT rule names one.
    """
    stages = stages or Stages()
    note = progress or (lambda _msg: None)
    mode = config.get("mode", "dataset")
    if mode in ("api", "pipeline"):
        from . import modes  # these modes use the real generator and defect engine, not the stage stand-ins

        if mode == "api":
            return modes.run_api(schema, config, out_dir, stages, make_zip, note)
        return modes.run_pipeline(schema, config, out_dir, stages, make_zip, note, drift_schema)
    layout = PackLayout(Path(out_dir))
    layout.write_inputs(schema, config)
    plan = stages.make_plan(schema, config)
    entities = {e["name"]: e for e in schema.get("entities", [])}
    order = entity_order(schema)

    formats = output_formats(config)
    supported = [f for f in formats if f in ENTITY_WRITERS or f in SCHEMA_WRITERS]
    skipped = [f for f in formats if f not in supported]

    ledger: list[dict] = []
    counts: dict[str, int] = {}
    files: list[FileInfo] = []
    first_pass_done: set[str] = set()

    cache_limit = int((config.get("runner") or {}).get("cache_rows_up_to", DEFAULT_CACHE_ROWS))
    cache: dict[str, list[dict]] = {}

    workers = worker_count(config)
    pool = make_pool(workers) if workers > 1 and stages.generate_chunk and stages.volume else None

    def generated(name: str) -> Iterable[dict]:
        if pool is None:
            return stages.generate(schema, config, name)
        return parallel_rows(pool, stages.generate_chunk, schema, config, name,
                             stages.volume(schema, config, name), chunk_rows(config), 2 * workers)

    def rows_for(name: str) -> Iterable[dict]:
        if name in cache:                      # small entity: reuse first pass for other formats
            yield from cache[name]
            return
        first = name not in first_pass_done
        first_pass_done.add(name)
        rows, ledger_out = stages.inject(schema, config, plan, name, generated(name))
        kept: list[dict] | None = [] if first and cache_limit > 0 else None
        n = 0
        for row in rows:
            n += 1
            if kept is not None:
                kept.append(row)
                if len(kept) > cache_limit:    # too big to hold: later formats regenerate (streaming)
                    kept = None
            yield row
        if first:
            counts.setdefault(name, n)         # rows generated, whichever format came first
            ledger.extend(ledger_out)
            if kept is not None:
                cache[name] = kept

    try:
        _write_all(supported, note, layout, schema, entities, order, rows_for, counts, files)
        if clean_twin(config):
            _write_clean_twin(supported, note, layout, entities, order, generated, files)
    finally:
        if pool is not None:
            pool.shutdown(cancel_futures=True)

    files.append(write_ledger(layout.ledger_path, ledger, pack_id=str(config.get("config_id", ""))))
    manifest = build_manifest(layout=layout, schema=schema, config=config, files=files,
                              record_counts={n: counts.get(n, 0) for n in order},
                              applied_rules=_modes().with_reasons(
                                  getattr(plan, "applied_rules", None)
                                  or (plan.get("applied_rules") if isinstance(plan, Mapping) else None),
                                  (getattr(plan, "report", None) or {}).get("shortfalls")),
                              expected_quality=expected_quality(ledger, {n: counts.get(n, 0) for n in order}))
    if skipped:
        manifest["skipped_formats"] = skipped
    write_manifest(layout.manifest_path, manifest)

    if stages.validate is not None:
        note("validating")
        results = stages.validate(layout.root)
        if results is not None:
            manifest["results"] = results
            write_manifest(layout.manifest_path, manifest)

    zip_path = write_zip(layout.root, layout.root.parent / f"{layout.root.name}.zip") if make_zip else None
    return RunResult(layout.root, manifest, files, len(ledger), skipped, zip_path)


def clean_twin(config: Mapping[str, Any]) -> bool:
    """``outputs.clean_twin: true`` also writes the data before any defect was injected."""
    outputs = config.get("outputs") or {}
    return isinstance(outputs, Mapping) and outputs.get("clean_twin") is True


def _write_clean_twin(supported, note, layout, entities, order, generated, files) -> None:
    """output/clean/data/<format>/<entity>.<ext>: the same rows with no defect, for side-by-side comparison.

    Only per-entity formats; the rows are generated again (same seed, so the same clean rows the defects
    were applied to). Listed in the manifest with role "clean_twin"."""
    for fmt in supported:
        if fmt not in ENTITY_WRITERS:
            continue
        note(f"writing clean twin {fmt}")
        for name in order:
            path = layout.output_dir / "clean" / "data" / fmt / layout.data_path(fmt, name).name
            path.parent.mkdir(parents=True, exist_ok=True)
            info = write_entity(fmt, path, entities[name], generated(name))
            info["role"] = "clean_twin"
            files.append(info)


def _write_all(supported, note, layout, schema, entities, order, rows_for, counts, files) -> None:
    for fmt in supported:
        note(f"writing {fmt}")
        if fmt in SCHEMA_WRITERS:
            writer = SCHEMA_WRITERS[fmt]
            target = layout.schema_file(fmt, schema_file_stem(fmt, schema))
            files.append(writer(target, schema, rows_for))
            if fmt in CHECK_PACK_FORMATS:     # <schema_id>.checks.sql, never the same name as the data file
                files.append(write_sql_checks(target.with_name(target.name.rsplit(".", 1)[0] + ".checks.sql"),
                                              schema, fmt))
            continue
        for name in order:
            info = write_entity(fmt, layout.data_path(fmt, name), entities[name], rows_for(name))
            counts.setdefault(name, info["records"])
            files.append(info)


def _modes():
    from . import modes
    return modes
