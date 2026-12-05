
# SynthForge – System Architecture

SynthForge is a configurable synthetic data generation platform designed to generate realistic, reproducible, and customizable datasets with controlled defect injection and independent validation.

The system follows a modular architecture consisting of five modules, a REST API server, and a file-based artifact store.

## Architecture Diagram

<h2>Architecture Diagram</h2>

<img width="100%" alt="SynthForge System Architecture"
src="https://github.com/user-attachments/assets/7c8f58b2-55e0-4d10-9d6a-f04538002f5f" />

## System Components

| Module | Component | Responsibility |
| --- | --- | --- |
| Module 1 | Schema & Data Generation | Imports schemas, creates canonical models, and generates clean synthetic data with field types, distributions, keys, and relationships. |
| Module 2 | Defect Injection Engine | Plans and injects configurable defects, maintains an anomaly ledger, and records expected defects as ground truth. |
| Module 3 | Output & Packaging | Executes generation, streams output files, creates manifests, calculates SHA-256 hashes, and packages artifacts into ZIP files. |
| Module 4 | Rules & Validation | Independently validates generated files, checks business rules, reconciles detected anomalies with the ledger, and generates quality reports. |
| Module 5 | Frontend | Provides an interactive interface for schema design, scenario configuration, data preview, generation, and result visualization. |

## Module 1 – Schema & Data Generation

- Schema Importer supports JSON, SQL DDL, and OpenAPI.
- Canonical Model uses Pydantic v2 for standardized schema representation.
- Synthetic Data Generator creates realistic data based on field types, distributions, primary keys, foreign keys, and relationships.
- Seed-based random generation ensures reproducible datasets.

## Module 2 – Defect Injection Engine

- Defect Planner supports nine configurable defect profiles.
- Defect Injector supports 17 defect types with targeted injection.
- Defect counts and precedence are configurable.
- Anomaly Ledger records injected defects and expected anomalies.
- The ledger acts as the ground truth for validation and testing.

## Module 3 – Output & Packaging

- Runner manages execution and streaming.
- File Writers support CSV, JSON, JSONL, and SQL.
- Optional output formats include XLSX, XML, and Parquet.
- Manifest generation includes SHA-256 hashes and metadata.
- Generated datasets, anomaly ledgers, manifests, and reports are packaged into downloadable ZIP files.

## Module 4 – Rules & Validation

- Rules Engine supports checking, enforcing, and violating configured rules.
- Validator independently re-reads generated output files.
- Reconciler compares detected anomalies against the anomaly ledger.
- Quality Report provides PASS/FAIL results in JSON and Markdown formats.
- Validation checks help identify unexpected anomalies and missed defects.

## Module 5 – Frontend

The frontend is developed using React 18, TypeScript, and Vite.

It provides the following features:

- Start / Import: Select a generation mode and import schemas.
- Schema Designer: Create and visualize schemas using an interactive ERD.
- Scenario Builder: Configure defect profiles, data volume, and generation parameters.
- Preview: View clean and defect-injected data.
- Generate: Execute data generation and monitor progress.
- Results & Validate: Download generated artifacts and view validation reports and charts.

## API Server

The frontend communicates with the backend through REST APIs using JSON.

The API server is implemented using FastAPI and Uvicorn and runs on port 8080.

| API Endpoint | Purpose |
| --- | --- |
| `/api/schemas/import` | Import and process schemas |
| `/api/preview/clean` | Preview clean synthetic data |
| `/api/preview/defects` | Preview defect-injected data |
| `/api/runs` | Manage generation runs |
| `/api/runs/{id}/status` | Track generation progress |
| `/api/runs/{id}/cancel` | Cancel a generation run |
| `/api/runs/{id}/report` | Retrieve validation reports |
| `/api/runs/{id}/files` | Access generated files |
| `/api/runs/{id}/zip` | Download packaged artifacts |
| `/api/catalog` | Access available configurations |
| `/api/samples` | Access sample datasets and schemas |

## Supported Generation Modes

SynthForge supports four generation modes:

1. **Relational ETL** – Generates structured relational datasets for database and ETL testing.
2. **API Payloads** – Generates synthetic request and response payloads for API testing.
3. **Pipeline Events** – Generates event-based data for testing data processing pipelines.
4. **Web Forms** – Generates valid and invalid form inputs for testing web application validation.

## Artifact Store

SynthForge uses a file-based artifact store without requiring an external database.

The artifact store maintains:

- Generated synthetic datasets
- Anomaly ledgers
- Manifest files
- Validation and quality reports
- Downloadable ZIP packages

Organizer-provided sample packs (P01–P05) are maintained under `code/test/fixtures` for testing and evaluation.

## End-to-End Workflow

| Step | Stage | Description |
| --- | --- | --- |
| 1 | Start | Select the required generation mode. |
| 2 | Schema | Upload an existing schema or design a new schema. |
| 3 | Clean Preview | Preview valid synthetic data and schema relationships. |
| 4 | Scenario | Configure defect profiles, data volume, and seed. |
| 5 | Defect Preview | Preview injected defects and flagged anomalies. |
| 6 | Generate | Execute synthetic data generation and track progress. |
| 7 | Results | View and download generated output files. |
| 8 | Validate | Review the quality report and validation results. |

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Backend | FastAPI, Uvicorn |
| Core Engine | Python 3.12 |
| Schema & Models | Pydantic v2, SQLGlot |
| UI Components | 21st.dev-inspired components, TanStack Table, Recharts |
| API Communication | REST API, JSON |
| Deployment | Docker, GitHub Actions |
| Storage | File-based storage (No Database) |

## Architectural Design Choices

- **Modular Architecture:** Separates schema generation, defect injection, output packaging, validation, and frontend responsibilities for maintainability and scalability.

- **Independent Validation:** The validator re-reads generated output files instead of relying directly on the generator's internal data.

- **Ground Truth Tracking:** Every injected defect is recorded in the anomaly ledger, enabling comparison between expected and detected anomalies.

- **Reproducible Generation:** SHA-256-based seeded random number generation ensures consistent output for identical configurations.

- **Configurable Defect Injection:** Users can customize defect profiles, defect types, counts, and targeting based on testing requirements.

- **Transparent Reporting:** Defect shortfalls and validation mismatches are reported rather than silently ignored.

- **File-Based Storage:** Eliminates external database dependencies and simplifies artifact management and portability.

- **Multiple Output Formats:** Supports different testing environments and downstream data processing requirements.

- **Containerized Deployment:** Docker and GitHub Actions support consistent deployment and automated workflows.

## Key Highlights

- Four synthetic data generation modes.
- Nine configurable defect profiles.
- Seventeen supported defect types.
- Interactive schema designer with ERD visualization.
- Clean and defect-injected data previews.
- Anomaly ledger as a ground truth answer key.
- Independent validation and reconciliation.
- Reproducible seed-based data generation.
- Multiple output formats and ZIP packaging.
- Containerized and GitHub-ready architecture.
