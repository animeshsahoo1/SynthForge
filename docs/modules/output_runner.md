# Module 3 · Output and runner

**Owner:** person 3 · **Code:** `runner/`, `writers/`, `pack/`, `privacy/` · **Tests:** `code/test/output_runner/`

## What it does

- **Runner** (`runner.run`): plan → generate → inject → write → manifest → validate, streaming rows to disk.
  Entities up to 200,000 rows are generated once for all formats; larger ones are regenerated from the seed per
  format, so memory stays flat and the output is identical.
- **Writers**: CSV, JSON, JSON Lines, SQL INSERT (parents first). API files (requests, responses, expected outcomes,
  batch, contract cases) and pipeline files (hourly partitions, checkpoint log).
  Conventions follow the organisers' samples: dotted columns for nested objects, `|`-joined arrays, empty cell for
  null, absent key for a missing field (JSON), fixed decimal scale in text, UTC timestamps with `Z`, UTF-8, `\n`.
  Values are never repaired, so planted defects reach the files exactly as injected.
- **Pack**: the sample-pack layout (`input/`, `output/data/<format>/<entity>.<ext>`, ledger, manifest), copies of the
  schema and config used, a synthetic-data notice, a manifest with the SHA-256 of every file and a pack fingerprint,
  and a ZIP with sorted entries and fixed dates.
- **Privacy gate**: definitions only (see `docs/PRIVACY.md`).

## Evidence

- Rewriting the organisers' sample files with our writers reproduces them byte for byte: P02 (CSV, JSON),
  P03 (12 pipeline files), P04 (6 API files).
- Same config and seed give the same fingerprint; a different seed changes it.
- 100,000 rows in all four formats in about 10 s on one process (`docs/PERFORMANCE.md`).

## Limits

- XLSX, XML and Parquet writers are not built yet; requested formats that are not supported are listed in the
  manifest as `skipped_formats`.
- Flat formats (CSV, SQL) have no column for fields outside the schema; such keys are reported in `unknown_keys`.
- SQL INSERT writes bad values as given, so loading them into strictly typed tables fails on purpose.
