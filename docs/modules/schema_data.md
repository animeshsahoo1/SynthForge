# Module 1 · Schema and data

**Owner:** person 1 · **Code:** `rng.py`, `model/`, `schema_service/`, `generate/` · **Tests:** `code/test/schema_data/`
**Demo:** `samples/etl/` (community library loans: SQL, canonical JSON, config)

## What it does

- **Imports a schema** into one typed model (`Schema`): canonical metadata JSON and SQL DDL (`CREATE TABLE`).
  `import_schema(path_or_text)` picks the importer. Everything the importer guessed (a UUID from a comment, an email from a
  column name) or could not carry (rules a CHECK cannot express) is listed in an import report, never dropped silently.
- **Checks the config against the schema** before any row is made (`check_config`): unknown entities or fields, a
  distribution that does not fit its field, weights outside an enum or range, bad volumes, a bad date range. All problems
  are reported together as `where: reason`.
- **Generates data**: `resolve_volumes(schema, config)` gives the exact row count per entity up front; `generate(schema,
  config, entity)` streams the rows. Both accept the organisers' JSON dicts or typed models.
- **Field types:** integer, decimal (exact `Decimal`), boolean, string (pattern, length, name hints), text, date, timestamp
  (UTC), uuid (version 4), email and url (reserved example domains only), category, array, nested object.
- **Distributions:** uniform, normal, weighted, sequential, skewed. An array length can be shaped with `<field>.count`.
  A field's own limits always win over a distribution.
- **Keys and relationships:** primary and composite keys, foreign keys, one-to-one, one-to-many fan-out (any depth),
  optional parents, a second foreign key on a child, unique fields. Referential integrity holds in all valid data.
- **Rules inside valid data:** derived product, derived sum over child rows, conditional required, compare (also timestamp
  against date), min age, max duration. Related dates are generated close together.
- **Profiles:** `sparse` leaves about 70 % of optional fields empty (or any `optional_field_null_rate`); keys, required
  fields and fields used by a rule are never emptied.
- **Reproducible:** every row has its own seeded stream (`stream(seed, entity, row_index)`, SHA-256). The same schema,
  config and seed give the same rows on any machine; the seed can be a number or text. No `hash()`, `uuid4()`, wall clock or
  set order anywhere.

## How other modules use it

```python
from synthforge.generate import generate, resolve_volumes

counts = resolve_volumes(schema, config)          # {"members": 50, "loans": 108, ...}  exact, before generating
for row in generate(schema, config, "loans"):     # one dict per row, in position order
    ...
```

A row is a dict of field name to native Python value (`str`, `int`, `Decimal`, `bool`, `date`, `datetime`, `list`, `dict`,
`None`). `None` means empty; an absent key means missing (module 2's defect removes the key). Keys starting with `_` are
metadata: `_position` (1-based) and `_row_id` (`orders:17`). Writers drop them. Rows are fresh dicts on every call, so
injecting defects never changes later calls. `Stages(generate=generate)` plugs straight into the runner.

## Evidence

- 212 tests pass in about 10 s (`cd code && PYTHONPATH=src pytest test/schema_data`). One more runs once the runner is
  merged: it drives `run()` with our `generate` and checks the manifest counts and the pack fingerprint.
- **Independent self-check** (`generate/conformance.py`, written separately from the generator): every value's type, range,
  length, pattern and enum; required and unique; primary and composite keys; every foreign key; one-to-one; the rules; row
  counts. Generated data passes on the retail samples (P01, P02), our library demo, the shipment events (nested object,
  arrays), the registration form and the appointments, in valid and sparse mode, across more than 400 seeded runs with
  no problem. 34 tests plant one fault each (26 on retail data, 8 inside arrays and objects) and require the check to report it.
- The SQL file of the organisers' retail schema imports to the same entities, fields, keys, relationships and
  recoverable rules as their canonical JSON.
- Speed, one process: about 7,000 `orders` rows per second (each order rebuilds its own lines for the sum rule),
  4,000 `customers`, 25,000 `order_items`. 100,000 orders take about 14 s.

## Limits

- Importers: canonical JSON and SQL DDL only. JSON Schema, OpenAPI and CSV data dictionary are not imported.
- SQL cannot express derived sums or conditional rules; they are listed as "not imported" and added in the designer.
  Composite UNIQUE constraints are not imported.
- Relationships: no self-references or cycles (rejected with a clear message). A foreign key picks a parent at random;
  there is no fan-in distribution.
- A unique field with a pattern is made unique by redrawing, so its rows depend on earlier ones. Asking for more distinct
  values than the pattern can give fails early with the field name.
- Names, companies and sentences come from Faker, driven by our seeded stream, and are fictional. A new Faker version can
  change the words for the same seed, so `requirements.txt` must pin it (`faker==40.69.0`) along with `pydantic>=2.9`,
  `sqlglot` and `pytest`.
- Pipeline configs get their size from the `pipeline` section (batches x events per batch) and events are placed on the timeline
  (`generate/stream.py`); API configs get their body counts from the planner's `make_api_plan`. The volume checks apply to dataset
  (ETL) configs only.
- Rules other than the six above (including cross-table rules beyond a sum) are not applied while generating.

## Country codes and period seeding

- **Country codes:** `semantic_type: "country.code"` gives any of the 249 ISO 3166-1 alpha-2 codes (`generate/countries.py`, from the IANA iso3166.tab), and `"country.name"` gives the matching name. A plain string field named `country_code` (or `country` with `max_length: 2`) gets the same codes. An enum or pattern still narrows the choice.
- **Period seeding:** `"period_seeding": {"field": "orders.order_ts", "start": "2026-01-01", "end": "2026-12-31", "per_day": {"min": 0, "max": 6}}`. Day `d` holds `per_day` rows (a fixed number, or a seeded draw per day), and row `k` of a day depends only on (seed, entity, day, k). So a November-only run gives exactly the November rows of a full-year run. `start`/`end` can come from a `date_range` on the same field. Only a top-level entity (not counted per parent) can be period seeded, and it takes no `volume`. Positions (`_position`) count within the run; a `sequential` distribution counts by position.
- **derived_sum:** a child summed by a `derived_sum` rule must be counted per parent through that relationship. A flat count now gives a clear `ConfigError` instead of a `KeyError`.
