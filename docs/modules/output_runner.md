# Module 3 · Output and runner

**Owner:** person 3 · **Code:** `runner/`, `writers/`, `pack/`, `privacy/` · **Tests:** `code/test/output_runner/`

## What it does

- **Runner** (`runner.run`): plan → generate → inject → write → manifest → validate, streaming rows to disk.
  Entities up to 200,000 rows are generated once for all formats; larger ones are regenerated from the seed per
  format, so memory stays flat and the output is identical. With `runner.workers` > 1, generation runs in a process
  pool in ordered chunks (same bytes as one process); see `docs/PERFORMANCE.md`.
- **Writers**: CSV, JSON, JSON Lines, XML (one file per entity), SQL INSERT (`sql_insert/<schema>_inserts.sql`,
  parents first) and XLSX (one workbook, a sheet per entity), all in the organisers' sample layout; standard
  library only. Format names as in the samples' configs (`sql_insert`; `sql` is accepted as an alias). API files (requests, responses, expected outcomes,
  batch, contract cases) and pipeline files (hourly partitions, checkpoint log).
  Conventions follow the organisers' samples: dotted columns for nested objects, `|`-joined arrays, empty cell for
  null, absent key for a missing field (JSON), fixed decimal scale in text, UTC timestamps with `Z`, UTF-8, `\n`.
  Values are never repaired, so planted defects reach the files exactly as injected.
- **Real tables** (`writers/tables.py`, formats `sqlite` and `postgres`): a loaded SQLite database and a PostgreSQL
  script, with columns, primary keys, NOT NULL, UNIQUE and a foreign key per relationship, built from the schema.
  Keys and nulls are enforced on insert: SQLite keeps each refused row in `_synthforge_rejected_rows` with the
  reason; in PostgreSQL each INSERT fails alone. Foreign keys are checked after loading (`NOT VALID` in
  PostgreSQL), so orphan rows stay and are counted. The manifest lists rows inserted, refused, and orphans.
- **SQL check pack** (`writers/sql_checks.py`): with `sqlite` or `postgres` output, a `<schema_id>.checks.sql` file of
  queries built from the schema. Each returns the number of rows breaking one rule: primary key, required, unique,
  foreign key, enum, min/max, length, type (SQLite), pattern (PostgreSQL), refused at load (SQLite). Clean data
  gives 0 everywhere. `run_sqlite_checks(db, schema)` runs it from Python.
- **Pack**: the sample-pack layout (`input/`, `output/data/<format>/<entity>.<ext>`, ledger, manifest), copies of the
  schema and config used, a synthetic-data notice, a manifest with the SHA-256 of every file and a pack fingerprint,
  and a ZIP with sorted entries and fixed dates.
- **Privacy gate**: definitions only (see `docs/PRIVACY.md`).

## Evidence

- Rewriting the organisers' sample files with our writers reproduces them byte for byte: P01 (6 XML files and the
  SQL INSERT file), P02 (CSV, JSON), P03 (12 pipeline files), P04 (6 API files). XLSX matches P01, P02 and P05
  cell for cell (values, cell types, date formats, sheet names and order; `test_samples.py`).
- Same config and seed give the same fingerprint; a different seed changes it.
- The PostgreSQL script is loaded into a real PostgreSQL server in the tests (skipped if not installed): every
  organiser and team schema loads cleanly, and planted duplicate keys, bad types, over-long values and orphans
  behave as described.
- 100,000 rows in all four formats in about 10 s on one process (`docs/PERFORMANCE.md`).

## Limits

- Parquet is skipped on purpose (decision of 6 Dec: four formats are enough for requirement 11, and CSV, JSON, JSONL, SQL, XLSX and XML are built). A requested format that is not supported is listed in `skipped_formats` in the manifest.
  the manifest as `skipped_formats`.
- XLSX: as in the samples, decimals are plain numbers and dates/timestamps are Excel dates; malformed dates, dates
  before 1900-03-01, integers of 16+ digits and decimals over 15 digits stay text (Excel would change them);
  text is never a formula. Control
  characters that XML cannot hold use Excel's `_xHHHH_` escape in XLSX and XML.
- Flat formats (CSV, SQL) have no column for fields outside the schema; such keys are reported in `unknown_keys`.
- SQLite does not check column types, so a bad value is kept; PostgreSQL refuses it. SQLite stores decimals as
  exact text (its numbers would lose the scale); an integer beyond 64 bits becomes approximate in SQLite.
- SQL INSERT writes bad values as given, so loading them into strictly typed tables fails on purpose.

## Clean twin

`"outputs": {"clean_twin": true}` (exactly `true`) writes the same entities with no defects to `output/clean/data/<format>/<entity>.<ext>`, for every per-entity format in the config (csv, json, jsonl, xml). The rows are generated again from the same seed. Each file is in the manifest's `outputs` with `"role": "clean_twin"`.
