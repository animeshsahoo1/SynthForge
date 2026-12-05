# SynthForge — Configurable Synthetic Test Data Generator

**Team Schema Breakers | Team 38 | UC08 | Wells Fargo CodeITon 2026**

### Generate smarter. Break intentionally. Validate confidently.

SynthForge is a configurable synthetic test-data generation platform that generates realistic, reproducible fictional datasets, introduces controlled defects and independently validates data quality using a verifiable anomaly ledger.

Our core innovation is **synthetic test data with an answer key**.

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

Software developers, QA engineers and data engineers require realistic, diverse and reliable test datasets to validate relational databases, ETL processes, streaming pipelines, APIs and web applications.

Traditional test-data preparation introduces several challenges:

- Time-consuming manual creation of test datasets.
- Difficulty maintaining relational integrity and business constraints.
- Limited coverage of negative-testing and edge-case scenarios.
- Inconsistent and non-reproducible testing outcomes.
- Privacy risks associated with using production customer data.
- Difficulty determining whether validation systems detect all expected defects.
- Lack of traceability between intentionally introduced defects and actual validation findings.

Manually prepared test datasets often miss important edge cases, while production-data copies introduce privacy and security concerns.

SynthForge addresses this gap by automating synthetic test-data generation, controlled defect injection and independent quality validation.

The assigned use case and supporting datasets are available in:

- [USE_CASE.md](./USE_CASE.md)
- [Problem Statement and Supporting Data](./docs/)

## Solution

SynthForge accepts schema definitions and configurable generation scenarios to produce reproducible synthetic test-data packs without requiring real customer records.

Each generated pack is designed to contain:

- Clean synthetic data that follows field constraints, relationships and business rules.
- Configurable invalid records, valid boundary values and anomalies.
- An anomaly ledger identifying intentionally planted defects.
- A manifest containing file metadata, SHA-256 checksums and expected quality metrics.
- An independent quality report comparing detected defects against the anomaly ledger.
- Downloadable datasets and supporting artifacts.

### Supported Generation Modes

The frontend supports four testing environments, mapped to three internal backend execution modes.

| Generation Mode | Backend Mode | Purpose |
|---|---|---|
| Relational ETL | `dataset` | Generate interconnected tables with primary keys, foreign keys, derived totals and relational constraints. |
| Pipeline Events | `pipeline` | Generate event streams with batches, checkpoints, late events, schema drift and distribution anomalies. |
| API Payloads | `api` | Generate valid and invalid request bodies, response contracts and expected validation outcomes. |
| Web Forms | `dataset` | Generate form submissions with conditional fields, invalid inputs and valid boundary cases. |

### Key Features

- Schema import and interactive schema design.
- Interactive Chen-notation Entity Relationship diagrams.
- Expandable entity attributes and relationship cardinalities.
- Configurable generation volumes and deterministic seeds.
- Generation profiles and entity-level quality overrides.
- Mode-aware defect selection.
- Shared defect catalog containing organizer-defined and additional API-specific defects.
- Clean and defective data previews.
- Configurable business rules and relational constraints.
- Anomaly ledger for defect traceability.
- Multi-format output generation.
- Downloadable ZIP test packs.
- Independent validation and quality reporting.
- Responsive frontend with light and dark themes.
- Configurable frontend API integration.

### Additional Backend Capabilities

- **Pre-flight validation:** Checks generation configurations before writing output files and reports potential shortfalls.
- **Clean twin:** Produces a corresponding dataset without injected defects.
- **Constraint coverage:** Reports which schema constraints are exercised by the selected defects.
- **Check scorer:** Evaluates external validation findings against the anomaly ledger using recall, precision and false alarms.
- **Configuration store:** Supports saving, versioning, cloning, comparing, importing, exporting and rerunning configurations.
- **Schema assistant:** Provides rule-based suggestions for missing schema constraints.
- **Evaluation script:** Measures generation quality and reproducibility across sample configurations.

### User Workflow

1. **Start:** Select one of the four generation modes.
2. **Schema:** Import an existing schema or design one from scratch.
3. **Clean Preview:** Inspect valid records and interactive entity relationships.
4. **Scenario:** Configure generation volume, seed, profiles, quality distributions and defect rules.
5. **Defect Preview:** Review selected defects and highlighted anomalous values.
6. **Generate:** Execute the generation scenario and monitor progress.
7. **Results:** Review generated datasets and download the output pack.
8. **Validate:** Compare expected defects against detected findings and inspect the quality report.

### Core Innovation — Closed-Loop Validation

Unlike conventional synthetic data generators, SynthForge produces test data with a verifiable answer key.

Every intentionally planted defect is recorded in an anomaly ledger. An independent validator re-reads the generated output files and compares its findings against the ledger.

The reconciliation process identifies:

- Correctly detected defects.
- Missed defects.
- Unexplained findings.
- Valid boundary cases.
- Flagged anomalies.
- Overall data-quality results.

A successful reconciliation requires zero missed defects and zero unexplained findings.

This approach enables transparent, reproducible and measurable testing.

## Architecture

![SynthForge System Architecture](artifacts/arch/architecture.svg)

SynthForge follows a modular, layered architecture consisting of a React frontend, a FastAPI service layer, a Python-based generation engine and file-based artifact storage. The schema generation module converts user-defined schemas into reproducible synthetic records, while the defect engine introduces controlled anomalies and records them in an anomaly ledger. The output module writes datasets and supporting artifacts into downloadable test packs. An independent validator reads the written files and reconciles detected findings against the ledger to produce a quality report.

Detailed architecture documentation is available in [artifacts/arch/](./artifacts/arch/).

Module documentation is available in [docs/modules/](./docs/modules/).

### System Architecture

```mermaid
flowchart TD
    U["User / Tester"] --> UI

    subgraph M5["Module 5 - Frontend and UI/UX"]
        UI["React + TypeScript"]
        SD["Schema Designer and Interactive ERD"]
        SC["Scenario Builder and Data Preview"]
        RS["Results and Validation Dashboard"]
        UI --> SD --> SC --> RS
    end

    M5 <-->|REST API / JSON| API["FastAPI Service Layer"]

    API --> PG["Privacy Gate and Pre-flight"]

    subgraph M1["Module 1 - Schema and Data Generation"]
        SI["Schema Importers"]
        CM["Canonical Schema Model"]
        DG["Deterministic Data Generator"]
        SI --> CM --> DG
    end

    PG --> SI

    subgraph M2["Module 2 - Defect Engine"]
        DP["Defect Planner"]
        DI["Defect Injector"]
        AL["Anomaly Ledger"]
        DP --> DI --> AL
    end

    API --> DP
    DG -->|Clean records| DI

    subgraph M3["Module 3 - Output and Packaging"]
        RN["Runner"]
        FW["File Writers"]
        MP["Manifest and ZIP Packaging"]
        RN --> FW --> MP
    end

    DI --> RN
    AL --> FW

    MP --> FS[("File-based Artifact Store")]

    subgraph M4["Module 4 - Rules and Validation"]
        BR["Business Rules Engine"]
        VL["Independent Validator"]
        RC["Reconciliation Engine"]
        QR["Quality Report"]
        VL --> RC --> QR
    end

    BR --> DG
    BR --> DI
    FS --> VL
    FS -->|Stored ledger| RC
    QR --> FS
    FS --> API
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| Module 1 — Schema and Data Generation | Schema import, canonical models, field generation, deterministic random streams and relational integrity. |
| Module 2 — Defect Engine | Defect planning, eligibility, controlled injection and anomaly ledger generation. |
| Module 3 — Output and Runner | Execution modes, streaming writers, privacy gate, manifests, checksums and ZIP packaging. |
| Module 4 — Rules and Validator | Business-rule enforcement, independent validation, reconciliation and quality reporting. |
| Module 5 — Frontend and Application | Interactive UI, schema designer, scenario builder, previews, API integration, results and application packaging. |

### Frontend Architecture

The frontend is implemented using React 18, TypeScript, Vite and Tailwind CSS.

Its responsibilities include:

- Guided eight-step workflow.
- Reusable UI components.
- Interactive Chen-notation ER diagrams.
- Schema and scenario configuration.
- Mode-aware defect compatibility.
- Responsive tables and data previews.
- Generation progress visualization.
- Results and quality-report presentation.
- Configurable API adapter.
- Temporary organizer sample-data support for isolated frontend testing.

Fixture mode is explicitly distinguished from live backend output. Fixture previews must not be interpreted as independently generated or validated results.

Frontend documentation is available in [code/frontend/HANDOVER.md](./code/frontend/HANDOVER.md).

### Deployment Architecture

```mermaid
flowchart LR
    DEV["Development Team"] --> GH["GitHub Repository"]
    GH --> CI["GitHub Actions Self-check"]
    CI --> IMG["Docker Image"]

    subgraph CT["Docker Container - Port 8080"]
        FE["React Production Build"]
        BE["FastAPI + Uvicorn"]
        EN["Python Core Engine"]
        FE <-->|REST API| BE
        BE --> EN
    end

    IMG --> CT
    USER["Web Browser"] <-->|HTTP| CT
    EN --> STORE[("Persistent /data Volume")]
    ENV["Environment Configuration"] -.-> CT
```

### Design Principles

- **Modularity:** Clearly separated generation, defect injection, output, validation and presentation layers.
- **Reproducibility:** Deterministic random streams derived from configurable seeds.
- **Privacy:** Fictional records generated from schema definitions.
- **Traceability:** Anomaly ledgers, manifests and checksums.
- **Independent validation:** Validation against written output files rather than generator memory.
- **Portability:** Containerized deployment without an external database.
- **Offline operation:** No external AI or third-party API dependency during core execution.

## How to run

### Prerequisites

- Git
- Docker
- Python 3.12 for local backend development
- Node.js and npm for local frontend development

### 1. Clone the repository

```bash
git clone https://github.com/ewfx/codeiton26-uc08-t38.git
cd codeiton26-uc08-t38
```

### 2. Environment configuration

Refer to `.env.example` for supported environment variables.

Linux/macOS:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Windows Command Prompt:

```cmd
copy .env.example .env
```

No external API keys are required for the core generation workflow.

### 3. Build and run using Docker

Docker is the recommended execution method.

```bash
docker build -t synthforge .
```

```bash
docker run --rm -p 8080:8080 -v synthforge-data:/data synthforge
```

Open the application:

http://localhost:8080

Health-check endpoint:

http://localhost:8080/health

Expected health-check response:

```json
{
  "status": "ok"
}
```

The application uses port 8080 by default. Saved configurations and generated output packs are stored in the `/data` volume.

The Docker image is designed to run as a non-root user. If the mounted storage directory is not writable, the application falls back to temporary storage, which does not persist after the container stops.

### 4. Run offline tests using Docker

```bash
docker run --rm --network=none synthforge python -m pytest -q -p no:cacheprovider
```

### 5. Run the backend locally

Create a virtual environment:

```bash
python -m venv .venv
```

Activate on Linux/macOS:

```bash
source .venv/bin/activate
```

Activate on Windows Command Prompt:

```cmd
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r code/requirements.txt
```

Configure the Python module path.

Linux/macOS:

```bash
export PYTHONPATH=code/src
```

Windows Command Prompt:

```cmd
set PYTHONPATH=code/src
```

Windows PowerShell:

```powershell
$env:PYTHONPATH="code/src"
```

Start the backend:

```bash
python -m synthforge.api
```

### 6. Run the frontend locally

Open a separate terminal from the repository root:

```bash
cd code/frontend
npm ci
npm run dev
```

Open:

http://localhost:5173/#/start

For live API integration and fixture-mode configuration, refer to [Frontend Handover Documentation](./code/frontend/HANDOVER.md).

### 7. Run backend tests

From the repository root, with the Python environment and module path configured:

```bash
python -m pytest -q code/test
```

### 8. Run frontend tests

```bash
cd code/frontend
npx vitest run
npx tsc --noEmit
npm run build
```

### 9. Run pre-flight validation

```bash
python -m synthforge.planner.preflight samples/configs/form_workshop_signup.json
```

### 10. Generate a sample test pack

```bash
python scripts/make_pack.py samples/configs/form_workshop_signup.json --out out
```

Generate the organizer sample packs:

```bash
python scripts/make_pack.py --out out
```

### 11. Run evaluation

```bash
python scripts/evaluate.py
```

The evaluation report is available in [docs/EVALUATION.md](./docs/EVALUATION.md).

### 12. Additional command-line tools

| Command | Purpose |
|---|---|
| `python -m synthforge.report.coverage out/<pack>` | Reports constraint coverage. |
| `python -m synthforge.report.scorer out/<pack> my_findings.csv` | Scores external validation findings against the ledger. |
| `python -m synthforge.store save <config.json>` | Saves generation configurations. |
| `python -m synthforge.assistant <schema.json>` | Suggests missing schema constraints. |

The configuration store additionally supports list, versions, show, clone, diff, export, import and rerun operations.

### 13. Submission self-check

Navigate to:

**GitHub → Actions → Submission self-check → Run workflow**

Alternatively:

```bash
bash .github/scripts/self-check.sh
```

### Demo

The demonstration recording and instructions are available in [artifacts/demo/DEMO.md](./artifacts/demo/DEMO.md).

## Inputs: schemas and configs

### Supported Schema Formats

All supported schema formats are converted into a canonical schema model.

| Format | Description |
|---|---|
| Canonical JSON | Native SynthForge metadata representation. |
| SQL DDL | Table definitions, primary keys, foreign keys and CHECK constraints. |
| JSON Schema | Structured object and field definitions. |
| OpenAPI | API request, response and contract definitions. |
| CSV Data Dictionary | Tabular field definitions and metadata. |

### Generation Configuration

| Configuration Key | Purpose |
|---|---|
| `schema` | Schema definition or schema file. |
| `seed` | Deterministic random seed. |
| `mode` | Dataset, API or pipeline execution mode. |
| `volume` | Record counts per entity or relationship. |
| `distributions` | Uniform, normal, weighted, sequential, skewed and optional-parent distributions. |
| `period_seeding` | Time-based record generation. |
| `quality_mix` | Invalid, anomaly and valid-boundary percentages. |
| `defects` | Defect identifiers, targets, counts, percentages or record positions. |
| `boundary_cases` | Valid edge-case values and constraints. |
| `anomaly_checks` | Outlier and batch anomaly checks. |
| `outputs` | Output formats, file naming and clean twin settings. |
| `api` | API endpoints, cases and batch configuration. |
| `pipeline` | Event batches, timing, lateness and checkpoints. |

### Configuration Precedence

Rule-level configuration takes precedence over entity-level configuration, which takes precedence over dataset-level configuration and generation profiles.

When a requested defect cannot be applied to eligible records, the system reports a shortfall rather than silently ignoring the request.

### Sample Definitions

Sample configurations are available in [samples/configs/](./samples/configs/).

The documented fictional examples include:

- Library loans — Relational ETL.
- Greenhouse sensor readings — Pipeline Events.
- Hotel bookings — API Payloads.
- Workshop registration — Web Forms.

Organizer-provided sample packs are available under [docs/](./docs/).

## Output formats and the pack

SynthForge supports multiple output formats for different testing environments.

| Format | Description |
|---|---|
| CSV | Tabular files per entity. |
| JSON | Structured records with nested objects and arrays. |
| JSONL | Line-delimited records suitable for streaming. |
| XML | Structured entity-level XML documents. |
| SQL INSERT | Database insertion scripts with parent entities first. |
| XLSX | Excel workbook with one sheet per entity. |
| SQLite | Database file and validation-check SQL script. |
| PostgreSQL | Create-and-load SQL script and validation-check script. |

SQLite and PostgreSQL are output targets, not required application databases.

Pipeline mode writes JSONL output.

### Output Pack Structure

```text
<pack>/
├── SYNTHETIC_DATA_NOTICE.md
├── input/
│   ├── schema definitions
│   └── generation configuration
└── output/
    ├── data/
    │   └── <format>/
    ├── clean/
    │   └── data/
    ├── anomaly_ledger.csv
    ├── manifest.json
    ├── quality_report.json
    └── quality_report.md

<pack>.zip
```

The clean twin directory is optional.

### Anomaly Ledger

The anomaly ledger acts as the ground-truth answer key for intentionally introduced defects.

Its documented fields include:

- `ledger_id`
- `pack_id`
- `config_rule_id`
- `case_class`
- `defect_id`
- `entity`
- `record_ref`
- `record_position`
- `field`
- `original_value`
- `injected_value`
- `expected_check`
- `notes`

### Manifest

The manifest records output metadata, file checksums, generation fingerprints, applied rules and expected quality.

SHA-256 checksums support reproducibility and file-integrity verification.

### Quality Report

The quality report presents validation findings, expected defects, detected defects, missed defects, unexplained findings and reconciliation status.

## Field types, rules, defects and anomalies

### Supported Field Types

- Integer
- Decimal
- Boolean
- String
- Text
- Date
- Timestamp
- UUID
- Email
- URL
- Category or enumeration
- Array
- Object

### Supported Constraints

- Required fields.
- Unique values.
- Minimum and maximum values.
- Minimum and maximum lengths.
- Regular-expression patterns.
- Enumerations.
- Default values.
- Primary keys.
- Foreign keys.
- Semantic field types.
- Array and nested-object constraints.

### Business Rules

| Rule | Description |
|---|---|
| `compare` | Compares related field values. |
| `derived_product` | Calculates a field from the product of other values. |
| `derived_sum` | Calculates totals across related records. |
| `conditional_required` | Requires a field based on another field's value. |
| `status_dependent` | Applies constraints according to record status. |
| `min_age` | Enforces a minimum-age rule. |
| `max_duration_minutes` | Enforces a maximum permitted duration. |

### Defect Catalog

The newer shared defect catalog documentation defines 30 defects:

- 22 organizer-defined defects.
- 8 additional API-specific defects.

The catalog is located at:

`code/src/synthforge/defects/data/defect_catalog.json`

Refer to [DEFECT_LIST.md](./DEFECT_LIST.md) for the documented defect list.

The runtime catalog is the authoritative source for defect identifiers, compatibility and targeting. The earlier backend documentation lists a different set of 27 defects; the final integrated catalog determines actual availability.

### Organizer-Defined Defects

| Defect ID | Class |
|---|---|
| `NULL_VALUE` | Bad |
| `BLANK_VALUE` | Bad |
| `MISSING_FIELD` | Bad |
| `INVALID_TYPE` | Bad |
| `MALFORMED_DATE` | Bad |
| `OUT_OF_RANGE` | Bad |
| `EXCESSIVE_LENGTH` | Bad |
| `ILLEGAL_CHARACTERS` | Bad |
| `INVALID_ENUM` | Bad |
| `INCONSISTENT_FIELD_COMBINATION` | Bad |
| `DUPLICATE_RECORD` | Bad |
| `DUPLICATE_KEY` | Bad |
| `BROKEN_FOREIGN_KEY` | Bad |
| `ORPHAN_RECORD` | Bad |
| `VALUE_OUTLIER` | Anomaly |
| `LATE_OR_OUT_OF_ORDER_EVENT` | Bad |
| `MISSING_BATCH` | Bad |
| `SCHEMA_DRIFT` | Bad |
| `TIMESTAMP_GAP` | Anomaly |
| `VOLUME_SPIKE` | Anomaly |
| `DISTRIBUTION_SHIFT` | Anomaly |
| `BOUNDARY_VALUE` | Boundary valid |

### Additional API-Specific Defects

| Defect ID | Class |
|---|---|
| `ARRAY_DUPLICATE_ITEMS` | Bad |
| `UNKNOWN_FIELD` | Bad |
| `MALFORMED_JSON` | Bad |
| `WRONG_CONTENT_TYPE` | Bad |
| `MISSING_REQUIRED_HEADER` | Bad |
| `IDEMPOTENCY_REPLAY` | Bad |
| `BATCH_SIZE_VIOLATION` | Bad |
| `RESPONSE_CONTRACT_BREAK` | Bad |

### Defect Classifications

| Classification | Expected Behavior |
|---|---|
| `bad` | Invalid records that must fail the corresponding validation check. |
| `anomaly` | Valid but unusual records that must be flagged. |
| `boundary_valid` | Valid edge-case records that must pass validation. |

### Dynamic Defect Compatibility

The frontend filters defect options according to:

- Selected generation mode.
- Entity and field type.
- Field constraints.
- Primary and foreign keys.
- Business-rule requirements.
- Whole-record or batch-level targeting.
- Backend catalog eligibility.

API-specific defects are restricted to API mode. Pipeline-specific defects are restricted to applicable pipeline scenarios.

Valid boundary cases are handled through the backend's `boundary_cases` configuration.

## Evaluation

SynthForge uses automated testing and evaluation to assess functionality, reproducibility, validation accuracy and frontend reliability.

### Backend Evaluation Criteria

The evaluation script measures:

- Schema conformance of untouched records.
- Requested versus actual defect counts.
- Expected versus measured data validity.
- Validator recall and precision against the anomaly ledger.
- Referential integrity.
- Output format parsing.
- Agreement between generated output formats.
- Deterministic reproducibility.
- Constraint coverage.

The backend documentation reports approximately 1,400 tests and successful evaluation of four sample configurations.

Organizer-provided sample packs are also included in the documented backend testing process.

Refer to:

- [Evaluation Report](./docs/EVALUATION.md)
- [Performance Report](./docs/PERFORMANCE.md)

### Frontend Testing

The latest reported frontend testing results are:

| Test | Result |
|---|---|
| Unit and component tests | 162/162 passed |
| Test files | 20/20 passed |
| Playwright end-to-end regression steps | 194/194 passed |
| Focused browser checks | 8/8 passed |
| TypeScript compilation | Passed |
| Production build | Passed |
| Four generation modes | Tested |
| Eight additional API defect options | Available in tested API schema |
| Horizontal overflow | None reported in tested workflow |
| Browser console errors | None reported in tested workflow |

These frontend results were obtained using built-in sample data. They establish frontend behavior and regression coverage, not independent verification of live backend generation or defect-detection accuracy.

### Quality Metrics

The independent validation process evaluates:

- True positives.
- Missed defects.
- Unexplained findings.
- Precision.
- Recall.
- Expected and actual quality distributions.

A successful reconciliation requires zero missed defects and zero unexplained findings.

### Reproducibility

The generation engine uses deterministic random streams derived from configurable seeds.

The documented reproducibility target is:

**Same schema + same configuration + same seed = byte-identical output pack.**

### Business Value

SynthForge is designed to:

- Reduce repetitive manual test-data preparation.
- Improve negative-testing coverage.
- Increase confidence in data-validation systems.
- Support reproducible test scenarios.
- Reduce reliance on sensitive production records.
- Provide traceable and auditable testing artifacts.

Operational time savings should be measured against an equivalent manual test-data preparation baseline.

## Assumptions and limitations

- SynthForge accepts schema definitions rather than production customer records.
- Generated values are fictional and do not reproduce the statistical characteristics of a real production dataset.
- The documented defect engine applies one defect per altered row to maintain clear ledger traceability.
- Defect eligibility depends on generation mode, schema structure and field constraints.
- Unsupported or ineligible defect requests may produce reported shortfalls.
- `MISSING_FIELD` cannot be represented directly in fixed-column formats such as CSV or XLSX. JSON or JSONL should be used for missing-field scenarios.
- Pipeline mode writes JSONL output.
- Parquet generation is not implemented in the supplied backend documentation.
- API mode generates payloads and expected responses; it does not invoke a live external API.
- Derived-sum rules require appropriate parent-child volume configuration.
- Cyclic business rules may not be simultaneously satisfiable.
- Statistical outlier checks may flag otherwise clean records when thresholds are overly restrictive.
- Fixture-mode frontend results are not equivalent to live backend generation or validation.
- Final integrated-system testing is required to confirm API compatibility and end-to-end behavior.
- Defect availability must be verified against the final runtime catalog because earlier documentation describes a different catalog revision.

## Tech stack

### Frontend

- React 18
- TypeScript
- Vite
- Tailwind CSS
- React Hook Form
- Zod
- TanStack Table
- Recharts
- Interactive Chen-notation ER diagrams
- 21st.dev-inspired UI components

### Backend

- Python 3.12
- FastAPI
- Uvicorn
- Pydantic v2
- Faker
- SQLGlot
- PyYAML
- OpenPyXL

### Core Processing

- Deterministic random streams.
- Schema import and canonical modeling.
- Synthetic data generation.
- Defect planning and injection.
- Business-rule enforcement.
- Independent validation.
- Reconciliation and reporting.
- SHA-256 hashing.

### Database and Storage

- File-based artifact storage.
- Persistent Docker volume.
- No external application database required.
- SQLite and PostgreSQL supported as output targets.

### Testing

- Pytest
- Pytest-cov
- Vitest
- Playwright
- TypeScript compiler checks
- Browser regression testing

### Development and Deployment

- Docker
- Git
- GitHub
- GitHub Actions
- VS Code

### AI-Assisted Development

- Claude Code
- ChatGPT
- Playwright MCP
- 21st.dev MCP

AI tools were used to assist development, UI refinement, debugging, documentation and testing.

The core generation and validation workflow does not depend on external LLM services at runtime. The schema assistant is rule-based.

Additional technology details are available in [TECH_STACK.md](./TECH_STACK.md).

## Security

SynthForge is designed with privacy-conscious data generation, secure configuration and reproducible output integrity.

### Secrets Management

- Environment-specific configuration is managed through supported environment variables.
- `.env.example` documents configuration variable names.
- `.env` files containing local configuration must not be committed.
- No external AI API keys are required for the core workflow.
- Real credentials and secrets must never be included in generated artifacts or repository files.

### Data Privacy

- SynthForge generates fictional synthetic records.
- Real production customer data is not required.
- The privacy gate accepts schema definitions and rejects inputs identified as unsupported or sensitive.
- Sensitive field definitions are subject to documented privacy restrictions.
- Generated packs include `SYNTHETIC_DATA_NOTICE.md`.
- Fictional email addresses and phone numbers are used according to the documented generation rules.

Refer to [docs/PRIVACY.md](./docs/PRIVACY.md).

### Data Integrity

- SHA-256 checksums support file-integrity verification.
- Deterministic seeds support reproducible generation.
- Anomaly ledgers provide traceability for intentionally introduced defects.
- Independent validation compares actual findings against expected anomalies.
- Manifests preserve generation metadata and expected quality.

### Deployment Security

- The Docker image is designed to run as a non-root user.
- Generated artifacts are stored in a dedicated data directory.
- Core processing does not require external network access.
- Offline-compatible testing is supported.
- The application exposes a health-check endpoint for deployment verification.

### Intentional Defects

Generated datasets and SQL scripts may contain deliberately invalid values or broken constraints.

These outputs are intended for controlled testing environments and should not be loaded into production systems.

## Team

**Team Name:** Schema Breakers

**Team Number:** T38

**Use Case:** UC08 — SynthForge: Configurable Synthetic Data Generator

**Event:** Wells Fargo CodeITon 2026

| Team Member | Module | Responsibility |
|---|---|---
| Animesh Sahoo| Module 1 | Schema importers, canonical models and synthetic data generation. 
| Arpit Madhan | Module 2 | Defect planning, injection and anomaly ledger. 
|Neha Damani | Module 3 | Runner, output writers, privacy gate and packaging. 
| Riju paul  | Module 4 | Business rules, independent validator and quality reporting. 
| L. Mrudani| Module 5 | Frontend development, UI/UX, interactive ER diagrams, defect catalog integration, API adapter and frontend testing. 

Official team information is maintained in [submission.yaml](./submission.yaml).

Module ownership is documented in [FOLDER_OWNERS.md](./FOLDER_OWNERS.md).

---

**SynthForge — Team Schema Breakers**

**Wells Fargo CodeITon 2026 | UC08 | Team 38**

*Generate smarter. Break intentionally. Validate confidently.*

*Synthetic test data with a verifiable answer key.*
