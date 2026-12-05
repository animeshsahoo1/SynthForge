# SynthForge build plan (team T38, 5 people, modular)

Build window: Sat 5 Dec 4:00 PM to Sun 6 Dec 6:00 AM. Only `main` at 6:00 AM counts.
Read with: [TECH_STACK.md](TECH_STACK.md), [RESEARCH_PAPERS.md](RESEARCH_PAPERS.md),
[Modes_Understanding/](Modes_Understanding/), [test_understanding/](test_understanding/).
**Diagrams:** [BUILD_PLAN_DIAGRAMS.md](BUILD_PLAN_DIAGRAMS.md).

**Pitch:** SynthForge makes test data with an answer key. You plant known problems, and it proves which ones your
checks catch.

---

## 1. Three stages

| Stage | When | What | Source |
|---|---|---|---|
| **1 · Baseline** | 4:00 PM to **12:00 midnight** | The 13 core requirements, FAQ rules, Docker, tests | PDF "Core Requirements" without a good-to-have label |
| **2 · Good-to-have** | 12:00 to 3:00 AM | Requirements 10, 12, 13, 16 | PDF labels these "(good-to-have)" |
| **3 · Optional extras** | Only if ahead, or never | Our own unique features, LLM, speed-ups, extra formats | Our ideas and the problem setter's optional points |
| Ship | 3:00 to 5:45 AM | README, diagram, evaluation, privacy note, deck, video | Submission items 18 to 24 |

**Requirements by stage** (official PDF, `docs/Use case/UC08_SynthForge_Problem_Statement.pdf`):

| # | Requirement | Stage |
|---|---|---|
| 1 | Schema designer | 1 |
| 2 | Import at least 2 schema formats | 1 (canonical JSON + SQL DDL) |
| 3 | All field types | 1 |
| 4 | Keys and relationships, referential integrity | 1 |
| 5 | Volume, seed, date range, patterns, distributions | 1 |
| 6 | 9 profiles | 1 |
| 7 | Good / bad / anomaly % at dataset, entity, field, rule level | 1 |
| 8 | 17 defect types | 1 |
| 9 | Targeting and anomaly ledger | 1 |
| 10 | Cross-field and derived rules | **2** (good-to-have) |
| 11 | At least 4 formats | 1 (CSV, JSON, JSONL, SQL INSERT) |
| 12 | API mode | **2** (good-to-have) |
| 13 | Pipeline mode | **2** (good-to-have) |
| 14 | Manifest | 1 |
| 15 | Post-generation checks | 1 |
| 16 | Configuration management | **2** (good-to-have) |
| 17 | Fictional definitions only, block production data | 1 |

**Two things to know:**
- The markdown copy (`docs/Data and FAQs/Problem_Statement.md`) drops the good-to-have labels, and FAQ Q37 says
  "the problem statement wins". We follow the PDF, but stage 2 still matters: the demo needs **four** use cases
  (ETL, pipeline, API, web form), and pipeline and API need requirements 12 and 13.
- Requirement 8 (core) includes "inconsistent field combinations", which needs at least one rule. So the baseline has
  one simple rule type (`compare`, for example end after start). The other rule types are stage 2.

---

## 2. Five modules

Each person owns one module, works in their own folders, and tests alone against the organisers' sample packs
(P01 to P05). The organisers already fixed the formats between modules: canonical schema, config, defect ids, ledger
columns, check names, output layout.

```
 1: read schema + make valid rows ──▶ 2: break rows + ledger ──▶ 3: write files + manifest
    ──▶ 4: validate the files ──▶ 5: show it all          (3's runner drives the chain)
```

| Person | Module | Main mark |
|---|---|---|
| **1** | **Schema and data**: importers, generator | Correctness 20% |
| **2** | **Defect engine**: planner, defects, ledger | Injection 20% |
| **3** | **Output and runner**: runner, writers, manifest, privacy | Privacy 5%, breadth |
| **4** | **Rules and validator**: rules, checks, reconciliation, report | Reproducibility 10% |
| **5** | **UX and app**: UI, API server, Docker, CI | UX 10%, technical 15%, demo 5% |

---

## 3. Agree in the first 45 minutes

The only places where two people must talk.

| # | Agreement | Between |
|---|---|---|
| 1 | `model/`: pydantic classes mirroring the organisers' canonical schema and config | 1 writes, all read |
| 2 | Row format: a `dict` per row; meta keys start with `_` (`_row_id`, `_position`, `_case_id`, `_batch`); missing field = key absent | 1, 2, 3 |
| 3 | `rng.py`: `stream(seed, *parts) -> random.Random` from SHA-256 | 1 writes, all use |
| 4 | Rule functions: `check`, `violate`, `enforce` | 4 writes, 2 and 3 use |
| 5 | Stage functions the runner calls: `generate(schema, config, entity)` (1), `make_plan` and `inject` (2), `write` (3) | 3 with 1, 2, 4 |
| 6 | Manifest `results`: 3 writes `null`, 4's validate step fills it | 3, 4 |
| 7 | REST endpoints: 5 lists them; 3 provides `generate(...)`, 4 provides `validate(out_dir)` | 5, 3, 4 |

---

## 4. Stage 1 · Baseline (done by 12:00 midnight)

### 1 · Schema and data
| Part | Done when |
|---|---|
| `model/` and `rng.py` (first 45 min) | Sample schemas and configs load |
| Canonical JSON importer | All 5 sample canonical schemas import |
| SQL DDL importer (sqlglot): types, NOT NULL, UNIQUE, PK incl. composite, FK, DEFAULT, CHECK, lengths, scale | `retail_orders.sql` imports equal to its canonical file |
| All field types (req 3): integer, decimal (`Decimal`, scale), boolean, string, date, timestamp, UUID (seeded), fictional email/URL, category, free text, array, nested object | Property tests: field limits always hold |
| Country codes for every country (ISO 3166-1 list) | Any code generates; an enum narrows it |
| Volume, seed, date range, patterns (`rstr`), distributions: uniform, normal, weighted, sequential, skewed (req 5) | Sanity tests |
| Keys and relationships (req 4): PK, FK, 1:1, 1:N, optional parent, from the parent's row index | Valid rows on all sample schemas: no broken links |
| Text seeds (`"2026-11"`) | Same text, same numbers |

### 2 · Defect engine
| Part | Done when |
|---|---|
| 9 profiles as presets (req 6) | Each profile plans |
| Planner (req 7): precedence rule > field > entity > dataset > profile; counts, %, positions first; `round_half_up`; weights share the rest | Equals P02's `defect_allocation` |
| The 17 defect types (req 8): null, blank, duplicates, invalid type, malformed date, out of range, excessive length, illegal characters, invalid enum, duplicate key, broken FK, orphan, inconsistent field combination (via 4's `compare`), and timestamp gap, late/out-of-order, volume spike, distribution shift on any entity with a timestamp | Each defect alone is caught by its expected check |
| Targeting (req 9): by field, entity, count, %, rule, record position; one defect per row; shortfall noted | P02 targets reproduced |
| Anomaly and boundary classes (FAQ Q17): VALUE_OUTLIER, BOUNDARY_VALUE | Outliers flagged, boundaries pass |
| Ledger with the organisers' columns; original and injected value | Every changed row listed |

### 3 · Output and runner
| Part | Done when |
|---|---|
| Runner: generate, inject, write; streams to disk (no full dataset in memory) | Works on stand-ins first, then real modules |
| 4 formats (req 11): CSV (dotted columns, `\|` arrays), JSON, JSONL, SQL INSERT (parents first); `\n` and UTF-8 | P01's data written by us matches P01's files in structure |
| Output pack in the sample layout (`data/<format>/<entity>.<ext>`, ledger, `expected_results.json`) | Same file list and columns as P02 |
| Manifest (req 14): schema version, seed, counts, applied rules, file list with SHA-256, expected quality | Two runs give the same hashes |
| Privacy gate (req 17): definitions only; reject `INSERT/COPY/VALUES` and data-shaped JSON/CSV; size limit; reason shown | One test per rejection |
| ZIP download | Fixed dates, sorted entries |
| Speed check | 100k rows to CSV in < 30 s, single process |

### 4 · Rules and validator
| Part | Done when |
|---|---|
| `compare` rule with `check`, `violate`, `enforce` (first, by ~6 PM) | 2 can inject inconsistent field combinations |
| Validator (req 15) re-reads the written files: counts, required, type, enum, pattern, length, range, array_size, unique, primary key, duplicate, referential integrity, `rule:Rxx`, outlier, time-window checks; root cause only | P01: 0 findings; P02: every ledger row found |
| Reconciler: findings vs ledger both ways; validity rate (anomaly and boundary count as valid) | P02: PASS, 0 missed, 0 unexplained |
| Quality report (JSON + Markdown); fills manifest `results` | Same numbers as P02's report |
| Rerun check: compare two runs' hashes | Same config twice: all match |

### 5 · UX and app
| Part | Done when |
|---|---|
| Repo, Docker (`python:3.12-slim`, non-root, `EXPOSE 8080`), `/` and `/health`, pytest + pytest-cov in the image, CI | Self-check green in the first 45 min |
| Copy P01 to P05 into `code/test/fixtures/` | Everyone can test |
| API server: import, plan, preview, generate, validate (separate), download, rerun; background job | Works on mocks, then real modules |
| Wizard: Import → Schema designer (req 1) → Scenario (profile, quality mix, defects, formats, volume, seed) → Preview good and bad rows → Generate → Results | Clickable end to end |
| Results page: requested vs generated, defects by type, integrity, rerun with same seed shows identical hashes | Built on P02's `quality_report.json` first |

### Baseline demo schemas (our own, fictional)
- 1 writes the **ETL** schema (SQL DDL: 1:1, 1:N, optional parent).
- 4 writes the **web form** schema (canonical JSON, boundary cases).

### Stage 1 timeline
| Time | What |
|---|---|
| 4:00 to 4:45 PM | Agree (section 3); 1 writes `model/` and `rng.py`; 5 sets up repo, Docker, fixtures |
| 4:45 to 10:30 PM | Build alone against fixtures |
| ~6:00 PM | 4 delivers `compare`; 2 swaps its stand-in |
| 10:30 PM to 12:00 | Connect, led by 3: 1 → runner, 2 → runner, writers → pack, pack → 4's validator, everything → 5's UI |
| **12:00** | **Baseline done**: ETL and web-form demos work in the browser; self-check green; tag `baseline` |

---

## 5. Stage 2 · Good-to-have (12:00 to 3:00 AM)

Each person adds their layer. Connect at 2:30 AM.

| Requirement | 1 (data) | 2 (defects) | 3 (output) | 4 (rules, checks) | 5 (UX) |
|---|---|---|---|---|---|
| **10** Cross-field and derived rules | | Inject for each new rule | | `derived_product`, `derived_sum`, `conditional_required`, `max_duration_minutes`, `min_age`, `status_dependent` | Rules panel in designer |
| **12** API mode | Request and response bodies | Case ids, one defect per invalid case, batch items, contract cases | `requests.jsonl`, `responses.jsonl`, batch files, `expected_validation_outcomes.csv` | Expected status, contract checks | Case table |
| **13** Pipeline mode | Event rows, v1 and v2 schemas | Batches, ingest times, checkpoint ids; missing batch, late, duplicates, spike, gap, drift | Partitions, `_checkpoints.jsonl` | Stream checks (late arrival, checkpoint continuity, schema conformance…) | Batch view |
| **16** Config management | | | | | Save, version, clone, upload/download, rerun |

**Demo schemas:** 2 writes **pipeline**, 3 writes **API** (both canonical JSON). After stage 2, all four demos work.
**Done when:** P03 and P04 reproduced (counts match their `expected_results.json`), 0 missed, 0 unexplained.

---

## 6. Stage 3 · Optional extras (later, only if ahead)

Not needed to meet the brief. Pick from here after stage 2 is green, or after the deadline in the README's "next
steps". Listed by module so each person can grab their own.

| Module | Extras |
|---|---|
| 1 | JSON Schema, OpenAPI, CSV dictionary importers; format auto-detection and import report; period seeding (November alone equals November in a full-year run) |
| 2 | Clean twin; pre-flight with reasons; "counts that show the maths"; ~10 extra defect types (FAQ Q24) |
| 3 | XLSX, XML (done); **Parquet: skipped on purpose (decision 6 Dec), 4+ other formats are enough for req 11**; parallel runner (process pool); benchmark + `docs/PERFORMANCE.md`; output as real tables (SQLite with PK/FK, PostgreSQL script); SQL check pack; privacy content scans |
| 4 | Constraint coverage; check scorer ("test your tests"); evaluation script |
| 5 | Relationship diagram (graph); explained red cells; config diff; copy as curl |
| Anyone | Schema assistant: rule-based suggestions, then optional LLM (off by default, mocked in tests, never in the generation path) |

**Decision (6 Dec): no Parquet writer.** Requirement 11 needs 4 formats and we write csv, json, jsonl, xml, sql_insert, xlsx, sqlite and postgres. A config that asks for `parquet` is skipped and listed under `skipped_formats` in the manifest. The validator can still read Parquet (the organisers' P01), which needs `pyarrow`.

---

## 7. Ship (3:00 to 5:45 AM)

| Item | Owner |
|---|---|
| Own Dockerfile builds from a fresh clone; `/` and `/health` answer on `0.0.0.0:8080` | 5 |
| Tests pass offline inside the image; coverage ≥ 75% reported | All, 5 checks |
| Built UI committed in `code/src/synthforge/api/static/` (`.gitignore` ignores `dist/` and `build/`) | 5 |
| README: setup, schema inputs, formats, field types, rules, anomalies, assumptions, limitations, dependencies and licenses; template checklists deleted | 5 collects, each module writes its part |
| Architecture diagram naming UI, schema service, rules engine, generator, anomaly injector, writers, validator, artifact store | 5 |
| 4 sample configs in `samples/configs/` | 1 (ETL), 2 (pipeline), 3 (API), 4 (form) |
| Evaluation summary `docs/EVALUATION.md` | 4 |
| Privacy note `docs/PRIVACY.md` | 3 |
| Deck `docs/CodeItOn_LT_Demo_UC08_Team38_2026.pptx` with AI metrics slide and screenshots | 5 |
| Backup video (~3 min, unlisted YouTube or Loom) linked in `artifacts/demo/DEMO.md` | 5 |
| Placeholder READMEs deleted; `.env.example` complete; no secrets; `submission.yaml` untouched | 5 |
| Final push | 5:45 AM |

---

## 8. Problem setter's points, by stage

| # | What was said | Stage | Module |
|---|---|---|---|
| 1 | Country codes generatable for all | 1 | 1 |
| 2 | Referential integrity | 1 | 1, 4 |
| 3 | 100k+ rows in < 30 s | 1 (single process); 3 (parallel, if needed) | 3 |
| 4 | Performance evaluation (optional) | 3 | 3 |
| 5 | Same config + seed = same output | 1 | All; 4 proves it |
| 6 | November as seed | 1 (text seeds); 3 (period seeding) | 1 |
| 7 | Mentor uses their own validator on our output | 1 (sample layout and conventions) | 3 |
| 8 | Output first, validation on top | 1 (separate generate and validate) | 3, 4 |
| 9 | Output into real tables | 3 | 3 |
| 10 | Expert help for schemas (LLM) | 3 | Anyone |
| 11 | Test and code coverage | 1 | 5, all |

**Ask the mentor:** does "country code" include phone codes? Is 100k rows per table or in total? Does their
validator read our ledger and `expected_results.json`, or only the data files?

---

## 9. Ways of working

- **Own your folders**; `model/` changes go through person 1.
- **Done means:** code + tests in `code/test/<module>/` + merged with tests green.
- **Tests run offline** in Docker and write only to `tmp_path`.
- **Determinism:** only `rng.py`; never `hash()`, `uuid4()`, unseeded `random`, wall-clock time or set order in output.
- **No `eval`/`exec`** on uploads; `yaml.safe_load` only.
- **AI usage log:** a row per task in `docs/AI_USAGE_LOG.md`; usage screenshots at 9 PM, midnight, 3 AM and the end.
- **Branches:** one per task, small PRs, person 5 merges, never force-push `main`.

---

## 10. Risks

| Risk | What we do |
|---|---|
| Baseline not connected by midnight | Formats fixed by the organisers; contract tests from the start; connecting starts at 10:30 PM, not later |
| Stage 2 slips, so only 2 of 4 demos | Stage 2 starts at midnight sharp; API and pipeline reuse the baseline engine; demo whatever reconciles |
| `docker build` has no internet in the final run | Ask the organisers at the start; if offline, vendor wheels |
| 100k rows over 30 s | Measure at 10:30 PM; parallel runner from stage 3 if needed |
| Mentor's validator reads our output differently | Match the sample layout and conventions exactly |
| Push after 6:00 AM | Final push 5:45 AM |
