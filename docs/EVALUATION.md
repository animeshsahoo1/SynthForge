# SynthForge evaluation

Made by `python -m synthforge.report.evaluate` (or `python scripts/evaluate.py`). Every config is run twice with its seed through the real pipeline (generator, defect engine, writers, validator). All schemas and data are Team T38's own and fictional.

| Config | Mode | Records | Planted | Validator | Conformance | Recall | Precision | Quality mix | Ref. integrity | Formats | Reproducible | Coverage | Result |
|---|---|---:|---:|---|---:|---:|---:|---|---|---|---|---:|---|
| `api_hotel_bookings.json` | api | 44 | 26 | PASS (0 missed, 0 unexplained) | 100.0% | 100.0% | 100.0% | as asked | n/a | 8/8 parse, csv, json, jsonl | yes | n/a | PASS |
| `etl_library_loans.json` | dataset | 582 | 59 | PASS (0 missed, 0 unexplained) | 100.0% | 100.0% | 100.0% | as asked | all match | 26/26 parse, csv, json, jsonl, sql_insert, xlsx, xml | yes | 10.9% | PASS |
| `form_workshop_signup.json` | dataset | 120 | 21 | PASS (0 missed, 0 unexplained) | 100.0% | 100.0% | 100.0% | as asked | n/a | 4/4 parse, csv, json, xlsx, xml | yes | 26.4% | PASS |
| `pipeline_greenhouse_readings.json` | pipeline | 564 | 108 | PASS (0 missed, 0 unexplained) | 100.0% | 100.0% | 100.0% | as asked | n/a | 11/11 parse, jsonl | yes | n/a | PASS |

## What each column means

- **Conformance**: rows the ledger did not touch that pass every schema check and rule.
- **Recall / Precision**: every validator finding scored against the ledger by the check scorer (`synthforge.report.scorer`), batch-level pipeline defects (missing batch, spike, gap, drift) included, matched by checkpoint id.
- **Quality mix**: every defect rule made as many rows as it asked for, and the manifest's expected validity rate per entity equals what the validator measured.
- **Ref. integrity**: orphan rows planted vs orphan rows found, per child table.
- **Formats**: every file re-read by the validator; formats compared with each other.
- **Reproducible**: two runs give the same fingerprint (SHA-256 of every file).
- **Coverage**: schema constraints (types, enums, patterns, lengths, ranges, keys, relationships, rules) that at least one planted defect tests. Dataset mode only.

## `api_hotel_bookings.json` (API-hotel-bookings-negative)

Seed 20261207, fingerprint `2cd59c6a0686137d…`.

| Entity | Expected validity | Measured |
|---|---:|---:|
| booking_request | 39.5% | 39.5% |
| booking_confirmation | 50.0% | 50.0% |

Planted row defects 26, caught 26, false alarms 0, wrong check name 0, batch-level defects 0.

## `etl_library_loans.json` (ETL-library-loans-defects)

Seed 20261206, fingerprint `9a90eb7f3faf3d69…`.

| Entity | Expected validity | Measured |
|---|---:|---:|
| publishers | 100.0% | 100.0% |
| books | 91.7% | 91.7% |
| members | 90.2% | 90.2% |
| library_cards | 97.6% | 97.6% |
| loans | 84.3% | 84.3% |
| loan_items | 92.0% | 92.0% |

Planted row defects 59, caught 59, false alarms 0, wrong check name 0, batch-level defects 0.

| Relationship | Child | Planted | Found |
|---|---|---:|---:|
| REL1 | books | 0 | 0 |
| REL2 | library_cards | 1 | 1 |
| REL3 | loans | 2 | 2 |
| REL4 | loan_items | 0 | 0 |
| REL5 | loan_items | 0 | 0 |

Constraint coverage 14/129 (10.9%): duplicate_record 0/6, enum 1/5, length 1/10, pattern 1/6, primary_key_unique 1/6, range 2/14, referential_integrity 2/5, required 1/33, rule:* 3/5, type 2/36, unique 0/3.

## `form_workshop_signup.json` (FORM-workshop-signup)

Seed 20261209, fingerprint `03c39e08d17c3d7a…`.

| Entity | Expected validity | Measured |
|---|---:|---:|
| signups | 88.3% | 88.3% |

Planted row defects 14, caught 14, false alarms 0, wrong check name 0, batch-level defects 0.

Constraint coverage 14/53 (26.4%): array_size 1/1, duplicate_record 0/1, enum 2/5, length 2/4, pattern 2/4, primary_key_unique 0/1, range 1/4, required 1/12, rule:* 4/5, type 1/16.

## `pipeline_greenhouse_readings.json` (PIPE-greenhouse-readings)

Seed 20261208, fingerprint `dc8692cb67aea192…`.

| Entity | Expected validity | Measured |
|---|---:|---:|
| sensor_readings | 81.6% | 81.6% |

Planted row defects 108, caught 108, false alarms 0, wrong check name 0, batch-level defects 4.

