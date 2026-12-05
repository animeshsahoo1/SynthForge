# defect_engine (module 2, isolated build)

Planner, defect types and anomaly ledger for SynthForge, built apart from `code/src/synthforge/` so it does not
interfere with other modules. Merged into `planner/` and `defects/` later (see [MERGE_NOTES.md](MERGE_NOTES.md)).

- Plan: [PLAN.md](PLAN.md)
- Where we are, and what to do next: [HANDOVER.md](HANDOVER.md)
- Per-phase handovers: [handovers/](handovers/)
- Module note draft: [MODULE_NOTE.md](MODULE_NOTE.md)

## Rules for this folder

1. Edit only inside `defect_engine/`.
2. Anything owned by another person is a stand-in in `src/defect_engine/adapters/`, marked `# STAND-IN`.
3. Determinism: randomness only through `adapters/rng.stream(...)`.
4. A phase is finished only when its tests pass and its handover file is written.
5. Generated output goes to `out/` (ignored by git).
6. After each finished phase, commit only `defect_engine/`. Push once the assigned work is complete.

## Folder

```
defect_engine/
  README.md  PLAN.md  HANDOVER.md  MERGE_NOTES.md  .gitignore
  handovers/
    _TEMPLATE.md
    PHASE_0.md ...                  one per finished phase
  src/defect_engine/
    __init__.py
    engine.py                       make_plan, inject                      (phase 7)
    adapters/                       STAND-INS for other modules            (phase 0)
      schema.py config.py rng.py rows.py rules.py packs.py api_rows.py events.py
    catalog/                        catalog.py                             (phase 1)
    planner/                        precedence.py allocate.py              (phase 2)
                                    eligibility.py locks.py select.py      (phase 3)
                                    autotarget.py                          (phase 8)
    defects/
      base.py registry.py                                                  (phase 1)
      value/                        base, simple, parse, limits, valid     (phase 4)
      record/                       duplicates                             (phase 5)
      relationship/                 keys                                   (phase 5)
      rule/                         inconsistent                           (phase 6)
      batch/                        stream, drift                          (phase 10)
    providers/                      api.py (9), pipeline.py (10); dataset mode is engine.py
    ledger/                         entry.py format.py writer.py positions.py
  tests/
    conftest.py  oracle.py          oracles = test-only checkers, not the real validator
    unit/                           one file per module
    packs/                          test_packs.py (P01, P02, P05) test_api.py test_pipeline.py
  scripts/
    run_pack.py                     run the engine on a sample pack
  out/                              generated, ignored
```

## Run

```
cd defect_engine
set SYNTHFORGE_SAMPLE_DIR=C:\Users\hp\Desktop\codeITOn\UC08_SynthForge_Sample_Data\SynthForge_Sample_Data
python -m pytest -q
python scripts/run_pack.py P02              (P01 to P05)
```
