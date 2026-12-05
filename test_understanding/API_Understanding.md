# SynthForge: API mode (appointments API), reference tables

Source: `docs/Data and FAQs/UC08_SynthForge_Sample_Data/SynthForge_Sample_Data/` (pack P04_appointments_api_negative).
Only terms that exist in the provided files.

## 1. Schema `service_appointments_api` 1.0.0 (`appointments.canonical.json`, also `appointments.openapi.yaml`)

Entity `appointment_request` (POST body; each item of the batch call). Primary key: none.

| Field | Type | Constraints |
|---|---|---|
| customer_ref | string | required, `^CUS-[0-9]{6}$` |
| service_code | category | required, OIL_CHANGE TYRE_ROTATION BRAKE_CHECK FULL_SERVICE EV_BATTERY_CHECK |
| vehicle | object | required |
| vehicle.plate | string | required, `^[A-Z0-9]{2,8}$` |
| vehicle.make | string | required, length 1-30 |
| vehicle.model_year | integer | required, 1990-2027 |
| start_time | timestamp | required, 2026-01-01T00:00:00Z to 2027-12-31T23:59:59Z |
| end_time | timestamp | required, same range; after start_time (R01), at most 240 minutes later (R02) |
| contact_email | email | required, max 100, reserved domain example.test |
| add_ons | array of category | optional, WASH INTERIOR_CLEAN WIPER_REPLACE AIR_FILTER, 0-4 items |
| notes | text | optional, max 300 |

Entity `appointment_created` (201 response body). Primary key: appointment_id.

| Field | Type | Constraints |
|---|---|---|
| appointment_id | uuid | required, server-generated |
| status | category | required, CONFIRMED WAITLISTED |
| customer_ref | string | required, `^CUS-[0-9]{6}$`, echo of request |
| service_code | category | required, same enum, echo of request |
| start_time | timestamp | required, echo of request |
| end_time | timestamp | required, echo of request |

OpenAPI schemas: AppointmentRequest, AppointmentCreated, ValidationError, BatchResult. R01 and R02 appear as `x-rules`.

**API-specific (schema file `api` block):**

| Item | Value |
|---|---|
| Endpoint 1 | POST `/v1/appointments`; request appointment_request; responses 201 appointment_created, 422 validation_error |
| Endpoint 2 | POST `/v1/appointments:batch`; request `{"items": [appointment_request, ...]}` (1-20 items); response 207 batch_result |
| validation_error | `{"errors": [{"path", "check", "message"}]}` (OpenAPI adds optional `rule_id`) |
| OpenAPI check enum | required, type, range, length, pattern, enum, array_size, rule |
| BatchResult | `results[]`: index, status (201 or 422), appointment_id, errors |
| Server (OpenAPI) | `https://api.example.test` |

## 2. Relationships and rules

Relationships: none (`relationships: []`).

| Rule | Entity | Type | Definition |
|---|---|---|---|
| R01 | appointment_request | compare | end_time > start_time |
| R02 | appointment_request | max_duration_minutes | end_time - start_time <= 240 (start start_time, end end_time) |

## 3. Generation config (`input/generation_config.json`)

| Key | P04 |
|---|---|
| config_id | P04-appointments-api-negative |
| config_version | 1.0.0 |
| mode | api |
| schema | `01_schemas/api_contract/appointments.canonical.json` (canonical_json; also openapi.yaml) |
| seed | 20261201 |
| profile | negative (`profile_file` 02_generation_config/profiles/negative.json) |
| quality_mix | dataset bad_pct 60; note: 12 of 20 single requests are invalid, one defect each |
| defects | D01-D12, B01-B03, R01-R02 (see section 5) |
| outputs.formats | jsonl, json, csv |
| record counts | appointment_request 28, appointment_created 4 (32) |

**API-specific (`api` block):**

| Key | Value |
|---|---|
| api.endpoint | POST /v1/appointments |
| api.valid_cases | 8 |
| api.batch.endpoint | POST /v1/appointments:batch |
| api.batch.valid_items | 5 |
| api.batch.invalid_items_from | B01, B02, B03 |
| api.response_contract_cases.valid | 2 |
| api.response_contract_cases.invalid_from | R01, R02 |

Case composition: 20 single (8 valid + D01-D12 = 12 invalid); 1 batch of 8 items (5 valid + B01-B03); 4 response-contract cases (2 valid + R01-R02). Requests 20 + 8 = 28.

**Distributions:**

| Field | Type | Setting |
|---|---|---|
| service_code | weighted | OIL_CHANGE 30, TYRE_ROTATION 20, BRAKE_CHECK 20, FULL_SERVICE 15, EV_BATTERY_CHECK 15 |
| start_time | uniform | 2026-12-01T08:00:00Z to 2026-12-20T16:00:00Z, step_minutes 30 |

## 4. Profiles

| profile_id | bad_pct | anomaly_pct | boundary_valid_pct | Other settings | Used by |
|---|---|---|---|---|---|
| negative | 60 | 0 | 0 | 9 suggested defects, weight 1 each: MISSING_FIELD, NULL_VALUE, INVALID_TYPE, MALFORMED_DATE, OUT_OF_RANGE, EXCESSIVE_LENGTH, ILLEGAL_CHARACTERS, INVALID_ENUM, INCONSISTENT_FIELD_COMBINATION | P04 |

Purpose (negative.json): every generated record or payload breaks exactly one rule, plus a small set of valid controls. Notes: useful for API contract and validation tests.
Other profiles (valid, boundary, mixed_quality, sparse, high_volume, anomaly_rich, schema_drift, custom): not used by P04. Only `negative.json` mentions API in its notes; the other 8 profile files have no API-specific key.

## 5. Defects and anomalies (`defect_catalog.json`)

Catalog rows used by P04 (all class `bad`):

| defect_id | compatible types | targeting | parameters | expected_check |
|---|---|---|---|---|
| MISSING_FIELD | all (JSON, JSONL, XML only) | field | none | required |
| NULL_VALUE | all | field | none | required |
| INVALID_TYPE | integer, decimal, boolean, date, timestamp, uuid, email, url | field | variants per type | type |
| MALFORMED_DATE | date, timestamp | field | variants per type | type |
| OUT_OF_RANGE | integer, decimal, date, timestamp, array (item count) | field | mode far / just_outside; side above / below | range (array_size for arrays) |
| EXCESSIVE_LENGTH | string, text | field | extra | length |
| ILLEGAL_CHARACTERS | string with a pattern | field | chars | pattern |
| INVALID_ENUM | category, array of category | field | value | enum |
| INCONSISTENT_FIELD_COMBINATION | cross-field or derived rule | rule | none | rule:<rule_id> |

**Defect rules used in P04 (`defects[]`, all `count 1`, 17 rules):**

| ID | defect_id | Target | Params | Case | Expected |
|---|---|---|---|---|---|
| D01 | MISSING_FIELD | appointment_request.customer_ref | | API-017 | customer_ref:required |
| D02 | NULL_VALUE | appointment_request.vehicle.make | | API-009 | vehicle.make:required |
| D03 | INVALID_TYPE | appointment_request.vehicle.model_year | | API-018 | vehicle.model_year:type |
| D04 | OUT_OF_RANGE | appointment_request.vehicle.model_year | mode far, side below | API-015 | vehicle.model_year:range |
| D05 | INVALID_ENUM | appointment_request.service_code | value TIRE_ROTATION | API-005 | service_code:enum |
| D06 | ILLEGAL_CHARACTERS | appointment_request.vehicle.plate | chars `-#` | API-008 | vehicle.plate:pattern |
| D07 | EXCESSIVE_LENGTH | appointment_request.notes | extra 1 | API-001 | notes:length |
| D08 | MALFORMED_DATE | appointment_request.start_time | | API-019 | start_time:type |
| D09 | INCONSISTENT_FIELD_COMBINATION | appointment_request, rule R01 | | API-013 | end_time:rule:R01 |
| D10 | INCONSISTENT_FIELD_COMBINATION | appointment_request, rule R02 | | API-014 | end_time:rule:R02 |
| D11 | OUT_OF_RANGE | appointment_request.add_ons | mode just_outside | API-010 | add_ons:array_size |
| D12 | INVALID_TYPE | appointment_request.contact_email | | API-011 | contact_email:type |
| B01 | INVALID_ENUM | appointment_request.service_code | value WASH_ONLY | BATCH-01#5 | service_code:enum |
| B02 | OUT_OF_RANGE | appointment_request.vehicle.model_year | mode just_outside, side above | BATCH-01#4 | vehicle.model_year:range |
| B03 | INCONSISTENT_FIELD_COMBINATION | appointment_request, rule R01 | | BATCH-01#2 | end_time:rule:R01 |
| R01 | MISSING_FIELD | appointment_created.appointment_id | | RSP-003 | appointment_id:required |
| R02 | INVALID_ENUM | appointment_created.status | value PENDING | RSP-004 | status:enum |

Note: rule ids B01-B03 and R01-R02 in `defects[]` are config rule ids; R01 and R02 also name schema rules (different things).
Ledger `injected_value` examples: D05 `TIRE_ROTATION`, D06 `5-#BW`, D11 five add_ons, D12 `leo.novak.11 at example.test`, D08 `2026-11-24 25:61:00`, D03 `2018a`, D04 `1981`, B02 `2028`.

## 6. Outputs (`output/`)

| Output | P04 |
|---|---|
| data/requests.jsonl | 20 lines (API-001 to API-020) |
| data/responses.jsonl | 20 lines |
| data/batch_request.json | 1 (8 items) |
| data/batch_response.json | 1 (207, 8 results) |
| data/response_contract_cases.jsonl | 4 lines (RSP-001 to RSP-004) |
| data/expected_validation_outcomes.csv | 32 rows |
| anomaly_ledger.csv | 17 rows (L0001 to L0017) |
| manifest.json | yes (F001 to F009) |
| quality_report.json / .md | yes |
| expected_results.json | yes (pack root) |
| records | 32 (appointment_request 28, appointment_created 4) |
| bad rows / anomalies | 17 (15 + 2) / 0 |
| validity rate | 0.4688 (15/32); request 0.4643 (13/28); created 0.5 (2/4) |
| status | PASS (missed 0, unexplained 0) |

**Payload shapes (API-specific):**

| File | Line / object keys |
|---|---|
| requests.jsonl | `case_id`, `case_class`, `request` {`method`, `path`, `headers` {Content-Type: application/json}, `body`} |
| responses.jsonl | `case_id`, `response` {`status`, `headers`, `body`}; 201 body = AppointmentCreated; 422 body = `{"errors": [{path, check, message}]}` |
| batch_request.json | `method`, `path` (/v1/appointments:batch), `headers`, `body.items[]` |
| batch_response.json | `status` 207, `headers`, `body.results[]` with `index`, `status`, `appointment_id` (201) or `errors` (422) |
| response_contract_cases.jsonl | `case_id`, `case_class`, `response` {`status` 201, `headers`, `body`} |

Batch results: index 0,1,3,6,7 = 201; index 2 = 422 (end_time, rule, R01); index 4 = 422 (vehicle.model_year, range); index 5 = 422 (service_code, enum).
Example 422 message: `length 301 outside 0-300`; `2028 outside 1990-2027`; `'WASH_ONLY' not in allowed values`.

**expected_validation_outcomes.csv columns:** case_id, endpoint, case_class (valid / invalid), expected_status (201, 422, conforms or violates), expected_errors (`path:check` pairs separated by `;`), config_rule_ids.

| Rows | endpoint | expected_status | Count |
|---|---|---|---|
| API-001 to API-020 | POST /v1/appointments | 201 (8) / 422 (12) | 20 |
| BATCH-01#0 to #7 | POST /v1/appointments:batch | 201 (5) / 422 (3) | 8 |
| RSP-001, RSP-002 | response contract: AppointmentCreated | conforms | 2 |
| RSP-003, RSP-004 | response contract: AppointmentCreated | violates | 2 |

Valid API cases: API-002, 003, 004, 006, 007, 012, 016, 020.

**Ledger columns:** ledger_id, pack_id, config_rule_id, case_class, defect_id, entity, record_ref (case id), record_position (case id), field (dotted path), original_value, injected_value, expected_check, notes (`<null>` = null, `<absent>` = removed key). Notes in P04: rule text (R01/R02 rows), `response does not match the AppointmentCreated contract` (L0016, L0017).

**Manifest keys:** manifest_version, pack_id, config_id, config_file, config_sha256, schema (schema_id, schema_version, file, sha256), seed, profile, generator (synthforge-reference-sample-builder 1.0.0), generated_at, record_counts, applied_rules, expected_quality (validity_rate per entity, deliberate_findings 17), results (status, validity_rate, findings), outputs[file_id, path, format, entity, records, bytes, sha256].

**Quality report keys (json):** report_version, pack_id, config_id, schema_id, schema_version, seed, profile, generated_at, summary, volume, quality_mix, defects_by_type, checks, referential_integrity, rule_conformance, outputs, reproducibility, missed_defects, unexplained_findings. Summary: status PASS, total_records 32, valid_records 15, validity_rate 0.4688, ledger_entries 17, deliberate_failures_expected 17, checks_failed_or_flagged 17.

**expected_results.json keys:** record_counts, quality_mix, defect_allocation, expected_failures_by_check, expected_rule_violations (R01 2, R02 1), expected_referential_integrity_violations (empty).

## 7. Validator checks (those P04 uses)

| Check | Class | Meaning | Expected in P04 (entity: count) |
|---|---|---|---|
| required | failure | missing key, null, empty, whitespace-only | request 2, created 1 |
| type | failure | cannot be parsed as declared type (includes malformed timestamps) | request 3 |
| enum | failure | not in allowed list | request 2, created 1 |
| pattern | failure | fails field pattern | request 1 |
| length | failure | longer than max_length | request 1 |
| range | failure | outside min / max | request 2 |
| array_size | failure | fewer than min_items or more than max_items | request 1 |
| rule:Rxx | failure | cross-field or derived rule broken | rule:R01 2, rule:R02 1 |

In API responses the rule check is reported as `check: rule` with `rule_id` R01 / R02 (OpenAPI enum); in the answer sheet it is `end_time:rule:R01`.
Not used by P04: unique, primary_key_unique, duplicate_record, referential_integrity, cardinality, unknown_field, outlier, pipeline checks.

## 8. Conventions

| Topic | Convention |
|---|---|
| Case ids | single `API-001` to `API-020`; batch items `BATCH-01#<index>`; response-contract cases `RSP-001` to `RSP-004` |
| Valid request | 201 with AppointmentCreated body |
| Invalid request | 422 with `errors` list of `{path, check, rule_id?, message}` |
| Batch call | 207 with one result per item |
| Response-contract expected_status | `conforms` / `violates` |
| expected_errors | `path:check` pairs separated by `;`; nested path dotted (`vehicle.model_year`) |
| Errors per invalid case | exactly one defect each |
| MISSING_FIELD vs NULL_VALUE | key removed vs key present with null; both give `required` |
| Answer sheet | `expected_validation_outcomes.csv` covers every request, batch item and response case |
| Ledger `record_ref` | case id in P04 |
| Quality-mix precedence | rule (count / percentage / record_positions) > field > entity > dataset > profile |
| Order of work | anomalies, recalculate derived fields, bad defects |
| Rule evaluation | only when every field the rule uses is valid |
| Validity rate | valid / total |
| Timestamps | UTC, `YYYY-MM-DDThh:mm:ssZ` |
| Fictional data | emails on `example.test` |
| Running API | not needed (FAQ Q27) |
| Reproducibility | same config + seed + generator version = identical files; hashes in manifest |
