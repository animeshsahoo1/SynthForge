# SynthForge — Configurable Synthetic Test Data Generator

**Team Schema Breakers | Team 38 | UC08 | Wells Fargo CodeITon 2026**

### Generate smarter. Break intentionally. Validate confidently.

SynthForge is a configurable synthetic test-data generation platform that generates realistic, reproducible fictional datasets, introduces controlled defects and independently validates data quality using a verifiable anomaly ledger.

Our core innovation is **synthetic test data with an answer key**.

## Table of Contents

- [Problem](#problem)
- [Solution](#solution)
- [Deliver: where the data goes](#deliver-where-the-data-goes)
- [Screenshots](#screenshots)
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

- Schema import (canonical JSON, SQL DDL) and an interactive schema designer.
- Interactive Chen-notation Entity Relationship diagrams with expandable attributes and cardinalities.
- Configurable volumes, deterministic seeds, value distributions and date windows.
- Generation profiles plus per-entity quality overrides, with a live budget that shows exactly how many deliberate rows each table gets.
- Mode-aware defect rules, and a searchable defect catalog drawer to browse the shared catalog and add any defect that fits the schema.
- Clean and defective data previews; defect previews show every row ("All rows") or only the planted ones.
- Configurable business rules and relational constraints.
- Anomaly ledger (the answer key) for defect traceability.
- Multi-format output and downloadable ZIP test packs with a SHA-256 manifest.
- Independent validation with precision, recall, a planted-coverage figure and per-entity reconciliation.
- **Step 9, Deliver:** load tables into PostgreSQL or SQLite, drop pipeline batches into a folder or S3 bucket, replay them to Kafka, or replay API requests against your own API and see which bad requests it accepts.
- Saved, versioned configurations and reproducible reruns with checksum comparison.
- Responsive, accessible frontend with light and dark themes.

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
7. **Results:** Review generated datasets, the answer-key ledger and the manifest, and download files or the whole pack.
8. **Validate:** Compare expected defects against detected findings and inspect the quality report.
9. **Deliver (optional):** Send the run where it is used: a database, a landing zone, a Kafka topic or your API. See [Deliver: where the data goes](#deliver-where-the-data-goes).

Back-edges let you fix earlier choices without losing work: Clean Preview → Schema, Defect Preview → Scenario and Validate → Scenario.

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

## Deliver: where the data goes

A test pack is only useful once it reaches the system under test. Step 9 sends a finished run to the place its user would actually use it, and the options depend on the mode, because each mode serves a different tester:

| Mode | Who uses it | Destinations |
|---|---|---|
| Relational ETL | Data engineers testing ETL jobs and data-quality checks | **PostgreSQL** (new schema per load) or a new **SQLite** file |
| Web Forms | QA testing form validation and its backing store | **PostgreSQL** or **SQLite**, as above |
| Pipeline Events | Engineers testing ingestion pipelines | **Landing zone** (server folder or S3 / S3-compatible bucket) or **Kafka replay** |
| API Payloads | QA engineers testing an API | **Replay** every request against your API and report what it got wrong |

Every destination is new or separate, so nothing that already exists is overwritten, and passwords, keys and header values are used for that one request only: never stored, logged or returned.

### Databases (Relational ETL, Web Forms)

- **PostgreSQL**: connect with fields (host, port, database, user, password, SSL mode) or a connection URL, and press *Test connection* first. Each load goes into a brand-new schema, `synthforge_<run id>` (then `_2`, `_3` …), in one transaction, so a failure leaves nothing behind.
- **SQLite**: a new database file on the server machine; an existing file is never overwritten.
- The tables, keys and constraints are the same as the downloadable PostgreSQL script. Planted rows that the database itself enforces (duplicate keys, missing required values, over-long text, impossible dates) are refused one by one and kept with the database's reason in `_synthforge_rejected_rows`. Foreign keys are added `NOT VALID`, so orphan rows stay in the tables for your checks to find.
- Connect any SQL client (for example Beekeeper Studio or DBeaver) and run `SET search_path TO synthforge_<run id>;`.

### Pipeline events

- **Landing zone**: the hourly batches are copied in their `ingest_date=…/hour=…/part-00000.jsonl` layout, with `_checkpoints.jsonl`, into `<folder>/<run id>/` or `s3://<bucket>/<prefix>/<run id>/`. S3 works with AWS or any S3-compatible store (set the endpoint, for example MinIO). Leave the keys empty to use the server's own AWS credentials.
- **Kafka replay**: batches are published in time order with an optional delay between them (2000 ms plays one hour every 2 seconds). Each message is one event exactly as written, keyed by its id, with headers `synthforge-run`, `ingest-date`, `hour` and `checkpoint-id`. Checkpoint records follow each batch on a separate topic, keyed by stream so they stay in order. SASL (PLAIN, SCRAM) and SSL are supported.
- The planted pipeline problems arrive as they would in production: the missing hour is never sent, duplicates are sent twice, late events come in a later batch, and the volume spike is visible in the per-hour chart.

### API payloads

- Enter your API's base URL and any headers it needs (for example `Authorization`). Every generated request, including the two batch requests, is sent exactly as generated, deliberately malformed JSON included. Redirects are not followed.
- The report compares the status your API returned with the expected status from the answer key (`expected_validation_outcomes.csv`) for every case: **pass**, **bad request accepted**, **good request refused**, **server error**, **different status** or **no answer**, with the planted problem for each case and what your API answered.

### Endpoints

| Method and path | Purpose |
|---|---|
| `POST /api/db/test` | Check a PostgreSQL connection or SQLite path |
| `POST /api/runs/{id}/load` | Load a finished run into PostgreSQL or SQLite |
| `POST /api/deliver/test` | Check a folder, bucket, Kafka cluster or API |
| `POST /api/runs/{id}/deliver` | Start a delivery (folder, S3, Kafka, HTTP replay); returns `deliveryId` |
| `GET /api/deliveries/{id}` | Progress and result of a delivery |
| `POST /api/deliveries/{id}/cancel` | Stop a running delivery |

Implementation: [`dbload.py`](./code/src/synthforge/api/dbload.py) and [`deliver.py`](./code/src/synthforge/api/deliver.py). Local services to try them against: [Optional local targets for step 9](#7-optional-local-targets-for-step-9-deliver).

## Screenshots

A full Relational ETL walkthrough is recorded in [showcase/synthforge-etl-walkthrough.mp4](./showcase/synthforge-etl-walkthrough.mp4).

| | |
|---|---|
| ![Start: choose a mode](./showcase/01-start-choose-mode.png) **1 Start:** choose the kind of test data. | ![Schema designer](./showcase/02-schema-designer.png) **2 Schema:** import or design the schema. |
| ![New relationship](./showcase/03-schema-new-relationship.png) Adding a relationship. | ![New rule](./showcase/04-schema-new-rule.png) Adding a business rule. |
| ![Clean preview](./showcase/05-clean-preview.png) **3 Clean Preview:** valid sample records. | ![ER diagram](./showcase/06-clean-er-diagram.png) Interactive Chen-notation ER diagram. |
| ![Scenario](./showcase/07-scenario.png) **4 Scenario:** profile, volumes, distributions, defect rules, budget. | ![Defect preview](./showcase/08-defect-preview.png) **5 Defect Preview:** planted defects marked where they land. |
| ![Generate](./showcase/09-generate-running.png) **6 Generate:** live progress by stage. | ![Results](./showcase/10-results.png) **7 Results:** data, answer key, downloads. |
| ![Validate](./showcase/11-validate.png) **8 Validate:** verdict, planted coverage, precision and recall. | ![Deliver to PostgreSQL](./showcase/12-deliver-postgres.png) **9 Deliver:** connect to PostgreSQL. |
| ![Loaded into SQLite](./showcase/13-deliver-sqlite-loaded.png) Loaded: rows per table and the rows the database refused. | |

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

    API --> DLV["Delivery (step 9)"]
    FS -->|Run files| DLV
    DLV --> EXT[("User systems: PostgreSQL / SQLite, folder / S3, Kafka, the user's API")]
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| Module 1 — Schema and Data Generation | Schema import, canonical models, field generation, deterministic random streams and relational integrity. |
| Module 2 — Defect Engine | Defect planning, eligibility, controlled injection and anomaly ledger generation. |
| Module 3 — Output and Runner | Execution modes, streaming writers, privacy gate, manifests, checksums and ZIP packaging. |
| Module 4 — Rules and Validator | Business-rule enforcement, independent validation, reconciliation and quality reporting. |
| Module 5 — Frontend and Application | Interactive UI, schema designer, scenario builder, previews, API integration, results and application packaging. |
| Service layer (`code/src/synthforge/api/`) | FastAPI endpoints, background runs with progress and cancel, previews, results, saved configurations, and step 9 delivery (`dbload.py`, `deliver.py`). |

### Frontend Architecture

The frontend is implemented using React 18, TypeScript, Vite 8, Tailwind CSS 4 and TanStack Query.

Its responsibilities include:

- Guided nine-step workflow with a persistent journey timeline, step gating that says what is missing, and back-edges that keep your work.
- Interactive Chen-notation ER diagrams.
- Schema and scenario configuration: profiles, per-entity overrides, distributions, defect rules and a searchable defect catalog drawer.
- Mode-aware defect compatibility.
- Responsive tables and data previews with highlighted planted values.
- Generation progress, results, quality-report and reconciliation presentation.
- Step 9 delivery panels per mode, with live progress and cancel.
- A single API adapter (`src/lib/api/`) that talks to the backend; a fixture adapter with the organizer sample packs is kept for offline unit tests.

**Layout and design.** A dark journey rail on the left (the nine steps as a vertical timeline, the mode and the controls) becomes a top bar on narrow screens. Each step has a compact header and a sticky Back / Continue bar. Light and dark themes; one violet accent marks where you are, and the four record-class colours (valid ●, bad ▲, anomaly ◆, boundary ■) are used only for meaning, always with a glyph. Long lists show their first rows and scroll (defect rules, distributions, downloads). Fonts (Instrument Serif, Geist, Geist Mono) are bundled, so the UI makes no network calls except to `/api`.

**Data mode.** `npm run dev` runs in live mode against the backend (set in `code/frontend/.env.development`). Fixture mode (`VITE_API_MODE=fixture`) uses bundled organizer samples, is labelled on every screen, and must not be read as generated or validated output.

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

`npm run dev` runs in **live mode**: it calls the backend through a proxy from `/api` to `http://localhost:8080`, so start the backend (step 5) first; without it, screens show "Cannot reach the server". To work on the UI without a backend, use the bundled organizer samples instead:

```bash
VITE_API_MODE=fixture npm run dev
```

The backend serves its own built copy of the UI at http://localhost:8080 (from `code/src/synthforge/api/static/`). After changing the UI, rebuild that copy in live mode:

```bash
cd code/frontend
VITE_API_MODE=live npx vite build --outDir ../src/synthforge/api/static --emptyOutDir
```

More detail: [Frontend README](./code/frontend/README.md) and [Frontend Handover Documentation](./code/frontend/HANDOVER.md).

### 7. Optional: local targets for step 9 (Deliver)

Step 9 needs something to deliver to. These containers listen on `127.0.0.1` only and use uncommon host ports, so they do not clash with services you already run; change the left-hand port if it is taken. Pick your own passwords.

PostgreSQL (Relational ETL and Web Forms):

```bash
docker run -d --name synthforge-postgres --restart unless-stopped \
  -e POSTGRES_USER=synthforge -e POSTGRES_PASSWORD=<choose-a-password> -e POSTGRES_DB=synthforge \
  -p 127.0.0.1:55433:5432 -v synthforge-pgdata:/var/lib/postgresql/data postgres:16-alpine
```

In step 9 (or Beekeeper Studio, DBeaver, psql): host `localhost`, port `55433`, database `synthforge`, user `synthforge`, or the URL `postgresql://synthforge:<password>@localhost:55433/synthforge`.

Kafka (Pipeline Events):

```bash
docker run -d --rm --name synthforge-kafka -p 127.0.0.1:59092:9092 \
  -e KAFKA_NODE_ID=1 -e KAFKA_PROCESS_ROLES=broker,controller \
  -e KAFKA_LISTENERS=PLAINTEXT://:9092,CONTROLLER://:9093 \
  -e KAFKA_ADVERTISED_LISTENERS=PLAINTEXT://localhost:59092 \
  -e KAFKA_CONTROLLER_LISTENER_NAMES=CONTROLLER \
  -e KAFKA_LISTENER_SECURITY_PROTOCOL_MAP=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT \
  -e KAFKA_CONTROLLER_QUORUM_VOTERS=1@localhost:9093 -e KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR=1 \
  apache/kafka-native:3.9.0
```

In step 9: bootstrap servers `127.0.0.1:59092`. The advertised listener must match the host port, or clients cannot reconnect after the first request.

S3-compatible bucket (Pipeline Events):

```bash
docker run -d --rm --name synthforge-minio -p 127.0.0.1:59000:9000 \
  -e MINIO_ROOT_USER=synthforge -e MINIO_ROOT_PASSWORD=<choose-a-password> minio/minio server /data
```

Create a bucket (for example with the MinIO console or `aws s3 mb`), then in step 9: endpoint `http://127.0.0.1:59000`, region `us-east-1`, and the user and password above as access and secret key.

API Payloads: point the replay at your API's base URL, for example `http://localhost:8000`.

Stop a container with `docker stop <name>`; `docker rm -f synthforge-postgres && docker volume rm synthforge-pgdata` removes the database and its data.

### 8. Run backend tests

From the repository root, with the Python environment and module path configured:

```bash
python -m pytest -q code/test
```

### 9. Run frontend tests

```bash
cd code/frontend
npx vitest run
npx tsc --noEmit
npm run build
```

### 10. Run pre-flight validation

```bash
python -m synthforge.planner.preflight samples/configs/form_workshop_signup.json
```

### 11. Generate a sample test pack

```bash
python scripts/make_pack.py samples/configs/form_workshop_signup.json --out out
```

Generate the organizer sample packs:

```bash
python scripts/make_pack.py --out out
```

### 12. Run evaluation

```bash
python scripts/evaluate.py
```

The evaluation report is available in [docs/EVALUATION.md](./docs/EVALUATION.md).

### 13. Additional command-line tools

| Command | Purpose |
|---|---|
| `python -m synthforge.report.coverage out/<pack>` | Reports constraint coverage. |
| `python -m synthforge.report.scorer out/<pack> my_findings.csv` | Scores external validation findings against the ledger. |
| `python -m synthforge.store save <config.json>` | Saves generation configurations. |
| `python -m synthforge.assistant <schema.json>` | Suggests missing schema constraints. |

The configuration store additionally supports list, versions, show, clone, diff, export, import and rerun operations.

### 14. Submission self-check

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

### ETL benchmarks

Measured end to end through the web API, the way the app runs it: every figure includes generating the rows, planting the defects, writing every output format, validating and reconciling against the anomaly ledger.

| Metric | Result |
|---|---|
| Rows per run (large ETL sample, 6 related tables) | **82,766** |
| Throughput, generated and validated | **~1,500 rows/s** (median of 3 runs; range 1,258–1,742) |
| Defect recall | **100%**: 8,512 planted defects, 0 missed (same in all 3 runs) |
| Precision | **99.5%**: 45 unexplained findings out of 8,557 |
| Defect preview latency, p50 | **78 ms** (median of 3 runs; range 64–176 ms) |
| Small ETL sample (581 rows), start to finished report | 0.4–1.0 s |

The 45 unexplained findings are why the large run's own report says **FAIL**: SynthForge only passes a run with zero missed defects *and* zero unexplained findings. The small sample passes with 100% recall and 100% precision.

**How they were measured.** [`scripts/bench_etl_api.py`](./scripts/bench_etl_api.py) talks to a running backend over HTTP:

1. Loads the ETL sample schema and scenario from `/api/samples/etl/...` (small, and `size=big` for the large one).
2. **Preview latency:** one warm-up call, then 15 timed calls to `POST /api/preview/defects`; reports the median (p50) and p95.
3. **Throughput:** starts a run with `POST /api/runs`, polls `/api/runs/{id}/status` every 50 ms until it ends, and divides the row count by the backend's own elapsed time for the run.
4. **Recall and precision:** reads the run's report summary from `/api/runs/{id}/report`. Recall = (planted − missed) / planted. Precision = caught / (caught + unexplained findings).

```bash
PYTHONPATH=code/src python -m synthforge.api      # terminal 1: backend on :8080
python scripts/bench_etl_api.py                     # terminal 2: small and big ETL samples
python scripts/bench_etl_api.py --sizes big --json results.json
```

Machine: Windows 11 laptop, Intel Core Ultra 9 275HX, 32 GB RAM, Python 3.12.10, one backend process, no tuning, measured 15 December 2026. Other programs were running, which is why the three runs vary; expect different absolute numbers on other hardware. [`scripts/bench.py`](./scripts/bench.py) is the separate generator-only benchmark behind the [Performance Report](./docs/PERFORMANCE.md).

### Frontend Testing

Last full frontend test run (15 December 2026, after the UI redesign and before step 9 was added):

| Test | Result |
|---|---|
| Unit and component tests (Vitest, 27 files) | 251/251 passed |
| Real-browser regression (`npm run e2e`, all four modes, 360 / 768 / 1440 px, theme) | 94/94 steps passed |
| Focused browser checks (`npm run e2e:focused`) | 8/8 passed |
| TypeScript compilation and production build | Passed |
| Browser console errors and page-level horizontal overflow | None |

These suites use the built-in sample data, so they establish UI behaviour, not live generation or detection accuracy. Step 9 changed the journey from eight to nine steps; the three assertions that counted steps were updated, but the suites have not been re-run since.

Step 9 was verified by hand in a real browser against the live backend: PostgreSQL 16 (load into a new schema, refused rows recorded with their reasons), SQLite, a server folder, an S3-compatible server, a Kafka 3.9 broker (messages, keys, headers and checkpoints read back), and HTTP replay against a mock API.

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
- API mode generates payloads and expected responses. Calling a real API is optional (step 9 replay) and only reports status codes; it does not compare response bodies with the response contract yet.
- Step 9 database loading uses PostgreSQL's strict types, so planted type, length and key defects are refused by the database (and recorded in `_synthforge_rejected_rows`) rather than stored; SQLite keeps most of them. Database loading is available for Relational ETL and Web Forms, landing zone and Kafka for Pipeline Events, and replay for API Payloads.
- Kafka keeps order only within a partition: events (keyed by id) are spread across partitions, checkpoints (keyed by stream) stay in order.
- Deliveries run on the backend, so folder and SQLite paths are paths on the server machine, and every host the backend connects to must be reachable from it.
- Derived-sum rules require appropriate parent-child volume configuration.
- Cyclic business rules may not be simultaneously satisfiable.
- Statistical outlier checks may flag otherwise clean records when thresholds are overly restrictive.
- Fixture-mode frontend results are not equivalent to live backend generation or validation; step 9 is not available in fixture mode.
- Final integrated-system testing is required to confirm API compatibility and end-to-end behavior.
- Defect availability must be verified against the final runtime catalog because earlier documentation describes a different catalog revision.

## Tech stack

### Frontend

- React 18 and TypeScript
- Vite 8
- Tailwind CSS 4 (CSS-first design tokens)
- TanStack Query (server state, polling)
- React Router (hash router)
- Zod (response validation)
- Interactive Chen-notation ER diagrams (dependency-free SVG)
- Fonts bundled from npm: Instrument Serif, Geist, Geist Mono
- 21st.dev-inspired UI components

### Backend

- Python 3.12
- FastAPI and Uvicorn
- Pydantic v2
- Faker
- SQLGlot
- PyYAML
- OpenPyXL and PyArrow
- HTTPX (API replay)
- Step 9 drivers: psycopg 3 (PostgreSQL), boto3 (S3), confluent-kafka (Kafka)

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
- SQLite and PostgreSQL supported as output formats and as step 9 load targets; S3-compatible storage and Kafka as step 9 delivery targets.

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

### Delivery (step 9)

- Passwords, access keys and header values are sent with one request, used for that delivery only, and never stored in the browser, a saved configuration, the server or the logs. Error messages are scrubbed of them.
- Deliveries never overwrite: a new schema per PostgreSQL load, a new SQLite file, a new `<run id>` folder or S3 prefix. API replay does not follow redirects.
- Deliveries run on the backend, which connects to whatever host or writes to whatever path the user enters. That is intended on a developer machine. On a shared or public deployment, restrict the allowed folders, hosts and ports (for example with a network policy), because an open delivery endpoint could be used to reach internal services.
- Use separate, least-privilege credentials for test targets (a database user that can only create schemas in a test database, a bucket or topic dedicated to test data).

### Intentional Defects

Generated datasets and SQL scripts may contain deliberately invalid values or broken constraints.

These outputs are intended for controlled testing environments. Point step 9 at test databases, buckets, topics and APIs only, never at production systems.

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
