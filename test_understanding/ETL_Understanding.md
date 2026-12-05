# SynthForge: Relational ETL (retail_orders), reference tables

Source: `docs/Data and FAQs/UC08_SynthForge_Sample_Data/SynthForge_Sample_Data/` (packs P01 and P02).
Only terms that exist in the provided files.

## 1. Schema `retail_orders` (P01 and P02, `retail_orders.canonical.json`, also `retail_orders.sql`)

| Entity | Primary key | Field | Type | Constraints |
|---|---|---|---|---|
| suppliers | supplier_id | supplier_id | string | required, `^SUP-[0-9]{3}$` |
| | | supplier_name | string | required, length 1-60 |
| | | country_code | category | required, US GB IN DE FR SG AU |
| | | website | url | optional, max 120 |
| products | sku | sku | string | required, `^[A-Z]{3}-[0-9]{4}$` |
| | | product_name | string | required, length 1-60 |
| | | category | category | required, HOME GARDEN TOOLS KIDS OUTDOOR |
| | | unit_price | decimal | required, 0.5-999.99, scale 2 |
| | | supplier_id | string | optional, `^SUP-[0-9]{3}$` |
| | | is_discontinued | boolean | required, default false |
| customers | customer_id | customer_id | uuid | required |
| | | customer_no | integer | required, unique, 100001-999999 |
| | | full_name | string | required, length 1-80, `^[A-Za-z][A-Za-z .'-]*$` |
| | | email | email | required, unique, max 120 |
| | | country_code | category | required, same enum as suppliers |
| | | signup_date | date | required, 2024-01-01 to 2026-11-20 |
| | | is_active | boolean | required, default true |
| loyalty_accounts | account_id | account_id | string | required, `^LOY-[0-9]{6}$` |
| | | customer_id | uuid | required, unique |
| | | tier | category | required, BRONZE SILVER GOLD PLATINUM |
| | | points_balance | integer | required, 0-250000 |
| | | opened_on | date | required, 2024-01-01 to 2026-11-20 |
| orders | order_id | order_id | uuid | required |
| | | customer_id | uuid | required |
| | | order_date | date | required, 2026-01-01 to 2026-12-31 |
| | | status | category | required, NEW PAID SHIPPED DELIVERED CANCELLED |
| | | shipped_date | date | optional, 2026-01-01 to 2026-12-31 |
| | | currency | category | required, USD EUR GBP |
| | | total_amount | decimal | required, 0-99999.99, scale 2 |
| order_items | (order_id, line_no) | order_id | uuid | required |
| | | line_no | integer | required, 1-50 |
| | | sku | string | required, `^[A-Z]{3}-[0-9]{4}$` |
| | | quantity | integer | required, 1-20 |
| | | unit_price | decimal | required, 0.5-999.99, scale 2 |
| | | line_total | decimal | required, 0-19999.8, scale 2 |

Other schema keys: `semantic_type` (person.full_name, person.email, company.name, product.name), `description`, `default`.

## 2. Relationships and rules

| ID | Parent | Child | Cardinality | Optional parent |
|---|---|---|---|---|
| REL1 | suppliers | products | one_to_many | yes |
| REL2 | customers | loyalty_accounts | one_to_one | no |
| REL3 | customers | orders | one_to_many | no |
| REL4 | orders | order_items | one_to_many | no |
| REL5 | products (sku) | order_items (sku) | one_to_many | no |

| Rule | Entity | Type | Definition |
|---|---|---|---|
| R01 | order_items | derived_product | line_total = quantity x unit_price |
| R02 | orders | derived_sum (REL4) | total_amount = sum of order's line_total |
| R03 | orders | conditional_required | shipped_date required when status in SHIPPED, DELIVERED; otherwise must be empty |
| R04 | orders | compare | shipped_date >= order_date |

Rule types in the field dictionary: derived_product, derived_sum, conditional_required, compare, max_duration_minutes, min_age.

## 3. Generation config (`input/generation_config.json`)

| Key | P01 | P02 |
|---|---|---|
| config_id | P01-retail-orders-valid | P02-retail-orders-mixed-quality |
| config_version | 1.0.0 | 1.0.0 |
| schema | canonical_json (also `.sql`) | same |
| seed | 20261125 | same |
| volume | suppliers 6, products 20, customers 40, loyalty_accounts (REL2, per_parent_probability 0.6), orders 80, order_items (REL4, per_parent 1-4) | same |
| date_range | orders.order_date 2026-06-01 to 2026-11-20 | same |
| distributions | see below | same |
| profile | valid | mixed_quality |
| quality_mix | none | dataset bad 8 / anomaly 0; customers bad 10; orders bad 12; order_items anomaly 2 |
| defects | none | D01-D20, A01 (see below) |
| anomaly_checks | none | outlier on order_items.quantity, method iqr, k 3 |
| defect_options | none | defects_per_row 1; apply_order: anomalies, recalculate derived fields, bad defects |
| outputs.formats | csv, json, jsonl, xml, sql_insert, parquet, xlsx | csv, json, xlsx |
| record counts | 362 | 364 |

Other top-level keys in the field dictionary: `mode` (dataset, pipeline, api), `boundary_cases[]`, `pipeline`, `api`.

**Distributions (both packs):**

| Field | Type | Setting |
|---|---|---|
| customers.customer_no | sequential | start 100001, step 1 |
| customers.country_code | weighted | US 30, GB 20, IN 20, DE 10, FR 8, SG 7, AU 5 |
| suppliers.country_code | weighted | US 2, DE 1, IN 1, GB 1 |
| products.category | weighted | HOME 30, GARDEN 20, TOOLS 25, KIDS 15, OUTDOOR 10 |
| products.unit_price | normal | mean 45, stddev 30, min 1.5, max 180 |
| products.supplier_id | optional_parent (REL1) | null_rate 0.15 |
| loyalty_accounts.tier | weighted | BRONZE 50, SILVER 30, GOLD 15, PLATINUM 5 |
| orders.status | weighted | NEW 10, PAID 15, SHIPPED 20, DELIVERED 45, CANCELLED 10 |
| orders.currency | weighted | USD 70, EUR 20, GBP 10 |
| order_items.quantity | skewed | min 1, max 4, decay 0.55 |

Distribution types available: uniform, normal, weighted, sequential, skewed, optional_parent.

## 4. Profiles (`02_generation_config/profiles/`)

| profile_id | bad_pct | anomaly_pct | boundary_valid_pct | Other settings | Used by |
|---|---|---|---|---|---|
| valid | 0 | 0 | 0 | no defects | P01 |
| boundary | 30 | 0 | 30 | defect_mode just_outside | P05 |
| negative | 60 | 0 | 0 | includes MISSING_FIELD | P04 |
| mixed_quality | 8 | 2 | 0 | 14 defect types, weight 1 each | P02 |
| sparse | 0 | 0 | 0 | optional_field_null_rate 0.7 | |
| high_volume | 1 | 0.5 | 0 | rows_per_entity 1000000; streaming writer; split every 100000 rows; csv, parquet, jsonl | |
| anomaly_rich | 3 | 15 | 0 | volume spike, distribution shift, timestamp gap, value outlier, late event, duplicate record, missing batch | P03 |
| schema_drift | 0 | 0 | 0 | drift: rename_field, add_optional_field, remove_field, change_type | P03 |
| custom | `<0-100>` | `<0-100>` | `<0-100>` | template to copy | |

## 5. Defects and anomalies (`defect_catalog.json`)

| defect_id | class | compatible types | targeting | parameters | expected_check |
|---|---|---|---|---|---|
| NULL_VALUE | bad | all | field | none | required |
| BLANK_VALUE | bad | string, text, category, email, url | field | value `"   "` | required |
| MISSING_FIELD | bad | all (JSON, JSONL, XML only) | field | none | required |
| INVALID_TYPE | bad | integer, decimal, boolean, date, timestamp, uuid, email, url | field | variants per type | type |
| MALFORMED_DATE | bad | date, timestamp | field | variants per type | type |
| OUT_OF_RANGE | bad | integer, decimal, date, timestamp, array (item count) | field | mode: far / just_outside; side: above / below | range (array_size for arrays) |
| EXCESSIVE_LENGTH | bad | string, text | field | extra (15) | length |
| ILLEGAL_CHARACTERS | bad | string with a pattern | field | chars (`<>`) | pattern |
| INVALID_ENUM | bad | category, array of category | field | value (`UNKNOWN`) | enum |
| DUPLICATE_RECORD | bad | entity | entity | none | duplicate_record |
| DUPLICATE_KEY | bad | entity with a primary key | entity | none | primary_key_unique |
| BROKEN_FOREIGN_KEY | bad | foreign key field | field + relationship | none | referential_integrity |
| ORPHAN_RECORD | bad | relationship | relationship | none | referential_integrity (parent removal logged as `none`) |
| INCONSISTENT_FIELD_COMBINATION | bad | cross-field or derived rule | rule | none | rule:<rule_id> |
| LATE_OR_OUT_OF_ORDER_EVENT | bad | event stream | record + batch | to_batch | late_arrival |
| MISSING_BATCH | bad | event stream | batch | none | checkpoint_continuity |
| SCHEMA_DRIFT | bad | event stream | batch range | to_schema | schema_conformance |
| TIMESTAMP_GAP | **anomaly** | event stream | batch | gap_minutes (40) | timestamp_continuity |
| VOLUME_SPIKE | **anomaly** | event stream or entity | batch | multiplier (4) | volume_profile |
| DISTRIBUTION_SHIFT | **anomaly** | numeric or category field | field + batch | mean, stddev | distribution_drift |
| VALUE_OUTLIER | **anomaly** | integer, decimal | field | min, max (18, 20) | outlier |
| BOUNDARY_VALUE | **boundary_valid** | any constrained field or rule | field or rule | side: min / max / min_length / max_length / max_items / rule_edge / value | none |

Classes: `bad` (must fail), `anomaly` (valid, flagged), `boundary_valid` (valid, not flagged).
Rows 15 to 19 (LATE to DISTRIBUTION_SHIFT) are pipeline types, not used by P01/P02.

**Used in P02:** NULL_VALUE, BLANK_VALUE, INVALID_TYPE, MALFORMED_DATE, OUT_OF_RANGE, EXCESSIVE_LENGTH, ILLEGAL_CHARACTERS, INVALID_ENUM, DUPLICATE_RECORD, DUPLICATE_KEY, BROKEN_FOREIGN_KEY, ORPHAN_RECORD, INCONSISTENT_FIELD_COMBINATION, VALUE_OUTLIER. **P01:** none.

**Defect rules used in P02 (`defects[]` in the config):**

| ID | defect_id | Target | How many | Params |
|---|---|---|---|---|
| D01 | NULL_VALUE | customers.full_name | weight 1 | |
| D02 | INVALID_TYPE | customers.email | weight 1 | |
| D03 | ILLEGAL_CHARACTERS | customers.full_name | weight 1 | chars `<>` |
| D04 | DUPLICATE_RECORD | customers | weight 1 | |
| D05 | EXCESSIVE_LENGTH | products.product_name | weight 1 | extra 15 |
| D06 | OUT_OF_RANGE | products.unit_price | weight 1 | mode far, side above |
| D07 | BLANK_VALUE | loyalty_accounts.tier | weight 1 | |
| D08 | OUT_OF_RANGE | loyalty_accounts.points_balance | weight 1 | mode far, side above |
| D09 | BROKEN_FOREIGN_KEY | orders.customer_id (REL3) | count 2 | |
| D10 | ORPHAN_RECORD | REL3 | count 1 | removes a customer |
| D11 | MALFORMED_DATE | orders.order_date | weight 1 | |
| D12 | INVALID_ENUM | orders.status | weight 1 | value ON_HOLD |
| D13 | INCONSISTENT_FIELD_COMBINATION | orders, rule R02 | weight 1 | |
| D14 | INCONSISTENT_FIELD_COMBINATION | orders, rule R03 | weight 1 | |
| D15 | INCONSISTENT_FIELD_COMBINATION | orders, rule R04 | weight 1 | |
| D16 | INVALID_TYPE | order_items.quantity | record_positions [1, 50] | |
| D17 | OUT_OF_RANGE | order_items.quantity | percentage 2 | mode far |
| D18 | INCONSISTENT_FIELD_COMBINATION | order_items, rule R01 | weight 2 | |
| D19 | DUPLICATE_KEY | order_items | weight 1 | |
| D20 | BROKEN_FOREIGN_KEY | order_items.sku (REL5) | weight 1 | |
| A01 | VALUE_OUTLIER | order_items.quantity | weight 1 | min 18, max 20 |

Ways to target rows: `weight`, `count`, `percentage`, `record_positions`, `rule`, `relationship`.

## 6. Outputs

| Output | P01 | P02 |
|---|---|---|
| data/<format>/<entity>.<ext> | 7 formats | csv, json, xlsx |
| anomaly_ledger.csv | empty | 38 rows |
| manifest.json | yes | yes |
| quality_report.json / .md | yes | yes |
| expected_results.json | yes | yes |
| records | 362 (order_items 193) | 364 (order_items 195) |
| bad rows / anomalies | 0 / 0 | 33 / 4 |
| validity rate | 1.0 | 0.9093 (331/364) |

**Ledger columns:** ledger_id, pack_id, config_rule_id, case_class, defect_id, entity, record_ref, record_position, field, original_value, injected_value, expected_check, notes (`<null>` = null, `<absent>` = removed key).

**Manifest keys:** manifest_version, pack_id, config_id, config_file, config_sha256, schema (id, version, file, sha256), seed, profile, generator (name, version), generated_at, record_counts, applied_rules, expected_quality, results, outputs[file_id, path, format, entity, records, bytes, sha256].

**Quality report sections:** summary, volume, quality_mix, defects_by_type, checks, referential_integrity, rule_conformance, outputs, reproducibility. Summary fields: status, total_records, valid_records, validity_rate, ledger_entries, deliberate_failures_expected, checks_failed_or_flagged, missed_defects, unexplained_findings.

**expected_results.json keys:** record_counts, quality_mix, defect_allocation, expected_failures_by_check, expected_rule_violations, expected_referential_integrity_violations.

## 7. Validator checks

| Check | Class | Meaning |
|---|---|---|
| required | failure | missing key, null, empty, whitespace-only |
| type | failure | cannot be parsed as declared type |
| enum | failure | not in allowed list |
| pattern | failure | fails field pattern |
| length | failure | shorter than min_length or longer than max_length |
| range | failure | outside min / max |
| array_size | failure | fewer than min_items or more than max_items |
| unique | failure | repeated value in a unique non-key field |
| primary_key_unique | failure | key reused by a different record |
| duplicate_record | failure | exact copy of an earlier record |
| referential_integrity | failure | foreign key has no parent |
| cardinality | failure | second child in a one-to-one relationship |
| rule:Rxx | failure | cross-field or derived rule broken |
| unknown_field | failure | field not in schema |
| outlier | flag | outside Q1 - k*IQR, Q3 + k*IQR |

(Pipeline-only checks: schema_conformance, late_arrival, checkpoint_continuity, volume_profile, distribution_drift, timestamp_continuity.)

## 8. Conventions

| Topic | Convention |
|---|---|
| Quality-mix precedence | rule (count / percentage / record_positions) > field > entity > dataset > profile |
| Table budget | round_half_up(rows x pct / 100); 8% of 6 suppliers = 0 |
| Weighted rules | share the budget left after explicit count / percentage / positions (largest remainder) |
| Defects per row | 1 |
| Order of work | anomalies, recalculate derived fields, bad defects |
| Validity rate | valid / total; anomaly and boundary rows count as valid |
| Rule evaluation | only when every field the rule uses is valid |
| Dates / timestamps | `YYYY-MM-DD` / `YYYY-MM-DDThh:mm:ssZ` (UTC) |
| Decimals | fixed scale in text, number in JSON, decimal128 in Parquet |
| Null in CSV | empty cell (blank spaces is a different value) |
| SQL INSERT | one file, parent tables first |
| XLSX | one sheet per entity |
| Parquet and SQL INSERT | valid data only (typed columns cannot hold bad values) |
| Fictional data | emails `example.test`, websites `example.com`, phones `+1-555-0100` to `+1-555-0199` |
| Reproducibility | same config + seed + generator version = identical files; hashes in manifest |
