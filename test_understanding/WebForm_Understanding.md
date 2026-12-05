# SynthForge: Web form (event_registration), boundary profile, reference tables

Source: `docs/Data and FAQs/UC08_SynthForge_Sample_Data/SynthForge_Sample_Data/` (pack P05).
Only terms that exist in the provided files.

## 1. Schema `event_registration` (P05, `event_registration.canonical.json`, also `.data_dictionary.csv` + `.template.csv`)

Entity `registrations` (one row per submitted form), primary key `registration_id`.

| Field | Type | Constraints |
|---|---|---|
| registration_id | string | required, `^REG-[0-9]{6}$` |
| first_name | string | required, length 1-40, `^[A-Za-z][A-Za-z .'-]*$` |
| last_name | string | required, length 1-40, same pattern |
| email | email | required, unique, max 100 |
| phone | string | optional, `^\+1-555-01[0-9]{2}$` |
| date_of_birth | date | required, 1940-01-01 to 2010-12-31, rule R03 |
| attendee_type | category | required, STUDENT PROFESSIONAL SPEAKER, drives R01, R02 |
| company | string | optional, length 1-80, rule R01 |
| student_id | string | optional, `^STU-[0-9]{5}$`, rule R02 |
| website | url | optional, max 120 |
| sessions | array of category | required, items S1 S2 S3 S4 S5 S6, min_items 1, max_items 3, `csv_delimiter` `\|` |
| dietary_requirement | category | optional, NONE VEGETARIAN VEGAN HALAL KOSHER GLUTEN_FREE, default NONE |
| consent_marketing | boolean | required |
| comments | text | optional, max 500 |
| submitted_at | timestamp | required, 2026-09-01T00:00:00Z to 2026-12-10T23:59:59Z, rule R04 |
| event_date | date | required, 2026-12-01 to 2026-12-31 |

**CSV import format (`web_form/`):** `data_dictionary.csv` describes the columns, `template.csv` is the header row plus 3 sample rows (REG-000001 to REG-000003).

| Data dictionary column | Canonical key |
|---|---|
| field_name | name |
| data_type | type |
| required, unique | required, unique |
| min_length, max_length | min_length, max_length |
| min_value, max_value | min, max |
| pattern | pattern |
| allowed_values (`A\|B\|C`) | enum (for `sessions`: items.enum) |
| array_min_items, array_max_items | min_items, max_items |
| csv_delimiter | csv_delimiter |
| default | default |
| rules (e.g. `R01, R02`) | rules[] that use the field |
| description | description |

Data dictionary rows for `sessions`: data_type `array`, allowed_values `S1|S2|S3|S4|S5|S6`, array_min_items 1, array_max_items 3, csv_delimiter `|`.

Template CSV columns (16, same order as the field table): registration_id, first_name, last_name, email, phone, date_of_birth, attendee_type, company, student_id, website, sessions, dietary_requirement, consent_marketing, comments, submitted_at, event_date.

Template sample rows: REG-000001 PROFESSIONAL `S1|S4`; REG-000002 STUDENT (student_id STU-48213, no company) `S2`; REG-000003 SPEAKER `S3|S5|S6`.

Canonical `fields[].type` values: integer, decimal, boolean, string, text, date, timestamp, uuid, email, url, category, array, object. Other schema keys: `semantic_type`, `description`, `default`, `items`.

## 2. Relationships and rules

Relationships: none (`relationships: []`).

| Rule | Entity | Type | Definition |
|---|---|---|---|
| R01 | registrations | conditional_required | `company` required when attendee_type in PROFESSIONAL, SPEAKER; otherwise may_be_empty |
| R02 | registrations | conditional_required | `student_id` required when attendee_type in STUDENT; otherwise must_be_empty |
| R03 | registrations | min_age | `date_of_birth`, reference `event_date`, years 16 |
| R04 | registrations | compare | `submitted_at` <= `event_date` (compared by date) |

Rule types in the field dictionary: derived_product, derived_sum, conditional_required, compare, max_duration_minutes, min_age.

## 3. Generation config (`input/generation_config.json`)

| Key | P05 |
|---|---|
| config_id | P05-event-registration-boundary |
| config_version | 1.0.0 |
| mode | dataset |
| schema | `01_schemas/web_form/event_registration.canonical.json`, format canonical_json, also_available_as data_dictionary.csv + template.csv |
| seed | 20261210 |
| profile / profile_file | boundary / `02_generation_config/profiles/boundary.json` |
| volume | registrations 30 |
| event_date (top-level key) | 2026-12-10 |
| date_range | not present in P05's config (verified); `event_date` is used instead |
| quality_mix | dataset: bad_pct 30, boundary_valid_pct 30 |
| defects | D01-D09 (see 5) |
| boundary_cases | BV01-BV09 (see 5) |
| outputs.formats | csv, json, xlsx; file_naming `data/<format>/registrations.<ext>` |
| record counts | 30 |

**Distributions:**

| Field | Type | Setting |
|---|---|---|
| attendee_type | weighted | STUDENT 35, PROFESSIONAL 50, SPEAKER 15 |
| dietary_requirement | weighted | "" (empty) 20, NONE 40, VEGETARIAN 15, VEGAN 8, HALAL 7, KOSHER 3, GLUTEN_FREE 7 |

`boundary_cases[]` entry: `id`, `target` (entity, field), `params.side` (and `rule` or `value`).

## 4. Profiles (`02_generation_config/profiles/`)

| profile_id | bad_pct | anomaly_pct | boundary_valid_pct | Other settings | Used by |
|---|---|---|---|---|---|
| boundary | 30 | 0 | 30 | defect_mode just_outside; suggested: BOUNDARY_VALUE, EXCESSIVE_LENGTH (extra 1), OUT_OF_RANGE (just_outside), INCONSISTENT_FIELD_COMBINATION, weight 1 each | P05 |
| valid | 0 | 0 | 0 | no defects | P01 |
| negative | 60 | 0 | 0 | MISSING_FIELD, NULL_VALUE, INVALID_TYPE, MALFORMED_DATE, OUT_OF_RANGE, EXCESSIVE_LENGTH, ILLEGAL_CHARACTERS, INVALID_ENUM, INCONSISTENT_FIELD_COMBINATION | P04 |
| sparse | 0 | 0 | 0 | optional_field_null_rate 0.7 | no pack |

## 5. Defects and anomalies (`defect_catalog.json`)

| defect_id | class | compatible types | targeting | parameters | expected_check |
|---|---|---|---|---|---|
| BOUNDARY_VALUE | **boundary_valid** | any constrained field or rule | field or rule | side: min / max / min_length / max_length / max_items / rule_edge / value | none |
| EXCESSIVE_LENGTH | bad | string, text | field | extra | length |
| OUT_OF_RANGE | bad | integer, decimal, date, timestamp, array (item count) | field | mode: far / just_outside; side: above / below | range (array_size for arrays) |
| INCONSISTENT_FIELD_COMBINATION | bad | cross-field or derived rule | rule | none | rule:<rule_id> |
| INVALID_ENUM | bad | category, array of category | field | value | enum |
| BLANK_VALUE | bad | string, text, category, email, url | field | value `"   "` | required |

BOUNDARY_VALUE description: valid value exactly at a limit, proves limits are inclusive; example `comments` with exactly 500 characters; outcome: row must pass every check.

Classes: `bad` (must fail), `anomaly` (valid, flagged), `boundary_valid` (valid, not flagged).

**Boundary cases in P05 (`boundary_cases[]`):**

| ID | Field | side | Value written (ledger) | Ledger notes |
|---|---|---|---|---|
| BV01 | first_name | min_length | `Y` (REG-000013) | min_length = 1 |
| BV02 | last_name | max_length | 40 chars (REG-000015) | max_length = 40 |
| BV03 | comments | max_length | 500 chars (REG-000021) | max_length = 500 |
| BV04 | sessions | max_items | `["S1", "S2", "S3"]` (REG-000014) | max_items = 3 |
| BV05 | date_of_birth | rule_edge, rule R03 | 2010-12-10 (REG-000016) | age exactly 16 on event_date |
| BV06 | date_of_birth | min | 1940-01-01 (REG-000027) | min = 1940-01-01 |
| BV07 | submitted_at | rule_edge, rule R04 | 2026-12-10T23:59:59Z (REG-000003) | same calendar day as event_date, also field maximum |
| BV08 | company | max_length | 80 chars (REG-000024) | max_length = 80 |
| BV09 | phone | value `+1-555-0100` | +1-555-0100 (REG-000019) | value = +1-555-0100 |

**Defect rules in P05 (`defects[]`, each `count` 1):**

| ID | defect_id | Target | Params | Ledger value | expected_check |
|---|---|---|---|---|---|
| D01 | EXCESSIVE_LENGTH | registrations.comments | extra 1 | 501 chars (REG-000025) | length |
| D02 | EXCESSIVE_LENGTH | registrations.first_name | extra 1 | 41 chars (REG-000010) | length |
| D03 | OUT_OF_RANGE | registrations.date_of_birth | mode just_outside, side below | 1939-12-31 (REG-000018) | range |
| D04 | OUT_OF_RANGE | registrations.sessions | mode just_outside, side above | `["S1", "S2", "S3", "S4"]` (REG-000020) | array_size |
| D05 | INCONSISTENT_FIELD_COMBINATION | rule R03 | | date_of_birth 2010-12-11 (REG-000012) | rule:R03 |
| D06 | INCONSISTENT_FIELD_COMBINATION | rule R01 | | company `<null>` (REG-000002) | rule:R01 |
| D07 | INCONSISTENT_FIELD_COMBINATION | rule R02 | | student_id `<null>` (REG-000004) | rule:R02 |
| D08 | INVALID_ENUM | registrations.attendee_type | value `Student` | `Student` (REG-000017) | enum |
| D09 | BLANK_VALUE | registrations.last_name | | `   ` (REG-000023) | required |

No anomaly rules (anomaly_pct 0, anomaly_checks none).

## 6. Outputs

| Output | P05 |
|---|---|
| data/<format>/registrations.<ext> | csv, json, xlsx (30 records each) |
| anomaly_ledger.csv | 18 rows (9 boundary_valid, 9 bad) |
| manifest.json | yes |
| quality_report.json / .md | yes |
| expected_results.json | yes |
| records | 30 (registrations) |
| bad rows / anomalies / boundary_valid rows | 9 / 0 / 9 |
| valid records | 21 |
| validity rate | 0.7 |
| status | PASS (findings 9, missed 0, unexplained 0) |

**Ledger columns:** ledger_id, pack_id, config_rule_id, case_class, defect_id, entity, record_ref, record_position, field, original_value, injected_value, expected_check, notes (`<null>` = null, `<absent>` = removed key).

**Boundary_valid rows in ledger:** L0001-L0009, config_rule_id BV01-BV09, case_class `boundary_valid`, defect_id BOUNDARY_VALUE, expected_check `none`, notes end with "must pass". Bad rows: L0010-L0018, config_rule_id D01-D09, case_class `bad`.

**Boundary rows in reports:** `boundary_valid_rows` 9 in expected_results and quality_report quality_mix; defects_by_type BOUNDARY_VALUE requested 9, injected 0, detected 0; not in expected_failures_by_check.

**Format of `sessions`:** CSV `S1|S4`; JSON list (`["S4"]`). Empty `dietary_requirement` in CSV is an empty cell, in JSON `null`.

**Manifest keys:** manifest_version, pack_id, config_id, config_file, config_sha256, schema (id, version, file, sha256), seed, profile, generator (name synthforge-reference-sample-builder, version 1.0.0), generated_at, record_counts, applied_rules (D01-D09, BV01-BV09), expected_quality (validity_rate registrations 0.7, deliberate_findings 9), results (status, validity_rate, findings), outputs[file_id, path, format, entity, records, bytes, sha256] (F001 csv, F002 json, F003 xlsx, F004 ledger 18, F005 quality_report.json, F006 quality_report.md).

**Quality report sections:** summary, volume, quality_mix, defects_by_type, checks, rule_conformance, outputs, reproducibility (.md also lists these; referential_integrity not shown in .md). Summary fields: status, total_records, valid_records, validity_rate, ledger_entries, deliberate_failures_expected, checks_failed_or_flagged, missed_defects, unexplained_findings.

**expected_results.json keys:** record_counts, quality_mix, defect_allocation, expected_failures_by_check, expected_rule_violations (R01 1, R02 1, R03 1, R04 0), expected_referential_integrity_violations (empty).

## 7. Validator checks (as used in P05)

| Check | Class | Meaning | P05 expected |
|---|---|---|---|
| required | failure | missing key, null, empty, whitespace-only | 1 (D09) |
| enum | failure | value (or array item) not in allowed list | 1 (D08) |
| length | failure | shorter than min_length or longer than max_length | 2 (D01, D02) |
| range | failure | outside min / max | 1 (D03) |
| array_size | failure | fewer than min_items or more than max_items | 1 (D04) |
| rule:R01 | failure | company missing for PROFESSIONAL / SPEAKER | 1 (D06) |
| rule:R02 | failure | student_id missing for STUDENT or present otherwise | 1 (D07) |
| rule:R03 | failure | younger than 16 on event_date | 1 (D05) |
| rule:R04 | failure | submitted_at date after event_date | 0 |

Total 9 findings. Boundary_valid rows: no check may fire (`none`).

## 8. Conventions

| Topic | Convention |
|---|---|
| Boundary values | inclusive: exactly at the limit passes (length 1, 40, 80, 500; 3 items; min 1940-01-01) |
| Arrays in CSV | joined with the field's `csv_delimiter` (`S1\|S4`); JSON uses a list |
| Array size | checked by `array_size` (min_items 1, max_items 3) |
| R03 min_age edge | age exactly 16 on `event_date` passes (BV05, DOB 2010-12-10 for event 2026-12-10); 16 minus one day fails (D05, DOB 2010-12-11) |
| R04 compare edge | timestamp compared with date by date; same day passes (BV07) |
| Conditional rules | R01 otherwise may_be_empty; R02 otherwise must_be_empty |
| Rule evaluation | only when every field the rule uses is valid |
| Findings | root cause only; one defect per record, one finding per defect |
| Quality-mix precedence | rule (count / percentage / record_positions) > field > entity > dataset > profile |
| Table budget | round_half_up(rows x pct / 100); 30% of 30 = 9 bad rows and 9 boundary_valid rows |
| Validity rate | valid / total; anomaly and boundary rows count as valid (21/30 = 0.7) |
| Dates / timestamps | `YYYY-MM-DD` / `YYYY-MM-DDThh:mm:ssZ` (UTC) |
| Booleans | `true` / `false` |
| Null in CSV | empty cell (blank spaces is a different value, treated as missing for required fields) |
| XLSX | one sheet per entity |
| Fictional data | emails `example.test`, websites `example.com`, phones `+1-555-0100` to `+1-555-0199` |
| Reproducibility | same config + seed + generator version = identical files; hashes in manifest |
| Validator treating limits as exclusive | wrong (flags boundary_valid rows) |
| XLSX date storage | dates and timestamps are numeric Excel serials with date formats (`yyyy-mm-dd`, `yyyy-mm-dd h:mm:ss`); text cells only in the header row (verified on P05) |
| Bad rows in CSV / JSON | ledger value is written as-is: NULL = empty CSV cell / JSON `null` (L0015, L0016); blank = `"   "` (L0018); array = `S1\|S2\|S3\|S4` in CSV, list in JSON (L0013); bad enum `Student` (L0017) |
