# Merge notes

Filled in as phases finish; completed in phase 11. Nothing here is done before merge.

## Where files go

| Here | At merge | Owner |
|---|---|---|
| `src/defect_engine/planner/` | `code/src/synthforge/planner/` | 2 |
| `src/defect_engine/defects/`, `ledger/`, `catalog/` | `code/src/synthforge/defects/` | 2 |
| `src/defect_engine/providers/`, `engine.py` | `planner/` or `defects/` (agree with 3, who runs the chain) | 2, 3 |
| `tests/unit/`, `tests/packs/` | `code/test/defects/` | 2 |
| one test per agreement | `code/test/contracts/` | 2 |
| `tests/oracle.py` | dropped; replaced by person 4's validator | 4 |

## Stand-ins to replace

| Stand-in | Replaced by | Owner |
|---|---|---|
| `adapters/schema.py`, `adapters/config.py` | `synthforge.model` | 1 |
| `adapters/rng.py` | `synthforge.rng.stream` | 1 |
| `adapters/rows.py` | generator output (`generate(schema, config, entity)`) | 1 |
| `adapters/rules.py` | `synthforge.rules` `check`, `violate`, `enforce` | 4 |

## Agreements still needed (settle before or at merge)

| Gap | With | Question |
|---|---|---|
| G2 | 4 | `derived_product`, `derived_sum`, `conditional_required` rules in stage 1 |
| G3 | 3, 4 | Basic schema drift: how writers and validator handle drifted records |
| G4 | 1, 4 | Time defects only on entities with `stream` metadata |
| G6 | 1, 3 | What `make_plan` and `inject` receive (counts, key index, parent with children) vs streaming |
| G7 | 3 | Engine assigns final `record_position` |
| G12 | 1 | Config shape for field- and rule-level percentages |
| G13 | 1, 5 | Good-data % field and UI input |
| G18 | 4 | Root-cause handling for duplicate-key copies |
| Shortfalls | 3, 4 | Structure `requested`, `actual`, `reason` in manifest and report |

## Current interface (after phase 7)

```python
plan   = engine.make_plan(schema, config, catalog, rows, profile)          # rows: {entity: [row dict]}
result = engine.inject(schema, config, catalog, rows, plan, pack_id=None)  # input rows are not modified
result.rows      # {entity: [row dict]} after injection, in output order
result.ledger    # [LedgerEntry]; write with ledger.write_ledger(path, result.ledger)
result.report    # record_counts, applied_rules, quality_mix, expected_failures_by_check, shortfalls
```

Also move at merge: `apply.py`, `engine.py`, `fields.py` (check whether person 1 or 4 already has equivalents).
