# Module 1 plan: Schema and data (ETL first)

Owner: person 1. Living document: tick boxes and edit as we go.
Parent plan: [BUILD_PLAN.md](BUILD_PLAN.md) (sections 3 and 4). Ownership: [FOLDER_OWNERS.md](FOLDER_OWNERS.md).
Case studied here: **relational ETL** (`retail_orders`, packs P01 and P02). Pipeline, API and web-form needs are listed
only where they change a decision now (section 9).

---

## 1. What module 1 is

Read a schema into one internal model, then produce **clean, rule-valid rows** with every relationship intact. Nothing
else. We never break data (module 2), write files (3), validate (4) or draw UI (5).

```
schema file ──▶ schema_service/ ──▶ model.Schema ─┐
generation config ───────────────▶ model.Config ──┼──▶ generate/ ──▶ rows (dict per row)
seed ────────────────────────────▶ rng.stream ────┘
```

**Marks we serve:** schema, constraint, relationship and data correctness (20%). Also reproducibility (10%) through
`rng.py`, and breadth (15%) through the importers and field types.

**Everyone depends on us**, so the first deliverable is the shared contract (section 3), not features.

---

## 2. What the ETL case needs from us

Schema `retail_orders`: 6 tables, 5 relationships, 4 rules.

```
suppliers --1:N (optional parent)--> products --N:1--> order_items
customers --1:1--> loyalty_accounts
customers --1:N--> orders --1:N--> order_items
```

| Need | Where it shows up in P01/P02 | Our job |
|---|---|---|
| Parents before children | suppliers → products; customers → orders → order_items | Topological order (`graphlib`) |
| Optional parent | `products.supplier_id` null rate 0.15 | Draw null at the configured rate |
| One-to-one | `loyalty_accounts`, probability 0.6 per customer | Each customer gets 0 or 1; never 2 |
| One-to-many fan-out | `order_items`, 1 to 4 per order | Child count per parent from config |
| Composite key | `order_items (order_id, line_no)` | `line_no` runs 1..n inside each order |
| Second FK on a child | `order_items.sku` → products (REL5) | Draw from existing products |
| Distributions | weighted, normal, sequential, skewed, optional_parent | One function each |
| Patterns | `SUP-###`, `LOY-######`, `AAA-####`, name regex | Pattern generator |
| Fictional values | `example.test` emails, `example.com` URLs | Own generators |
| Derived values | `line_total`, `total_amount`, `shipped_date` | Must be right in clean data (see 4.5) |
| Decimals | scale 2, exact sums | `Decimal`, never `float` |
| Date range | `orders.order_date` 2026-06-01 to 2026-11-20 | Config range, clipped to the schema range |
| Exact child counts up front | Module 2 needs "2% of 193 order lines" before injecting | `resolve_volumes()` (section 3.4) |

Counts to hit with the P01 config (seed differs, so rows differ, counts must follow the same rules): suppliers 6,
products 20, customers 40, orders 80, loyalty_accounts about 0.6 × 40, order_items between 80 and 320.

---

## 3. The shared contract (first 45 minutes, nothing else first)

Written by us, read by everyone. Keep it small; changes after hour 1 go through us.

### 3.1 `model/` (pydantic v2)

Mirror the organisers' canonical JSON exactly, so that file loads with no conversion.

| Class | Fields (from `retail_orders.canonical.json` and How_To_Use_Data Part D) |
|---|---|
| `Schema` | `schema_id`, `schema_version`, `title`, `description`, `entities`, `relationships`, `rules` |
| `Entity` | `name`, `description`, `primary_key: list[str]`, `fields`, `stream` (optional, pipeline) |
| `Field` | `name`, `type`, `required`, `unique`, `default`, `description`, `min`, `max`, `min_length`, `max_length`, `scale`, `pattern`, `enum`, `items`, `min_items`, `max_items`, `fields` (nested), `csv_delimiter`, `semantic_type` |
| `Relationship` | `relationship_id`, `parent`, `parent_key`, `child`, `child_key`, `cardinality` (`one_to_one`, `one_to_many`), `optional_parent` |
| `Rule` | `rule_id`, `entity`, `type`, plus type-specific params (kept as extra fields; module 4 interprets them) |
| `Config` | `config_id`, `config_version`, `schema`, `seed`, `profile`, `volume`, `date_range`, `distributions`, `quality_mix`, `defects[]`, `boundary_cases[]`, `anomaly_checks[]`, `outputs` |

Field types: `integer decimal boolean string text date timestamp uuid email url category array object`.
`Config` keeps the defect and quality parts as-is; module 2 owns what they mean.

**Done when:** all 5 canonical schemas and the P01 to P05 configs load and round-trip.

### 3.2 `rng.py`

```python
def stream(seed, *parts) -> random.Random
```

- Key = SHA-256 of `seed` and `parts` joined with an unambiguous separator; seed the `Random` from the digest.
- Text and number seeds both work (`"2026-11"` or `20261125`). `20261125` and `"20261125"` give the same stream on purpose.
- Only source of randomness in the whole repo (no `hash()`, `uuid4()`, bare `random`, wall clock, set order).
- Tests: same input same output; different parts different output; stable across processes (a fixed expected value).

### 3.3 Row format

- A row is a `dict` of field name to **native Python value**: `str`, `int`, `Decimal`, `bool`, `date`, `datetime`, `list`, `dict`, `None`.
  UUIDs and emails are `str`. Writers (3) format them.
- Optional field left empty: key present with `None` (our proposal). Module 2's "missing field" defect removes the key. Propose to 2 and 3 now.
- Meta keys start with `_`: `_row_id`, `_position` (1-based within the entity; the ledger's `record_position`), `_case_id`, `_batch`.
  We set `_row_id` and `_position`; the rest belong to modules 2 and 3. Writers drop `_` keys.
- Decimal values are `Decimal` quantised to the field's `scale` with `ROUND_HALF_UP`.

### 3.4 Functions the runner and planner call

```python
resolve_volumes(schema, config) -> dict[str, int]        # exact row count per entity, before generation
generate(schema, config, entity) -> Iterator[dict]       # streams rows in position order
```

- `resolve_volumes` is needed because child counts come from fan-out (193 order lines in P01). Module 2 computes
  budgets from these numbers, so they must be exact and equal to what `generate` yields.
- `generate` is a generator. It never holds an entity in memory (`high_volume` profile).
- `generate` for a child needs its parents' keys. We keep a **key pool** per entity (primary-key values only) inside a
  `GenerationContext` the runner creates once and passes in. Costs about 90 MB per million UUID keys; acceptable.

**Agree with:** 2 (row format, `resolve_volumes`), 3 (`generate`, context), 4 (how derived rules get children, 4.5).

---

## 4. Design decisions

### 4.1 Determinism

- Each row gets its own stream: `stream(seed, entity, row_index)`. Fields are drawn in schema order. This is the cheapest
  option that still lets chunked output equal single-pass output.
- Cost: adding a field to the schema changes the other fields' values. Fine, a new schema is a new dataset.
- Anything computed per parent (fan-out count, optional-parent null) uses its own stream: `stream(seed, relationship_id, parent_index)`.
- Unique values (`customer_no`, `email`, `sku`): sequential where possible; for patterns, keep a `set` of used values and
  redraw on collision. Known limit: a redraw makes a row depend on earlier rows, so parallel generation (stage 3) would
  need another approach. Collision is rare below 100k rows.
- Fail early, with a clear message, when a pattern's value space is smaller than the requested row count.

**Not to do** (any of these breaks "same seed, same data"):

- Do not use `hash()`, `uuid4()`, bare `random.*`, `time`/`datetime.now()`, or loop over a `set` or unordered `dict` of values.
  Randomness comes only from `rng.stream`.
- Do not use Faker's own random source. Always set `_fake.random = rng` before every Faker call.
- Do not change the order in which fields are drawn. Schema order only; reordering gives every field different numbers.
- Do not share one stream across rows or entities. One stream per row, one per relationship parent.
- Do not leave Faker unpinned. A new version can change its word lists. Pin it in `requirements.txt` (`faker==40.69.0`)
  and re-run the tests after any upgrade. (To do: one test with a fixed expected name for a fixed seed, so an upgrade that changes output fails loudly.)
- Do not use floats for money. `Decimal` only, rounded half-up to `scale`.
- Do not add a new random call in the middle of a generator without accepting that later values change. Add it at the end.

### 4.2 Field types (requirement 3)

| Type | How | Notes |
|---|---|---|
| integer | uniform / normal / skewed / sequential inside `[min, max]` | Clamp, then check |
| decimal | draw float, convert to `Decimal`, quantise to `scale` | Check range after rounding |
| boolean | `default` hint or 50/50; weighted allowed | |
| string | pattern generator if `pattern`; else `semantic_type` word lists; else random letters; honour `min_length`/`max_length` | Name regex must allow only letters, space, `'`, `.`, `-` |
| text | sentences from a fixed word list | |
| date / timestamp | uniform in range; timestamp as UTC | Range = schema `min/max` ∩ config `date_range` |
| uuid | 128 bits from the row stream, version 4 bits set | Never `uuid4()` |
| email | `{first}.{last}.{n}@example.test` | Number makes it unique (sample does the same) |
| url | `https://{slug}.example.com` | Optional field: null at the configured rate |
| category | `enum`; weighted if configured | |
| array | length in `[min_items, max_items]`; items from `items` spec | CSV delimiter stays a writer matter |
| object | recurse over `fields` | Dotted-column flattening is a writer matter |

Country codes: `country_code` enum comes from the schema; with no enum, draw from the full ISO 3166-1 alpha-2 list
(store as a Python constant, no dependency). Schema enum, if present, narrows the list.
Fictional only: names from a fixed first/last word list we ship, never from a dataset. Faker only if its output is
seeded per row and still fictional; default to own lists (smaller, no version drift).

### 4.3 Distributions (requirement 5)

| Name | Config | Implementation |
|---|---|---|
| uniform | none | `rng.uniform` / `randint` |
| normal | `mean`, `stddev`, `min`, `max` | `gauss`, then clamp or redraw into range |
| weighted | `weights` map | `choices` with weights |
| sequential | `start`, `step` | pure function of row index, no randomness |
| skewed | `min`, `max`, `decay` | geometric weights `decay^k` over `[min, max]` (small values likely) |
| optional_parent | `relationship`, `null_rate` | null with probability, else pick a parent |

Default per type when the config says nothing: uniform.

### 4.4 Relationships (requirement 4)

1. Build the dependency graph from `relationships` (parent before child) and sort with `graphlib`.
   A cycle, or a self-reference, is a clear error (documented limitation).
2. **One-to-many** (`order_items` under `orders`): child count per parent from `per_parent {min,max}`, drawn from the
   parent's own stream. `line_no` restarts at 1 for each parent.
3. **One-to-one** (`loyalty_accounts`): `per_parent_probability`. Never more than one child per parent.
4. **Optional parent** (`products.supplier_id`): `null_rate` from `optional_parent`, else a random parent key.
5. **Other FKs** (`order_items.sku`): pick from the parent's key pool using the distribution if one is set.
6. Child volume is a result, not an input, when a relationship config exists. A plain `volume: N` for a child with a
   required parent is allowed: spread N rows over parents.
7. **Child counts are deterministic from the parent index.** Keep one integer per parent (prefix sums), not the child rows.

### 4.5 Rules inside valid data (the part that needs module 4)

Valid ETL rows must satisfy R01 to R04 (P01 has 0 findings). These are **derived values**, so we compute them in the
generator, with module 4's functions where they exist:

| Rule | Type | Valid-data behaviour |
|---|---|---|
| R01 | derived_product | `line_total = quantity × unit_price`, quantised to scale 2 |
| R02 | derived_sum | `total_amount = Σ line_total` of the order's lines |
| R03 | conditional_required | `shipped_date` set when status is SHIPPED/DELIVERED, else `None` |
| R04 | compare | `shipped_date >= order_date` (draw it as `order_date + 1..N days`) |

**Problem:** the plan puts `derived_*` and `conditional_required` in stage 2 for module 4, but the ETL demo needs clean
data in stage 1. **Proposal for module 4:** `rules.enforce(rule, row, ctx)` exists for `compare` first (by 6 PM) and for
the other three types before the connect step at 10:30 PM. Until then we ship a private fallback inside `generate/`
(`_derive.py`) for R01 to R04, and delete it once `enforce` lands. We do not wait.

**R02 needs children.** `total_amount` is computed from the order's lines, which are generated later. Because child counts
and child rows are pure functions of the parent index and the seed (4.1, 4.4), the orders generator can call
`children_of("order_items", order_row)` to build the lines for one order, sum them, and discard them. The order-items
generator makes the same call, so the numbers match. Cost: lines are generated twice. Acceptable. Tell module 4 that
`enforce` for `derived_sum` receives this helper through `ctx`.

---

## 5. Importers (requirement 2): canonical JSON and SQL DDL

Requirement 2 asks for 2. We do these two (matches the BUILD_PLAN). JSON Schema, OpenAPI and CSV dictionary are stage 3.

### 5.1 Canonical JSON

Validate against the pydantic model, report errors with a path (`entities[2].fields[1].min`). Reject unknown keys with a
warning, not a failure.

### 5.2 SQL DDL (sqlglot)

| SQL | Maps to |
|---|---|
| `CREATE TABLE` | entity |
| `VARCHAR(n)` / `CHAR(n)` | string with `max_length` n (`CHAR(36)` + uuid hint → uuid) |
| `INTEGER` / `DECIMAL(p,s)` / `BOOLEAN` / `DATE` / `TIMESTAMP` | integer / decimal with `scale` s / boolean / date / timestamp |
| `NOT NULL` / absent | `required` true / false |
| `DEFAULT x` | `default` |
| `UNIQUE (col)` | `unique` |
| `PRIMARY KEY (a, b)` | `primary_key` (composite allowed) |
| `CHECK (c IN (...))` | `enum`, type `category` |
| `CHECK (c BETWEEN a AND b)`, `>=`, `<=` | `min` / `max` |
| `FOREIGN KEY` | relationship `REL<n>` in order of appearance; child column nullable → `optional_parent`; child column unique → `one_to_one`, else `one_to_many` |
| `CHECK (a >= b)` on two columns of one table (also inside `x IS NULL OR …`) | `compare` rule |
| `CHECK (t = a * b)` | `derived_product` rule |
| Rule id | from the constraint name prefix (`r04_…` → `R04`), else next free `R<n>` |

**Things the SQL cannot say.** `retail_orders.sql` keeps patterns and URL/UUID hints in comments, and has no marker for
`email`. So:
- Read `-- pattern <regex>` comments per column with a small line pass (sqlglot comment handling is fragile; spike it first).
- Hints by comment or column name: `-- UUID` → uuid; name ending `email` → email; `website` or `url` → url. List each guess in an **import report** so nothing is silent.
- `R02` and conditional rules in comments or complex CHECKs are **not** recovered. Report them as "not imported"; the user can add them in the designer.
- No `INSERT`, `COPY` or `VALUES`: reject (module 3's privacy gate does the real check; we only refuse to parse them).

**Equivalence test (the done criterion).** `retail_orders.sql` imported equals `retail_orders.canonical.json` on:
entities, field names, types, required, unique, min/max, lengths, scale, pattern, enum, default, primary keys,
relationships (parent, child, keys, cardinality, optional). Excluded and documented: descriptions, `semantic_type`,
and rules SQL cannot express (R02, R03).

---

## 6. Our own ETL demo schema (required, the organisers' schema is for testing only)

`samples/etl/<name>.sql` plus `samples/etl/config.json`. Written in the first hours so generation is tested on something
that is not `retail_orders` (proves the tool is generic, FAQ Q36).

Must contain: one optional parent, one 1:1, one 1:N chain of three levels, a composite key, a second FK on a child,
a `compare` rule, and, once module 4 has them, a derived sum. Pick a fictional domain different from retail (library
loans, clinic billing, course enrolment). **Decide the domain in hour 1; do not redesign it later.**

---

## 7. Work order

**Progress (see section 12 for the hardening list):** tasks 1 to 8 done (rng, model, canonical importer, values, distributions, keys and relationships, derived rules R01 to R04, SQL DDL importer, demo schema, array and object types, runner connection, text/min_age/max_duration; 212 tests pass + 1 that needs the runner merged). Task 3 uses Faker (seeded through our stream) for names, companies and text, plus our own regex generator (`generate/pattern.py`) for patterns. Task 9: verified with module 3's runner (neha/dev); module 2's planner is not pushed yet, `resolve_volumes` is ready for it. Tasks 10 and 11 done. Left: merge with the other modules, then speed polish if needed. Known gap outside ETL: rules min_age and max_duration_minutes are not applied (web form and API cases). Our counts differ from the organisers (P01: 200 lines, 22 loyalty vs their 193, 23): different RNG, fine.

| # | Task | Output | Time | Done when |
|---|---|---|---|---|
| 1 ✅ | `rng.py` and `model/` | Contract (section 3) | 4:00 to 4:45 PM | 5 canonical schemas and P01 to P05 configs load; stream tests pass |
| 2 ✅ | Canonical importer | `schema_service/canonical.py`, detection by extension and content | to 5:15 | All 5 sample schemas import |
| 3 ✅ | Value generators, ETL types first | `generate/values.py`: integer, decimal, boolean, string with pattern, category, date, uuid, email, url | to 6:30 | Property tests: every generated value obeys its field limits (hypothesis) |
| 4 ✅ | Distributions | `generate/distributions.py` | to 7:00 | Sanity tests: weights, mean, skew shape, sequential exactness |
| 5 ✅ | Keys and relationships | `generate/relations.py`, `resolve_volumes`, `GenerationContext` | to 9:00 | P01 config: 0 broken FKs, 0 duplicate keys, 1:1 never doubled, optional parent null rate close to 0.15, counts equal `resolve_volumes` |
| 6 ✅ | Derived values (fallback until module 4's `enforce`) | `generate/_derive.py` | to 9:45 | R01 to R04 hold on every generated row |
| 7 ✅ | SQL DDL importer | `schema_service/sql_ddl.py` | to 10:30 | `retail_orders.sql` equals canonical (section 5.2); import report lists guesses |
| 8 ✅ | Our ETL demo schema and config | `samples/etl/` | alongside 7 | Imports, generates, no broken links |
| 9 ✅ (runner) | Connect with the runner (3) and planner (2) | `generate()` and `resolve_volumes()` used for real | 10:30 PM to 12:00 | ETL demo works in the browser |
| 10 ✅ | Remaining baseline types | text, timestamp, array, nested object; `sparse` null rate; text seeds | after 12:00 if free, else folded into 3 | Property tests for each; web-form schema (module 4) generates |
| 11 ✅ | `docs/modules/schema_data.md` | Short note for the README: what it does, limits | before 3:00 AM | Reviewed by 5 |

If time slips, **cut order:** keep 1 to 9. Item 10 for array and nested object is needed by the web-form demo, so
ask module 4 early which types their form really uses.

---

## 8. Tests (`code/test/schema_data/`, offline, `tmp_path` only)

| Test | Proves |
|---|---|
| `stream` stability | Determinism; fixed expected value |
| Same config + seed twice → identical rows | Reproducibility at row level |
| Seed change → different rows | Seed is used |
| Property: all field limits (range, length, scale, pattern, enum, required) | Correctness |
| Property: unique fields have no repeats (pattern collision redraw) | Uniqueness |
| P01 config: FKs, 1:1, optional parent rate, fan-out bounds, composite key | Relationships |
| Row `i` generated alone equals row `i` in a full run | Chunk independence |
| `resolve_volumes` equals the length of `generate` per entity | Contract with module 2 |
| SQL import equals canonical (section 5.2) | Importer |
| Bad schema inputs (cycle, empty enum, min > max, unknown type, pattern space too small) | Clear error, no crash |
| Contract tests in `code/test/contracts/`: row format, `generate` and `resolve_volumes` signatures | Other modules can rely on us |

We compare against the organisers' packs **by behaviour, not by row** (FAQ Q9): counts follow the config, links hold,
rules hold. P01's `expected_results.json` is the answer for "0 findings".

---

## 9. What this means for the other three cases (decide now, build later)

- **Pipeline:** needs `entities[].stream` in the model (event key, time fields, checkpoint, schema version, delivery
  fields), timestamps and a nested object. The model already has them; the generator for events is stage 2.
- **API:** request and response bodies come from the same generator. No extra work in the model.
- **Web form:** arrays (`sessions`), `min_age` and `status_dependent` rules (module 4), boundary cases (module 2).
  Nothing extra for us beyond item 10.

---

## 10. Risks

| Risk | What we do |
|---|---|
| Module 4's derived rules are late | Fallback `_derive.py` (4.5); delete when `enforce` lands |
| sqlglot drops the pattern comments | Line pass for `-- pattern`; spike in the first hour of item 7 |
| Row format disagreement with 2 and 3 | Settle the three open points in 3.3 in the first 45 minutes |
| Float rounding breaks R01/R02 | `Decimal` everywhere; test that sums are exact |
| Pattern collisions at volume | Redraw with a used-set; early error if the space is too small |
| 100k rows in under 30 s | Per-row stream is the cheap option; measure at 10:30 PM; if slow, lighter seeding for non-key fields |
| Key pool memory at 1M rows | Keys only; documented limit |
| Nobody agrees the date semantics | Dates are `date` objects in rows; UTC `datetime` for timestamps; writers format |

## 11. Open questions

- Optional empty field: `None` (our proposal) or key absent? Affects module 2's `NULL_VALUE` versus `MISSING_FIELD`.
- Should `order_items.unit_price` be copied from the referenced product (the schema's description says so)?
  The schema alone cannot express it. Proposal: yes for our demo through a small optional `copy_from` entry in the config; off by default.
- Does the mentor's validator use our importer's output, or only the data files? (BUILD_PLAN section 8.)
- Does a "country code" mean phone codes too? (Already on the mentor list.)

---

## 12. Rule: optional items in our pipeline are mandatory, and input/output must be exact

Decided 5 Dec: anything the problem statement calls optional, or that we had parked, still gets built if it sits inside the
ETL flow. Inputs fail with a clear `path: reason` message; outputs are exactly what the schema says, never silently wrong.

| # | Item | Why it counts | Status |
|---|---|---|---|
| H1 | **Config checked against the schema** (`validate_config`): unknown entity or field in `volume`, `distributions`, `date_range`; distribution type not valid for the field type; weights for values outside the enum; negative or zero volume; child with no parent volume; wrong relationship in `volume`; one-to-one with more children than parents; all problems listed at once | Requirement 5. A bad config must be refused up front, not fail halfway or give wrong data | **done** (6 tests; all 5 organiser configs pass, no false alarms) |
| H2 | **Distributions never leave the field's limits** (normal, uniform, skewed, weighted) | Requirement 3 and scoring "constraint correctness" | **done** (3 tests) |
| H3 | **Conformance check on all output** (test helper): every value has the right type, is within min/max, length, pattern, enum, required is not empty, unique has no repeats, FKs resolve, R01 to R04 hold; run on P01, P02 and our demo | "Output 100 % accurate" needs proof, not only spot checks | **done**: `generate/conformance.py` (independent of the generator) + 36 tests, incl. 26 injected faults it must catch; 378-run sweep, 0 problems |
| H4 | **Array and nested object types** (requirement 3 lists them; task 10 had them "if free") | Core requirement even though the ETL sample does not use them | **done**: objects, arrays, `<array>.count` distribution, distinct enum items; checker looks inside both; 16 tests; 168-run sweep on P03 and P05 clean |
| H5 | **Sparse profile** (`optional_field_null_rate 0.7`) and null rate for optional fields in general | Requirement 6; the sample profile exists for ETL | **done** (includes the blank weight option of P05) |
| H6 | **Seed handling**: int or text, empty text rejected, same stream for `20261125` and `"20261125"` (done) | Requirement 5 and reproducibility | **done** |
| H7 | **Importer input limits**: empty file, non-UTF-8 bytes, huge file, duplicate table or column names, unknown SQL types (reported), INSERT or data rows (rejected, done) | Privacy gate (requirement 17) and "full proof" input | **done**: empty, wrong shape, non-UTF-8, over 5 MB, BOM, duplicate tables and columns, INSERT |
| H8 | **Our own ETL demo covers every relationship kind and a compare rule** (task 8) | Required demo | **done**: `samples/etl/` (library loans: SQL, canonical JSON with R01 to R05, config) + 29 tests |
| H9 | JSON Schema, OpenAPI and CSV dictionary importers | The ETL samples ship only canonical JSON and SQL, and the statement asks for 2. Not in our flow, so stage 3 as planned | parked |


## 13. Integration notes (5 Dec, checked against `origin/neha/dev`)

- **Runner (module 3):** `Stages(generate=generate)` works as is. `generate(schema, config, entity)` takes the plain dicts the
  runner passes (or typed models), shares one context per schema and config, and returns fresh row dicts each call. Run on the
  library demo: record counts equal `resolve_volumes`, same seed gives the same pack fingerprint, other seed differs.
  Test: `test_integration.py` (the runner part skips until the runner is merged here).
- **Planner (module 2):** call `resolve_volumes(schema, config)` for exact per-entity counts before injecting. Row shape is the
  contract in section 3.3 (`None` = null, absent key = missing, `_position` 1-based, `_row_id` is text like `orders:17`).
- **Speed** (one process): `orders` 7,000 rows/s, `customers` 4,100 rows/s, `order_items` 25,000 rows/s;
  100,000 orders in 14 s (target was 100,000 rows in 30 s). The runner caches up to 200,000 rows per entity across formats.
- **For module 3:** the organisers' configs name the SQL format `sql_insert` (output path `output/data/sql_insert/<schema>_inserts.sql`),
  but the writer is registered as `sql` and its path is `data/sql/<schema_id>.sql`, so `sql_insert` is reported as skipped.
  XML, Parquet and XLSX writers are not built yet (their own note says so).

- **Defect engine (module 2), merged 5 Dec:** `arpit/dev` is merged and lives in `synthforge/defects/`; `synthforge/planner/` feeds it our rows
  and gives the runner `make_plan` and `inject`. Fixed on the way: dates as real objects, and out-of-range values on unique fields.
  `python -m synthforge.planner ../samples/etl/config_defects.json` shows the defects. Details and open items: `docs/modules/defects.md`.


---

## 14. CHECK WHEN MERGING WITH RIJU'S VALIDATOR (module 4): counting convention

Written 5 Dec. Not checked yet: `riju/validator` has not been opened or merged. Do this at the merge, before trusting any
"requested against actual failures" number.

**The risk.** Our data is built to the organisers' sample convention: **one root cause per bad row**, and the ledger's
`expected_check` names that one cause. If the validator counts more findings than the ledger promises, requested and actual
failures disagree and the accuracy criterion (20 %) suffers. The data is not wrong; the counting has to match.

**Convention 1: a dependent rule is not counted when its operand is already bad.**
- Example in our demo: `loan_items[15].days = -9` (OUT_OF_RANGE, expected `range`). `line_fee` still holds the old value, so
  `line_fee = days x daily_fee` is also untrue on that row. Expected: the validator reports `range` only, not `rule:R01`.
- Same for `loans.status = UNKNOWN` (INVALID_ENUM): R03 (`returned_on` must be empty unless RETURNED) is not counted.
- Organisers' proof: P02 `order_items[31].quantity = -14` keeps `line_total = 56.42` (the product would be -789.88). Their
  `expected_results.json` counts that row once (`range`), and `rule:R01` is 5, the deliberately broken totals only.
- The engine follows it (`adapters/rules.py` `evaluable()`), and the 184 engine tests reconcile exactly on it.
  `generate/conformance.py` is deliberately stricter, so its extra lines are informational, not errors.

**Convention 2: a duplicate counts once.**
- Example: `DUPLICATE_KEY` on `members[7]` also repeats `member_no` and `email` (both unique). Expected: one finding
  (`primary_key_unique`), not three `unique` findings.
- Organisers' proof: P02 `DUPLICATE_RECORD` is an exact copy of a customer (`customer_no` and `email` are unique too) and
  the key counts it once, `duplicate_record: 1`, with no `unique` count for customers.
- Open in Arpit's notes as G18 (`docs/defect_engine/MERGE_NOTES.md`).

**How to check at the merge (about 10 minutes):**
1. `python scripts/demo_small_defects.py` and run the validator on `demo_output/small_defects/` (`<table>.csv` plus
   `anomaly_ledger.csv`). Every ledger row's `expected_check` must be reported at its `record_position`, and nothing else.
2. Look at `loan_items[15]` (R01 must NOT be reported), `loans[12]` (R03 must NOT be reported) and `members[7]`
   (one finding, not three).
3. If the validator over-counts, change the validator (skip a rule when one of its fields already fails its own check; report a
   duplicate once). Do not change the data: it matches the organisers' sample.
4. Add the contract test Arpit listed: same config and seed give a byte-identical ledger and data, and every ledger row
   reconciles with the validator's findings. Put it in `code/test/contracts/`.

- **Arpit's issue list (5 Dec), all seven handled:** date shape (his suite runs on text and on our row shape: 809 tests), unique-field bad values,
  event time and the custom-profile placeholders, row tags, API and pipeline tags, and the schema/config adapters
  (`make_plan`, `make_api_plan`, `make_pipeline_plan` take dicts or models). Module 1 now generates pipeline events (`generate/stream.py`)
  and API bodies, so those configs no longer fail with "no volume". Random stream swapped to `synthforge.rng`. Details: `docs/modules/defects.md`.


### 14.1 Result of the check (6 Dec, after merging Riju's validator)
- Ran `scripts/validate_our_pack.py`: our generator, Arpit's defects and Neha's writers, then Riju's `validate()`.
- Clean data (`config.json`): 581 of 581 records valid, PASS. Small defect pack: PASS, 0 missed, 0 unexplained.
- `config_defects.json`: 59 ledger entries, 59 expected failures, **0 missed**; at 3,000 books and members, 3,311 and 3,311, 0 missed.
  So the one-root-cause-per-bad-row and duplicate-counted-once convention matches between the engine and the validator.
- The only "unexplained" findings are the config's own `outlier` check (IQR, k=1.5) on `loan_items.days`, which is a skewed
  distribution with a long tail, so natural values (27 to 32) are flagged beside the planted 38 to 42. Not a bug; a config choice.
- Validator needs `pyarrow` to read Parquet (organisers' P01 pack). Add it to the requirements.


## 15. Schema importers (added 5 Dec)

`import_schema(path_or_text, schema_id=None, entity_name=None)` now reads six formats and detects the format from the content:
canonical JSON, SQL DDL, **JSON Schema**, **OpenAPI 3 (YAML or JSON)**, **CSV data dictionary** and **CSV template**.
Each one returns the canonical `Schema` and a report (`guesses`, `skipped`). Tested against the organisers' files in `code/test/schema_data/test_format_importers.py`:
the imported model equals the canonical JSON in every field the generator or validator reads, and the JSON Schema import generates the same rows as the canonical one.

What the formats cannot carry (all listed in the report, never silent):
- **Entity name**: JSON Schema, CSV and OpenAPI-inline have none; it is guessed (`shipment_event`, `event_registration`). Pass `entity_name="shipment_events"` to match a config.
- **Rules**: read from `x-rules` (OpenAPI) and `Rule R01: a >= b` in a JSON Schema description. A CSV dictionary only *names* rules (`R01`), so they are listed to be added in the rule designer.
- **Date and timestamp ranges** in OpenAPI (JSON Schema uses `x-minimum` / `x-maximum`), key and stream settings (guessed from names), and relationships between entities.
- A **template** (header plus sample rows) has only guessed types; ranges, patterns and categories need a data dictionary.
