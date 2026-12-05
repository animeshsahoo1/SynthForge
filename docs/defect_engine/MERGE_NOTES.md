# Merge notes

**Status (5 Dec): merged.** The package now lives in `code/src/synthforge/defects/` (`rng.py` is now module 1's `synthforge.rng`; stand-ins `schema.py`, `config.py`, `rules.py` are still in `adapters/`, while `rows.py`, `events.py` and `api_rows.py` are only used by tests; the runner stages in `code/src/synthforge/planner/` feed it module 1's rows). See `docs/modules/defects.md` for what changed and what is open.

Original plan, kept for reference (paths below are his, before the move):

## Steps

1. Move the files as below and change the package name in imports (all imports inside the engine are relative).
2. Replace each stand-in, then run the tests.
3. Settle the open agreements and add one contract test for each.

## Where files go

| Here (`src/defect_engine/`) | At merge | Owner |
|---|---|---|
| `planner/` | `code/src/synthforge/planner/` | 2 |
| `defects/`, `ledger/`, `catalog/` | `code/src/synthforge/defects/` | 2 |
| `engine.py`, `apply.py`, `fields.py` | `planner/` or `defects/`; check whether persons 1 or 4 already have the `fields.py` helpers | 2 |
| `providers/api.py`, `providers/pipeline.py` | `planner/` or `defects/`; agree with person 3, who runs the chain | 2, 3 |
| `tests/unit/`, `tests/packs/`, `tests/helpers.py`, `tests/conftest.py`, `tests/packs_util.py` | `code/test/defects/` | 2 |
| `tests/oracle.py`, `tests/stream_oracle.py` | dropped; use person 4's validator | 4 |
| `scripts/run_pack.py` | dropped once the runner exists | 3 |

## Stand-ins to replace

| Stand-in (`adapters/`) | Replaced by | Owner |
|---|---|---|
| `schema.py`, `config.py` | `synthforge.model` | 1 |
| `rng.py` | `synthforge.rng.stream` | 1 |
| `rows.py`, `packs.py` | generator output | 1 |
| `api_rows.py` | generator: request and response bodies, `api.layout(schema, config)` says how many | 1 |
| `events.py` | generator: clean events plus `new_event(batch, i)` for volume spikes | 1 |
| `rules.py` | `synthforge.rules` `check`, `violate`, `enforce` | 4 |

## Interface

```python
# dataset mode
plan   = engine.make_plan(schema, config, catalog, rows, profile)          # rows: {entity: [row dict]}
result = engine.inject(schema, config, catalog, rows, plan, pack_id=None)  # input rows are not modified
result.rows, result.ledger, result.report  # report: record_counts, applied_rules, quality_mix,
                                           # expected_failures_by_check, shortfalls

# API mode
api.layout(schema, config)                                  # {entity: clean bodies needed}
result = api.run(schema, config, catalog, rows, profile, pack_id=None)
result.cases, result.ledger, result.shortfalls

# pipeline mode
result = pipeline.run(schema, config, catalog, events, profile, new_event=None, next_schema=None, pack_id=None)
result.partitions, result.checkpoints, result.ledger, result.shortfalls, result.next_entity
```

Write ledgers with `ledger.write_ledger(path, result.ledger)`.

## Agreements still needed

| Gap | With | Question | What the engine does today |
|---|---|---|---|
| G2 | 4 | `derived_product`, `derived_sum`, `conditional_required` rules in stage 1 | implemented in the rules stand-in |
| G3 | 3, 4 | How writers and validator handle drifted records | drifted rows carry the new schema version; `next_entity` describes them |
| G4 | 1, 4 | Time defects need `stream` metadata | only pipeline mode applies them |
| G6 | 1, 3 | What the engine receives, against streaming | whole tables in memory |
| G7 | 3 | Who assigns `record_position` | the engine; pipeline uses `file:line`, API uses the case id |
| G12 | 1 | Shape of field and rule level percentages | `quality_mix.fields["entity.field"]`, `quality_mix.rules["R01"]` |
| G13 | 1, 5 | Good-data % field and UI input | derived from bad, anomaly and boundary shares |
| G18 | 4 | Root cause only: duplicate-key copies; a malformed foreign key | one expected check per ledger row; auto-targeting avoids value defects on foreign keys |
| Drift check | 4 | Batch mean or median for distribution drift | heavy outlier injection hid a 3x shift from batch means; the test checker uses medians |
| Delivery files | 3 | API request files and 422/207 response bodies; partition and checkpoint writing | engine returns `cases`, `partitions`, `checkpoints` |
| Shortfalls | 3, 4 | Structure in manifest and report | `rule_id`, `defect_id`, `requested`, `actual`, `reason` |

## Contract tests to add (`code/test/contracts/`)

- Generator rows go through `make_plan` and `inject` unchanged in shape.
- Every ledger row's `expected_check` is reported by the validator at its `record_position`, and nothing else is.
- Same config and seed give byte-identical ledger and data.

## Limits

- Reconciliation is proven only against the test checkers here, which use our rules stand-in.
- Tested on Python 3.15; the target 3.12 is untested.
- Primary keys that no other table references can take value defects; outliers and boundaries avoid all primary keys.
- API mode allows value and rule defects only; a profile-only API config injects nothing.
- Pipeline mode: numeric distribution shift only; key, orphan and plain duplicate-key defects are shortfalls.
- Profile-only pipeline runs need at least 8 batches for batch defects.
- P03 totals differ from the sample (99 ledger rows against 105) because event volumes come from our stand-in generator.
