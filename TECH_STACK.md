# Tech stack

Proposed final stack for UC08 SynthForge. Versions are pinned after the first install (`pip freeze`, `package-lock.json`).

## 1. Stack and libraries

### Backend
| Library / tech | Purpose |
|---|---|
| Python 3.12 | Main language |
| FastAPI + uvicorn | API server, serves the UI and downloads |
| pydantic v2 | Typed schema, config and profile models |
| python-multipart | File uploads |
| `jsonschema` | Validates uploaded config and schema files (not the generated data) |

### Data generation
| Library / tech | Purpose |
|---|---|
| `random.Random` (stdlib) | Seeded generator, one per row; gauss, lognormvariate, expovariate, choices |
| Faker (pinned) | Names, cities, free text |
| Own word lists | Fixed fictional values: `example.test` emails, `example.com` URLs, `+1-555-01xx` phones, ids |
| `rstr` (or own mini generator) | Strings that match a regex pattern. Verify it accepts our seeded `Random` |
| `decimal`, `uuid`, `datetime`, `graphlib` (stdlib) | Decimals and exact rounding, UUIDs from the seeded generator, dates, dependency order |
| python-dateutil | Age and month arithmetic |

### Importers
| Library / tech | Purpose |
|---|---|
| `json`, `csv` (stdlib) | Canonical JSON, JSON Schema, CSV data dictionary |
| sqlglot | SQL DDL |
| PyYAML | OpenAPI YAML |

### Writers and readers
| Library / tech | Purpose |
|---|---|
| `csv`, `json` (stdlib) | CSV, JSON, JSON Lines |
| Plain string building | SQL INSERT |
| `xml.etree` (stdlib) | XML |
| openpyxl | XLSX (write and read; `write_only` mode for volume) |
| pyarrow | Parquet (write and read; valid data only) |
| `zipfile` (stdlib) | Download bundle |
| `ijson` (optional) | Streaming read of large JSON |

### Own code (no library)
| Component | Purpose |
|---|---|
| Rule types | Derived product, derived sum, conditional required, compare, minimum age, status-dependent values |
| Defect classes | One per defect type, each with `apply` and `check` |
| Allocation | Precedence rule > field > entity > dataset > profile, round-half-up counts |
| Validator | Re-reads written files, names each failed check |
| Reconciliation | Matches findings with the ledger both ways |
| Privacy checks | Rejects records, credentials, sensitive labels |

### Testing and quality
| Library / tech | Purpose |
|---|---|
| pytest | Test runner (required by the self-check) |
| hypothesis | Property tests, for example same seed gives same hash |
| httpx | API tests via FastAPI test client |
| ruff | Linting |

### Frontend
| Library / tech | Purpose |
|---|---|
| React 18 + TypeScript + Vite | UI and build (build output committed) |
| `react-hook-form` + `zod` | Schema designer and scenario forms |
| TanStack Query | Server calls, loading state, job progress polling |
| React Router | Steps: import, relationships, scenarios, preview, results |
| `@xyflow/react` | Schema and relationship diagram |
| TanStack Table | Preview of good and bad records |
| Recharts | Dashboard charts |
| Tailwind CSS | Styling |

> **Note:** the frontend is a suggestion. Any framework that produces static files FastAPI can serve will do. If nobody knows React well, use Jinja templates + HTMX + Chart.js instead (no build step). Decide in the first hour. Next.js works only as a static export.

### Packaging and docs
| Library / tech | Purpose |
|---|---|
| Docker (`python:3.12-slim`) | One image, non-root user, `HEALTHCHECK` on `/health`, `EXPOSE 8080` |
| Files on disk | Versioned configs and runs, no database |
| draw.io or Excalidraw | Architecture diagram (png/svg) in `artifacts/arch/` |

## 2. The 17 requirements

| # | Requirement | Library / tech | Purpose |
|---|---|---|---|
| 1 | Schema designer | React, `react-hook-form`, `zod`, pydantic | Form for entities, fields, types, required, ranges, lengths, patterns, enums, uniqueness, defaults, descriptions |
| 2 | 2+ schema importers | sqlglot, PyYAML, `json`, `csv` | Canonical JSON, CSV dictionary, SQL DDL, JSON Schema, OpenAPI into one internal model |
| 3 | All field types | Faker, own lists, `decimal`, `uuid`, `rstr`, `datetime` | Integers, decimals, booleans, strings, dates, timestamps, UUIDs, fictional email/URL, categories, text, arrays, objects |
| 4 | Keys and relationships | `graphlib`, own code | Generate parents first, then children; PK, FK, 1:1, 1:N, optional parent |
| 5 | Volume, seed, date range, patterns, distributions | `random`, `rstr`, `datetime` | Uniform, normal, weighted, sequential (own), skewed (lognormal/exponential) |
| 6 | Profiles | JSON presets, pydantic | Valid, boundary, negative, mixed quality, sparse, high volume, anomaly rich, schema drift, custom |
| 7 | Quality mix at four levels | `decimal`, own allocation | Percentages to row counts with precedence and requested vs actual |
| 8 | 17 defect types | Own defect classes | One class per defect, one defect per row, original and injected values recorded |
| 9 | Targeting and ledger | pydantic, `csv` | Target by field, entity, count, percentage, rule or position; ledger row per change |
| 10 | Cross-field and derived rules | Own rule types | End after start, total equals sum, conditional mandatory, status-dependent values |
| 11 | 4+ output formats | stdlib, openpyxl, pyarrow, `zipfile` | CSV, JSON, JSONL, SQL, XML, XLSX, Parquet |
| 12 | API mode | Generator + injector, `json` | Valid and invalid requests, responses, batch call with per-item results, expected outcome sheet |
| 13 | Pipeline mode | `pathlib`, `datetime`, own batch planner | Partitioned files, arrival order, duplicates, missing batches, schema drift, checkpoint ids |
| 14 | Manifest | `hashlib`, `json` | Schema version, seed, counts, rules, file inventory with SHA-256, expected quality |
| 15 | Post-generation checks | Own validator, openpyxl, pyarrow, `xml.etree` | Re-read each written file; check counts, validity rate, uniqueness, FK, schema, rules |
| 16 | Saved, versioned, cloned configs | Files on disk, pydantic, FastAPI | `configs/<id>/v<N>.json`, clone, download, upload, rerun |
| 17 | No production data | `re`, own checks, FastAPI size limits | Reject uploads containing records, credentials, CONFIDENTIAL/PROD labels, sensitive field names |

## 3. Additional notes

**Reproducibility**
- Seed each row from SHA-256 of (seed, entity, row index), so chunked output equals single-pass output.
- Use a separate seed stream for defect selection, so adding defects does not change the valid data.
- Fixed file names (no timestamps), sorted ZIP entries with a fixed date, fixed XLSX properties, pinned pyarrow.
- If a format still differs between runs, hash its content and say so in the manifest. Test XLSX early.

**Safety**
- Never run `eval` or `exec` on config text. Rules are declarative types.
- Faker's safe emails use `example.org/com/net`, not `example.test`. Override emails, phones and URLs with our own generators.

**Packaging**
- Self-check builds the image, runs pytest offline, then starts the app and waits for HTTP.
- `python:3.12-slim` has no `curl`: write the `HEALTHCHECK` with Python `urllib`.
- Commit the built frontend so Node is not needed at build time. Add a test that fails if the build is missing or stale.
- Confirm with the organisers whether `docker build` runs without internet. If yes, vendor the wheels (`pip install --no-index --find-links`); the pyarrow wheel is large.

**Performance**
- Stream rows to writers; never hold a full dataset in memory.
- Run generation as a background job with a progress endpoint.

**Deliverables that are not code**
- Four sample configs (ETL, pipeline, API, web form) using our own fictional schemas. The demo must not use the organisers' samples.
- Evaluation summary generated by a script from validator results.
- README, architecture diagram, privacy note, 3 to 5 minute demo.

**Not using**
- pandas, numpy, table-faker(directly), SDV, SynthCity, a database, Kafka. Reasons are in `RESEARCH_PAPERS.md`.

## 4. Avoiding production data (requirement 17)

Design only, not built yet. Code lives in a `privacy/` module, each check has a test.

**1. By construction**
- Everything is generated from definitions (schema + config). No "load a dataset" feature.
- No masking, sampling or learning from existing data (hence no SDV, SynthCity).
- Values come from our own generators: `example.test` emails, `example.com` URLs, `+1-555-01xx` phones.

**2. Upload gate: definitions only**
- Accepted: canonical schema, JSON Schema, OpenAPI, SQL DDL, CSV data dictionary, our configs. Anything else is rejected with a reason.

| Check | Catches |
|---|---|
| Schema file whose content is data (array of many similar objects, long `examples` lists) | Dataset uploaded as a schema |
| SQL limited to definitions; `INSERT`, `COPY`, `VALUES` rejected | Database dump |
| CSV must look like a data dictionary (name, type, required...); many value rows rejected | Raw data file |
| Upload size limit | Large dumps |

**3. Content scans (bonus, FAQ Q32)**
- Labels: CONFIDENTIAL, PROD, INTERNAL, "customer data".
- Credentials: API keys, tokens, private keys, passwords.
- Sensitive field names: `ssn`, `password`, `card_number`, `iban`, `salary`.
- Value patterns: non-`example.test` emails, Luhn-valid card numbers, SSN-style numbers.
- A hit blocks the upload; the message says what and where.

**4. Safe handling**
- Uploads only build the schema model; raw content is not stored or logged.
- No outbound network calls, no LLM receiving schemas.

**Limits (state them in the privacy note, FAQ Q33)**
- No check reliably tells real data from fake.
- A definition-shaped file with a few real values can pass.
- Real names used as enum values cannot be recognised.
- We rely on the design: the tool never needs records, so it refuses them.

  ## License

Copyright © 2026 Team Schema Breakers — SynthForge.

All rights reserved.

SynthForge was developed as part of the Wells Fargo CodeITon 2026 Hackathon, Use Case UC08, Team T38.

The source code, documentation and project artifacts are intended for hackathon submission, demonstration and authorized evaluation, subject to the event's terms and conditions.

Unauthorized reproduction, redistribution, modification or commercial use is prohibited unless expressly permitted by the applicable rights holders.

### Third-Party Libraries

SynthForge uses third-party libraries and open-source technologies. These dependencies remain subject to their respective license terms and copyright notices.

The technology stack and dependencies are documented in [TECH_STACK.md](./TECH_STACK.md).

