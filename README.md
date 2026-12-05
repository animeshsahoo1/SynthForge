# SynthForge: configurable synthetic test data with an answer key

Team T38 · Code"IT"On 2026 · Use case UC08 ([`USE_CASE.md`](USE_CASE.md))

## Table of Contents
- [Problem](#problem)
- [Solution](#solution)
- [Architecture](#architecture)
- [How to run](#how-to-run)
- [Inputs: schemas and configs](#inputs-schemas-and-configs)
- [Output formats and the pack](#output-formats-and-the-pack)
- [Field types, rules, defects and anomalies](#field-types-rules-defects-and-anomalies)
- [Evaluation](#evaluation)
- [Assumptions and limitations](#assumptions-and-limitations)
- [Tech stack](#tech-stack)
- [Security](#security)
- [Team](#team)

## Problem
Teams that build ETL jobs, event pipelines, APIs and web forms need test data that looks like production. It must
include the awkward cases (bad values, broken references, boundary values, late events, schema drift) without ever
using real customer data. Hand-made test files are small, miss edge cases and drift out of date. Copies of production
data are a privacy risk. Neither tells you *which* rows are meant to fail, so you cannot tell whether your own checks
caught everything.

## Solution
SynthForge takes **definitions only**: a schema plus a generation config. From them it builds a reproducible
**test pack**:

- clean, realistic data that follows every field constraint, key, relationship and business rule;
- a controlled mix of planted defects, valid boundary values and anomalies, exactly as many as the config asks for;
- an **anomaly ledger**, the answer key: one row per planted defect, saying where it is and which check should catch it;
- a **manifest** with a SHA-256 for every file, a fingerprint, the rules applied and the expected quality;
- a **quality report** from an independent validator. It re-reads every file and reconciles what it finds with the
  ledger. A pack passes only with 0 missed defects and 0 unexplained findings.

Same config + same seed = byte-identical pack. Three modes cover the four use cases:

| Use case | Mode | What you get |
|---|---|---|
| Relational ETL | `dataset` | related tables (1:1, 1:N, optional parents), derived totals, cross-field rules |
| Web application form | `dataset` | one row per submitted form, boundary values that must pass, conditional fields |
| API payloads | `api` | valid and invalid request bodies (one defect each), a mixed batch, response bodies, response-contract cases, expected validation outcomes |
| Streaming pipeline | `pipeline` | time-ordered batches with checkpoint ids: missing batch, volume spike, timestamp gap, distribution shift, duplicates, late events, schema drift v1 → v2 |

Beyond the core flow:

- **Pre-flight**: checks a config before anything is written, with a dry run that reports shortfalls.
- **Clean twin**: the same data with no defects.
- **Constraint coverage report**.
- **Check scorer**: grades *your own* validation results against the ledger (recall, precision, false alarms).
- **Config store**: versions, clone, diff, export/import, rerun.
- **Schema assistant**: rule-based suggestions for missing constraints.
- **Evaluation script**: measures all of the above on four sample configs.

## Architecture
![Architecture](artifacts/arch/architecture.svg)

The pipeline runs in a fixed order:

1. The privacy gate and pre-flight accept definitions only.
2. The generator (`generate/`) turns the schema into clean rows. Every value comes from a seeded random stream named by
   entity, row and field, so output does not depend on run order.
3. The defect engine (`planner/`, `defects/`) picks rows by quota and precedence, alters them one defect per row, and
   records each change in the ledger.
4. The writers (`writers/`) stream every format, and `pack/` writes the manifest and ZIP.
5. The validator (`validate/`, `rules/`) re-reads the files cold and reconciles its findings with the ledger.

More detail is in [`artifacts/arch/README.md`](artifacts/arch/README.md). Module notes are in
[`docs/modules/`](docs/modules/).

## How to run
Tested on Python 3.12. Everything runs offline: there are no external services or API keys.

**With Docker** (the web app, the API and the tests; nothing else to install):

```bash
docker build -t synthforge .
docker run --rm -p 8080:8080 -v synthforge-data:/data synthforge     # open http://localhost:8080
docker run --rm --network=none synthforge python -m pytest -q -p no:cacheprovider   # the tests, offline
```

Saved configurations and run packs are kept in the `/data` volume. The app listens on `APP_PORT` (8080 by default);
`GET /health` answers `{"status": "ok"}`. The image runs as a non-root user. If `/data` cannot be written (a host folder mounted with the wrong owner), the app logs a warning and uses a temporary folder instead, so it still works, but nothing is kept after the container stops.

**Without Docker:**

```bash
git clone https://github.com/ewfx/codeiton26-uc08-t38.git && cd codeiton26-uc08-t38
python -m venv .venv && . .venv/bin/activate
pip install -r code/requirements.txt
export PYTHONPATH=code/src

# Tests (about 1,400; tests on the organisers' sample packs read their ZIP in docs/ or skip)
python -m pytest -q code/test

# Check a config, then build its pack (data, ledger, manifest, quality report, ZIP) into out/
python -m synthforge.planner.preflight samples/configs/form_workshop_signup.json
python scripts/make_pack.py samples/configs/form_workshop_signup.json --out out

# All four sample configs, or the organisers' five sample packs (P01-P05) with no arguments
python scripts/make_pack.py samples/configs/*.json --out out
python scripts/make_pack.py --out out

# Evaluation report for the sample configs -> docs/EVALUATION.md
python scripts/evaluate.py
```

Other tools:

| Command | What it does |
|---|---|
| `python -m synthforge.report.coverage out/<pack>` | which schema constraints the planted defects test |
| `python -m synthforge.report.scorer out/<pack> my_findings.csv` | scores your own checks against the ledger |
| `python -m synthforge.store save <config.json>` (also `list`, `versions`, `show`, `clone`, `diff`, `export`, `import`, `rerun`) | saved configs with versions |
| `python -m synthforge.assistant <schema.json> [--apply S01,S02 --out fixed.json]` | suggestions for a schema |

## Inputs: schemas and configs
**Schema formats** (all imported into one canonical model, `schema_service/`):

- canonical JSON;
- SQL DDL (`CREATE TABLE` with keys, `CHECK`, `REFERENCES`);
- JSON Schema;
- OpenAPI (`x-rules` for business rules);
- CSV data dictionary.

**Generation config** (`model/config.py`):

| Key | Purpose |
|---|---|
| `schema`, `seed`, `mode` | the schema file, the seed, and `dataset`, `api` or `pipeline` |
| `volume` | rows per entity, or per parent (`{"relationship": "REL3", "per_parent": {"min": 0, "max": 4}}`, or `per_parent_probability` for 1:1) |
| `distributions` | `uniform`, `normal`, `weighted`, `sequential`, `skewed`, `optional_parent` per field |
| `period_seeding` | spread rows of an entity over days (`per_day` count or range) |
| `quality_mix` | `bad_pct`, `anomaly_pct`, `boundary_valid_pct` at dataset level, overridable per entity |
| `defects` | rules: `defect_id`, target (entity, field or rule, batch), and `count`, `percentage` or `record_positions` |
| `boundary_cases` | valid edge values: `min`, `max`, `min_length`, `max_length`, `max_items`, `rule_edge`, a given `value` |
| `anomaly_checks` | the outlier and batch checks the validator runs |
| `outputs` | `formats`, file naming, `clean_twin` |
| `api` / `pipeline` | endpoint, cases and batch settings / batches, timing, lateness, checkpoints |

Precedence: rule (`count`, `percentage`, `record_positions`) > entity > dataset > profile. When a rule cannot be met
(say, no eligible rows), the shortfall is reported and never silently dropped.

**Sample definitions**: four configs in [`samples/configs/`](samples/configs/README.md). All schemas are Team T38's own
and fictional: library loans (ETL, 6 tables, also as SQL DDL), greenhouse sensor readings (pipeline, v1 and v2),
hotel bookings (API, also as OpenAPI) and a workshop sign-up form (web form).

## Output formats and the pack

| Format | Shape |
|---|---|
| CSV | one file per entity; nested objects as `parent.child` columns, arrays as JSON text |
| JSON / JSONL | one file per entity, records keep their nested shape |
| XML | one file per entity, `<dataset entity=… records=…>` |
| SQL INSERT | one script for all entities, parents first |
| XLSX | one workbook, one sheet per entity |
| SQLite | one database file, plus a `.checks.sql` script |
| PostgreSQL | a create-and-load script, plus a `.checks.sql` script |

```
<pack>/
  SYNTHETIC_DATA_NOTICE.md
  input/   schema and config copies
  output/  data/<format>/…   clean/data/<format>/… (clean twin, optional)
           anomaly_ledger.csv   manifest.json   quality_report.json / .md
<pack>.zip
```

Ledger columns: `ledger_id, pack_id, config_rule_id, case_class, defect_id, entity, record_ref, record_position, field,
original_value, injected_value, expected_check, notes`.

## Field types, rules, defects and anomalies
**Field types**: `integer`, `decimal` (with scale), `boolean`, `string`, `text`, `date`, `timestamp` (UTC), `uuid`,
`email`, `url`, `category` (enum), `array` (typed items, min/max items) and `object` (nested fields).

Constraints:

- `required`, `unique`, `min`/`max`, `min_length`/`max_length`, `pattern`, `enum`, `default`;
- primary keys and foreign keys;
- `semantic_type`: realistic names, emails, phones, addresses, and all 249 ISO 3166-1 country codes and names.

**Business rules** (`rules/`; the same code is used by the generator to keep them and by the validator to check them):

| Type | Example |
|---|---|
| `compare` | `check_out > check_in`; a timestamp compared with a date is compared by day |
| `derived_product` | `total_price = nights × nightly_rate` |
| `derived_sum` | `order.total = sum(order_items.line_total)` |
| `conditional_required` | `company` required when `attendee_type` is PROFESSIONAL; `otherwise: must_be_empty` |
| `status_dependent` | per status: fields that must be filled, must be empty, or may only take some values |
| `min_age` | at least 16 years old on `workshop_date` |
| `max_duration_minutes` | `end - start` at most N minutes |

**Defects** (27 types). Each altered row gets exactly one defect and one ledger row:

| Class | Defect types |
|---|---|
| bad values | `NULL_VALUE`, `BLANK_VALUE`, `MISSING_FIELD`, `INVALID_TYPE`, `MALFORMED_DATE`, `OUT_OF_RANGE`, `EXCESSIVE_LENGTH`, `TOO_SHORT`, `ILLEGAL_CHARACTERS`, `INVALID_ENUM`, `ENUM_CASE_MISMATCH`, `WHITESPACE_PADDING`, `ARRAY_SIZE_VIOLATION`, `MALFORMED_FORMAT` (email, UUID, URL) |
| keys and references | `DUPLICATE_RECORD`, `DUPLICATE_KEY`, `BROKEN_FOREIGN_KEY`, `ORPHAN_RECORD` |
| rules | `INCONSISTENT_FIELD_COMBINATION` (breaks a named rule) |
| stream | `LATE_OR_OUT_OF_ORDER_EVENT`, `MISSING_BATCH`, `SCHEMA_DRIFT` (renames, unit changes such as kg → grams or percent → ratio, new fields) |
| anomalies (valid but unusual: flagged, not failed) | `VALUE_OUTLIER`, `DISTRIBUTION_SHIFT`, `VOLUME_SPIKE`, `TIMESTAMP_GAP` |
| boundary (valid on purpose) | `BOUNDARY_VALUE` |

## Evaluation
[`docs/EVALUATION.md`](docs/EVALUATION.md) is produced by `python scripts/evaluate.py`. A test fails if it goes out of
date. For each sample config it runs the pack twice and measures:

- schema conformance of the untouched rows;
- requested vs actual defect counts;
- expected vs measured validity;
- the validator's recall and precision against the ledger;
- referential integrity;
- that every format parses and all formats agree;
- reproducibility (same fingerprint);
- constraint coverage.

All four configs pass every measure. The organisers' five sample packs are rebuilt and checked by the test suite.
Our manifest's `expected_quality` matches theirs exactly when computed from their ledgers.

## Assumptions and limitations
- **Definitions only.** Uploads that look like real data, or that name sensitive fields (national ids, card numbers,
  birth dates and similar), are refused ([`docs/PRIVACY.md`](docs/PRIVACY.md)).
- **Generated values are fictional** (Faker `en_US`, `example.test` emails, `555-01xx` phones). They look realistic
  but do not reproduce the statistics of any real dataset.
- **One defect per altered row**, so every finding traces to exactly one ledger row.
- `MISSING_FIELD` cannot exist in CSV or XLSX, where a column is always present. Such a rule reports a shortfall
  instead of placing rows; use JSON or JSONL.
- **Parquet is not written** (`pyarrow` is listed but unused). Pipeline mode writes JSONL only.
- **API mode makes payloads and expected responses.** It does not start a server or call a live API.
- `derived_sum` needs the child counted per parent (`relationship` + `per_parent` in its volume); otherwise the config is rejected
  with a clear message.
- **Compare rules are applied in dependency order.** Rules that form a cycle (a > b and b > a) are kept in schema
  order and cannot all hold.
- **The outlier check uses k × standard deviation.** A very narrow distribution with a small k can flag clean rows,
  and the validator then reports them as unexplained.
- **Scale**: rows are streamed to the writers; see [`docs/PERFORMANCE.md`](docs/PERFORMANCE.md) for measured speeds.
- **Web UI, HTTP API and Dockerfile**: the UI and the FastAPI server are in `code/frontend` and `code/src/synthforge/api` (`python -m synthforge.api`); the Dockerfile builds both.

## Tech stack
- **Language:** Python 3.12
- **Libraries:**
  - `pydantic` (schema and config model)
  - `faker` (realistic values)
  - `sqlglot` (SQL DDL import)
  - `pyyaml` (OpenAPI)
  - `openpyxl` (XLSX)
  - `pytest` and `pytest-cov`
- **Own code (no library):** seeded random streams, writers for CSV, JSON, JSONL, XML, SQL, SQLite and PostgreSQL,
  the defect engine, the validator and reconciler, the reports.
- **Database:** none needed; SQLite and PostgreSQL are output formats only.
- **LLM / external APIs:** none. The schema assistant is rule-based.

Full list with reasons: [`TECH_STACK.md`](TECH_STACK.md).

## Security
- **No secrets:** none are needed. Nothing on this branch reads environment variables. `.env.example` keeps the
  template's `APP_PORT` for the app server; `.env` is never committed.
- **No personal data:** none is read or produced. The upload gate accepts definitions only. Every pack carries
  `SYNTHETIC_DATA_NOTICE.md`.
- **Defects are written as-is:** generated SQL scripts may contain deliberately broken values, and loading them into
  strict tables fails on purpose.

## Team
T38. Members are listed in [`submission.yaml`](submission.yaml). Module ownership is in
[`FOLDER_OWNERS.md`](FOLDER_OWNERS.md):

| Role | Module |
|---|---|
| Person 1 | Schema and data: importers, model, generator |
| Person 2 | Defect engine: planner, defects, ledger |
| Person 3 | Output and runner: run modes, writers, pack, privacy gate |
| Person 4 | Rules and validator: rules, validator, quality report |
| Person 5 | UX and app: store, server, UI, packaging |
