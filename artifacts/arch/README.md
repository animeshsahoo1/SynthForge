# SynthForge architecture

![SynthForge architecture](architecture.svg)

The same flow as a Mermaid diagram (GitHub renders it):

```mermaid
flowchart LR
  IN["Schema + generation config<br/>(definitions only)"] --> GATE["Privacy gate<br/>+ pre-flight / dry run"]
  GATE --> GEN["Generator<br/>values, keys, relationships,<br/>rules, period seeding"]
  GEN -->|clean rows| DEF["Defect engine<br/>planner + 27 defect types<br/>boundary, anomalies"]
  DEF -->|rows + ledger| MODES{"Run mode"}
  MODES -->|dataset| W["Writers<br/>CSV JSON JSONL XML<br/>SQL XLSX SQLite PostgreSQL"]
  MODES -->|api| W
  MODES -->|pipeline| W
  W --> PACK["Pack<br/>ledger, manifest (SHA-256,<br/>fingerprint, expected quality), ZIP"]
  PACK --> VAL["Validator<br/>re-reads every file,<br/>reconciles with the ledger"]
  VAL --> QR["Quality report<br/>PASS = 0 missed, 0 unexplained"]
  QR --> EV["Coverage, check scorer,<br/>evaluation"]
  STORE["Config store<br/>versions, diff, rerun"] -.-> GATE
```

## Components

| Step | Package (`code/src/synthforge/`) | Owner | Does |
|---|---|---|---|
| Import | `schema_service/`, `model/` | 1 | Canonical JSON, SQL DDL, JSON Schema, OpenAPI and CSV dictionary into one pydantic model; config model |
| Gate | `privacy/`, `planner/preflight.py` | 3 | Refuses data uploads and sensitive field names; checks the config and dry-runs the defect plan |
| Generate | `generate/`, `rng.py` | 1 | Clean rows. Each value comes from a seeded stream named by entity, row and field, so order never changes results |
| Inject | `planner/`, `defects/` | 2 | Quotas by precedence (rule > entity > dataset > profile), eligible rows, one defect per row, ledger entry per change, shortfalls reported |
| Run | `runner/` | 3 | Chains the stages for `dataset`, `api` and `pipeline` modes; clean twin |
| Write | `writers/`, `pack/` | 3 | Streams every format; defects written as-is; manifest with hashes, fingerprint, applied rules and expected quality; ZIP |
| Check | `rules/`, `validate/`, `report/` | 4 | Re-reads each format, runs schema, key, reference, rule, outlier and batch checks, reconciles with the ledger, writes the quality report |
| Measure | `report/coverage.py`, `report/scorer.py`, `report/evaluate.py` | 3 / 4 | Constraint coverage, scoring of external checks, end-to-end evaluation |
| Keep | `store/`, `assistant/` | 5 / 3 | Saved config versions (clone, diff, export, import, rerun); rule-based schema suggestions |

## Design choices

- **The validator never trusts the generator.** It reads the written files, not the generator's rows. Every finding
  must match a ledger row and every ledger row a finding, so the answer key is checked on every run.
- **One rules module.** The generator uses it to keep rules and the validator to check them, so they cannot
  disagree. Presence rules run first (`conditional_required`, `status_dependent`), then compares in dependency order,
  then derived values.
- **Reproducible by construction.** Seeded streams per value, sorted output, no wall-clock time in the data. The
  fingerprint is the hash of all file hashes.
- **Shortfalls are reported, never hidden.** A config asking for something the schema cannot hold (say,
  `MISSING_FIELD` in CSV) gets a shortfall, and the evaluation flags requested ≠ actual.
