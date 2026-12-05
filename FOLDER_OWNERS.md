# Folder ownership

Rule: **only edit your own folders.** Changes to someone else's folder go through its owner. This removes merge conflicts.
Plan: [BUILD_PLAN.md](BUILD_PLAN.md).

| Person | Module | Colour in diagrams |
|---|---|---|
| **1** | Schema and data | blue |
| **2** | Defect engine | amber |
| **3** | Output and runner | green |
| **4** | Rules and validator | purple |
| **5** | UX and app | red |

## Source: `code/src/synthforge/`

| Folder | Owner | Contents | Stage |
|---|---|---|---|
| `rng.py` | **1** | Seeding helper, used by everyone | 1 |
| `model/` | **1** | pydantic classes for schema and config (changes go through 1) | 1 |
| `schema_service/` | **1** | Importers (canonical, SQL DDL; later JSON Schema, OpenAPI, CSV dictionary), detection | 1 |
| `generate/` | **1** | Values, field types, country data, distributions, patterns, keys, relationships | 1 |
| `planner/` | **2** | Profiles, quotas, precedence, row selection, shortfalls | 1 |
| `defects/` | **2** | One class per defect, ledger, anomaly and boundary rows | 1 |
| `runner/` | **3** | Chains generate, inject, write; streaming; speed | 1 |
| `writers/` | **3** | CSV, JSON, JSONL, SQL INSERT (later XLSX, XML, Parquet) | 1 |
| `pack/` | **3** | Output pack layout, manifest, hashes, ZIP | 1 |
| `privacy/` | **3** | Upload gate: definitions only | 1 |
| `rules/` | **4** | `compare` first, then the other rule types | 1, then 2 |
| `validate/` | **4** | Readers, checks, reconciler | 1 |
| `report/` | **4** | Quality report, rerun hash check | 1 |
| `api/` | **5** | FastAPI server, jobs | 1 |
| `api/static/` | **5** | Built UI, committed (`dist/` and `build/` are gitignored) | 1 |
| `store/` | **5** | Saved configs, runs on disk, versions | 2 |

## Other folders

| Folder or file | Owner | Contents |
|---|---|---|
| `code/frontend/` | **5** | React source (builds into `api/static/`) |
| `code/requirements.txt`, `Dockerfile`, `pytest.ini`, `.env.example`, `.github/workflows/` | **5** | Packaging and CI |
| `code/test/schema_data/` | **1** | Tests for module 1 |
| `code/test/defects/` | **2** | Tests for module 2 |
| `code/test/output_runner/` | **3** | Tests for module 3 |
| `code/test/rules_validator/` | **4** | Tests for module 4 |
| `code/test/app/` | **5** | API and UI tests |
| `code/test/contracts/` | **each producer** | One small test per agreement in the plan; the producer writes it |
| `code/test/fixtures/` | **5** | Copy of sample packs P01 to P05 (the extracted sample folder is gitignored) |
| `samples/etl/` | **1** | ETL demo schema (SQL DDL) and config |
| `samples/pipeline/` | **2** | Pipeline demo schema and config |
| `samples/api/` | **3** | API demo schema and config |
| `samples/form/` | **4** | Web form demo schema and config |
| `scripts/` | **3** (`bench.py`), **4** (`evaluate.py`) | Benchmark and evaluation scripts |
| `docs/modules/` | **each owner** | One short note per module for the README: what it does, limits |
| `docs/PRIVACY.md`, `docs/PERFORMANCE.md` | **3** | Privacy note, benchmark |
| `docs/EVALUATION.md` | **4** | Evaluation summary |
| `docs/AI_USAGE_LOG.md` | **everyone** | One row per task |
| `README.md`, `artifacts/arch/`, `artifacts/demo/`, deck in `docs/` | **5** | Collects each module's note |

## Shared (agree in the first 45 minutes, then change only by agreement)

| Item | Written by | Used by |
|---|---|---|
| `model/` | 1 | all |
| `rng.py` | 1 | all |
| Row format (`dict`, `_` meta keys) | 1 | 1, 2, 3 |
| Rule functions `check`, `violate`, `enforce` | 4 | 2, 3 |
| Stage functions the runner calls | 1, 2, 3, 4 | 3 |
| Manifest `results` field | 3 writes, 4 fills | 3, 4 |
| REST endpoints | 5 lists | 3, 4 |

## Tree

```
code/
  requirements.txt                    5
  src/synthforge/
    rng.py                            1
    model/                            1
    schema_service/                   1
    generate/                         1
    planner/                          2
    defects/                          2
    runner/                           3
    writers/                          3
    pack/                             3
    privacy/                          3
    rules/                            4
    validate/                         4
    report/                           4
    api/  (api/static/ = built UI)    5
    store/                            5
  frontend/                           5
  test/
    schema_data/ defects/ output_runner/ rules_validator/ app/
    contracts/  fixtures/
samples/  etl/ (1)  pipeline/ (2)  api/ (3)  form/ (4)
scripts/                              3 and 4
docs/  modules/                       each owner
```
