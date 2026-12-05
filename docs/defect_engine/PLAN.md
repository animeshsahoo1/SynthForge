# Defect engine (module 2): phase plan

Owner: person 2. Scope: planner, defects, anomaly ledger. Built here in `defect_engine/`, separate from
`code/src/synthforge/`, so nothing touches other modules until merge. See [README.md](README.md) for folder rules,
[HANDOVER.md](HANDOVER.md) for the current state, [MERGE_NOTES.md](MERGE_NOTES.md) for what changes at merge.

Order: **relational ETL first** (P01 → P02), then web form (P05), then API (P04), then pipeline (P03).

---

## 1. Sources

| Source | Path | Used for |
|---|---|---|
| Problem statement | `../UC08_SynthForge_Problem_Statement.pdf` | Reqs 6, 7, 8, 9, (10, 12, 13) |
| Defect catalog | `<SAMPLE>/02_generation_config/defect_catalog.json` | Types, class, params, expected check |
| Profiles | `<SAMPLE>/02_generation_config/profiles/*.json` | Default quality mix and suggested defects |
| Packs P01–P05 | `<SAMPLE>/03_sample_packs/` | Inputs, ledgers, `expected_results.json` |
| Conventions | `<SAMPLE>/How_To_Use_Data.md` Part C, `docs/Data and FAQs/FAQ.md` | Allocation, root cause, formats |

`<SAMPLE>` = `C:\Users\hp\Desktop\codeITOn\UC08_SynthForge_Sample_Data\SynthForge_Sample_Data`, read through the
env var `SYNTHFORGE_SAMPLE_DIR` (default to that path). Tests skip with a reason when it is not found.

---

## 2. Decisions already made (from the analysis)

| # | Decision | Basis |
|---|---|---|
| D1 | Defects are grouped by **what they act on** (value, record, relationship, rule, batch), not by mode. Modes only supply targets (dataset, api, pipeline). Web form = dataset mode. | Same defect used across all 4 packs; P05 `mode: dataset` |
| D2 | Eligibility reads **schema features** (has PK, has relationships, has rules, has `stream`), never the mode name | Keys are only "ETL" because only retail has them |
| D3 | Four classes: good, bad, anomaly, boundary_valid. Three budgets: bad, anomaly, boundary | Catalog `class`; P05 9 + 9 |
| D4 | Precedence rule > field > entity > dataset > profile | FAQ Q18 |
| D5 | Budget = `round_half_up(base_rows × pct / 100)`, `Decimal` maths; base rows = rows before duplicates are added | P02: 193 order lines, not 195 |
| D6 | Explicit rules first (`count`, `percentage`, `record_positions`) and **always honoured**, even above the budget; weighted rules share the rest by largest remainder; ties go to config order | P02 D11 = 2; P03 3% but 101 rows |
| D7 | Orphan: children use the **child's** bad budget; the removed parent is not in the parent budget and gets a ledger row with `expected_check = none` | P02 D10, L0005 |
| D8 | Batch targets (pipeline) use no row budget and are not counted as anomaly rows | P03 `generated_anomaly_rows: 0` |
| D9 | One defect per row, plus **locks** on related parent/child rows so one defect never hides another | BART; R02 skipped if a line has a finding |
| D10 | Apply order: boundary and anomalies → recalculate derived fields → bad defects | P02 `defect_options.apply_order` |
| D11 | `record_position` = 1-based position in the **output** file, assigned by the engine after removals and appends | Ledger field dictionary |
| D12 | Anomalies are injected strongly enough to cross the config's `anomaly_checks` thresholds | IQR k=3, volume 3×, drift 2×, gap 30 min |
| D13 | NULL/BLANK/MISSING only on required fields; `MISSING_FIELD` skipped with a shortfall if CSV or XLSX is an output format | Optional null gives no finding; FAQ Q22 |
| D14 | Every shortfall is recorded: `requested`, `actual`, `reason` | BART Task 4 |
| D15 | Randomness only via `stream(seed, "defects", ...)`, separate from the generation stream; no `hash()`, `uuid4()`, set order or clock | BUILD_PLAN §9 |

Inferred decisions (D5 base rows, D6 ties and overflow, D8) are documented in the module note, as FAQ Q18/Q19 allow.

---

## 3. Isolation rules (no interference)

- Write only inside `defect_engine/`. Do not edit `code/`, `samples/`, `docs/`, root files or other people's folders.
- After each phase (tests green, handover written), commit **only** `defect_engine/` (`git add defect_engine/`),
  message `defect_engine: phase <n> <name>`. Never commit other paths. Push `arpit/dev` only once the assigned work is complete
  (asked by the owner on 2026-12-05). No changes to the root
  `.gitignore`; this folder has its own.
- Things owned by others are **stand-ins** in `src/defect_engine/adapters/`, each marked `# STAND-IN: replaced at merge by <owner>`:

| Stand-in | Real owner | What it does here |
|---|---|---|
| `adapters/schema.py` | 1 (`model/`) | Loads canonical JSON into plain dataclasses |
| `adapters/config.py` | 1 (`model/`) | Loads a generation config and a profile |
| `adapters/rng.py` | 1 (`rng.py`) | `stream(seed, *parts) -> random.Random` from SHA-256 (agreed signature) |
| `adapters/rows.py` | 1 (generator), 3 (writers) | Reads a pack's CSV/JSON back into typed row dicts as clean input |
| `adapters/rules.py` | 4 (`rules/`) | `check`, `violate`, `enforce` for compare, derived_product, derived_sum, conditional_required, min_age, max_duration_minutes |
| `tests/oracle.py` | 4 (validator) | Tiny test-only checker that proves each ledger row really fails (or passes) its expected check. Never shipped |

- Clean input for tests: P01 rows for P02's config. For P05 (no clean pack), rebuild clean rows by restoring the ledger's `original_value`s.
- Python 3.12 syntax only (local is 3.15), stdlib + pytest. No pydantic here, so the swap to person 1's models is a thin mapping.

---

## 4. Phases

Every phase ends with: tests green → write `handovers/PHASE_<n>.md` from the template → update `HANDOVER.md`.
Do not start the next phase until the handover is written.

### Phase 0 · Scaffold and stand-ins
- Create the folder tree (README §Folder), `pyproject`-free layout run with `python -m pytest` from `defect_engine/`.
- `tests/conftest.py`: sample dir lookup, fixtures for each pack's config, schema, ledger and expected results.
- Stand-ins: `schema.py`, `config.py`, `rng.py`, `rows.py` (CSV only first).
- **Done when:** all 5 canonical schemas, 5 configs and 9 profiles load; P01 CSVs read into typed rows (362 rows); same `stream` parts give the same numbers.

### Phase 1 · Catalog, defect base, registry, ledger model
- `catalog/catalog.py`: load `defect_catalog.json` (22 entries) into `CatalogEntry` (id, class, compatible types, targeting, default params, expected check).
- `defects/base.py`: `Defect` with `defect_id`, `case_class`, `scope`, `expected_check(target)`, `is_eligible(target, schema, ctx)`, `apply(target, rows, rng, ctx) -> list[LedgerEntry]`. Group bases: `ValueDefect`, `RecordDefect`, `RelationshipDefect`, `RuleDefect`, `BatchDefect`.
- `defects/registry.py`: `defect_id -> class`; unknown id → clear error (custom defects, FAQ Q24, register here).
- `ledger/entry.py`: `LedgerEntry` with the 13 sample columns. `ledger/format.py`: `<null>`, `<absent>`, arrays as JSON text, composite refs `a|b`, decimals at field scale. `ledger/writer.py`: `anomaly_ledger.csv` (header even when empty, `\n`, UTF-8, ids `L0001…` in final order).
- **Done when:** P01 ledger (header only) and P02 ledger re-written from parsed entries are byte-identical to the originals.

### Phase 2 · Planner: counts
- `planner/profiles.py`: merge profile → config (config wins).
- `planner/precedence.py`: resolve bad / anomaly / boundary % per entity (and field, rule when present), returning the level used.
- `planner/allocate.py`: budgets, explicit-first, largest remainder, config-order ties, orphan child counts, boundary cases, batch targets; output `Allocation(id, defect_id, entity, class, requested_rows, how)` and shortfalls.
- Needs relationship child counts for orphans: taken from the clean rows (input to `make_plan`).
- **Done when:** `defect_allocation` and `quality_mix` match `expected_results.json` exactly for **P02 and P05** (and P04, P03 counts: all explicit).

### Phase 3 · Planner: row selection
- `planner/eligibility.py`: per defect, which rows/fields qualify (type, required, has pattern, has enum, FK has a parent with children, etc.).
- `planner/locks.py`: one defect per row; lock related rows (order + its lines for R02, parent + children for orphans and FK sources, one-to-one partner).
- `planner/select.py`: `record_positions` first, then explicit, then weighted, in config order; seeded choice; shortfall with reason when not enough eligible rows.
- Output `Plan`: list of `PlannedDefect(rule_id, defect_id, entity, row_index, field, params)`.
- **Done when:** P02 plan has exactly the allocated rows, no row twice, no locked conflict; same seed → identical plan; different seed → different rows, same counts.

### Phase 4 · Value defects (ETL set first)
- One file each in `defects/value/`: NULL_VALUE, BLANK_VALUE, MISSING_FIELD, INVALID_TYPE, MALFORMED_DATE, OUT_OF_RANGE (far / just_outside, above / below, dates, array size → `array_size`), EXCESSIVE_LENGTH (only allowed chars), ILLEGAL_CHARACTERS (same length), INVALID_ENUM (array items, case near-miss), VALUE_OUTLIER (anomaly), BOUNDARY_VALUE (min, max, min_length, max_length, max_items, value).
- Dotted field paths (`vehicle.make`, `location.city`) supported from the start.
- **Done when:** for each defect, on a clean row, `oracle` reports **only** its expected check; boundary rows report nothing; outliers are outside the IQR fence (k from config) and still pass.

### Phase 5 · Record and relationship defects + final positions
- `defects/record/`: DUPLICATE_RECORD (exact copy appended), DUPLICATE_KEY (copy, same key, one non-key field changed, appended).
- `defects/relationship/`: BROKEN_FOREIGN_KEY (well-formed value that does not exist, seeded), ORPHAN_RECORD (remove parent; one ledger row for the parent with `none`, one per child with `referential_integrity`).
- `ledger/positions.py`: after removals and appends, assign final 1-based `record_position` and `ledger_id` order (sorted as the samples: by entity order then position, documented).
- **Done when:** P02 counts per `config_rule_id` equal P02's ledger (38 rows: 37 findings + 1 removed parent); oracle finds each.

### Phase 6 · Rule defects and apply order
- `defects/rule/inconsistent.py`: INCONSISTENT_FIELD_COMBINATION through `adapters/rules.violate`, keeping every field individually valid.
- `engine/order.py`: boundary + anomalies → `enforce` derived rules (recalculate line and order totals) → bad defects. Ledger notes for recalculated parents (as P02 L0001–L0004).
- BOUNDARY_VALUE `rule_edge` (P05 BV05, BV07).
- **Done when:** P02 R01×5, R02×1, R03×1, R04×1; P05 R01–R03 and both rule edges behave as in its ledger.

### Phase 7 · Engine entry points and full pack runs (**ETL milestone**)
- `engine.py`: `make_plan(schema, config, catalog, clean_counts) -> Plan` and `inject(schema, config, plan, rows_by_entity) -> (rows_by_entity, ledger, report_stub)`. `report_stub` = requested vs actual per rule and per class + shortfalls (input for 3's manifest and 4's report).
- `scripts/run_pack.py <pack> [--seed]`: runs on a pack's config with clean rows, writes `out/<pack>/anomaly_ledger.csv` and `out/<pack>/plan.json`.
- `tests/packs/test_p02.py`, `test_p05.py`: ledger counts by (config_rule_id, case_class, expected_check) and `expected_failures_by_check` match; oracle reconciles 0 missed / 0 unexplained; two runs byte-identical.
- **Done when:** P02 and P05 green end to end.

### Phase 8 · Profiles with auto-targeting
- `planner/autotarget.py`: profile-only configs (no `defects[]`) → pick compatible entity/field/rule targets from `suggested_defects`, seeded, documented.
- **Done when:** every profile plans and injects on every sample schema it fits; incompatible ones give shortfalls with reasons, never crashes.

### Phase 9 · API provider (stage 2)
- `providers/api.py`: cases `API-001…`, batch items `BATCH-01#i`, response cases `RSP-00i`; the same value and rule defects on bodies; ledger `record_ref` = case id.
- **Done when:** P04: 12/20, 3/8, 2/4 invalid; ledger 17 rows matching by rule and check.

### Phase 10 · Pipeline provider and batch defects (stage 2)
- `providers/pipeline.py`: batches, checkpoints `CP-…`, ingest times.
- `defects/batch/`: MISSING_BATCH, VOLUME_SPIKE, TIMESTAMP_GAP, DISTRIBUTION_SHIFT (numeric only, else shortfall), LATE_OR_OUT_OF_ORDER_EVENT, SCHEMA_DRIFT; DUPLICATE_RECORD re-delivery in a later batch.
- **Done when:** P03 allocation and ledger counts match (105 entries; 80 drift).

### Phase 11 · Merge preparation
- `MERGE_NOTES.md` final: file mapping to `code/src/synthforge/planner/` and `defects/`, each stand-in and its replacement, the agreements still open (G2, G3, G4, G6, G7, G12, G13, G18, shortfall structure), tests to move to `code/test/defects/` and `code/test/contracts/`.
- Module note draft for `docs/modules/defects.md`.
- **Done when:** someone can merge by following MERGE_NOTES alone.

---

## 5. Anomaly ledger (cross-phase)

| Phase | Ledger work |
|---|---|
| 1 | Entry model, value formatting, CSV writer, round-trip test on P01/P02 |
| 4–6 | Each `apply` returns its entries (original, injected, expected check, notes) |
| 5 | Final positions and ids; removed-parent and orphan rows |
| 7 | Written per run to `out/<pack>/anomaly_ledger.csv`; reconciled by oracle; deterministic bytes |
| 9–10 | `record_ref` as case id / checkpoint id; `record_position` as case id or `file:line` |

Columns (fixed): `ledger_id, pack_id, config_rule_id, case_class, defect_id, entity, record_ref, record_position,
field, original_value, injected_value, expected_check, notes`.

---

## 6. Acceptance numbers (from the samples)

| Pack | Must match |
|---|---|
| P01 | 0 ledger rows; rows unchanged |
| P02 | Allocation table in `expected_results.json`; 38 ledger rows; checks: required 2, type 5, pattern 1, length 1, range 6, enum 1, duplicate_record 1, primary_key_unique 2, referential_integrity 6, rule R01 5 / R02 1 / R03 1 / R04 1, outlier 4 |
| P05 | 9 bad + 9 boundary of 30; boundary rows pass |
| P04 | 17 ledger rows; 15 bad request rows, 2 bad responses |
| P03 | 105 ledger entries; 101 bad rows; 4 batch conditions |

Exact row choices and values will differ from the samples (FAQ Q9); counts, checks and behaviour must not.

---

## 7. If time is short

Phases 0–7 are the stage 1 deliverable (ETL + web form). Then 8. Phases 9–10 are stage 2. Phase 11 is short and
must happen before merge whatever else is cut.
