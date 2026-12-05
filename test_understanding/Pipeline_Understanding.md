# SynthForge: Pipeline mode (shipment_events), pack P03

Source: `docs/Data and FAQs/UC08_SynthForge_Sample_Data/SynthForge_Sample_Data/` (pack P03_shipment_events_pipeline).
Only terms that exist in the provided files.

## 1. Schema `shipment_events` (`shipment_event.v1.canonical.json`, `v2.canonical.json`, also `.schema.json`)

Entity `shipment_events`, primary key `event_id`. Relationships: none.

| Field | Type | v1 (1.0.0) constraints | v2 (2.0.0) |
|---|---|---|---|
| event_id | uuid | required | same |
| shipment_id | string | required, `^SHP-[0-9]{8}$` | same |
| event_type | category | required, PICKED_UP IN_TRANSIT OUT_FOR_DELIVERY DELIVERED EXCEPTION | same |
| event_time | timestamp | required, 2026-01-01T00:00:00Z to 2026-12-31T23:59:59Z | same |
| ingest_time | timestamp | required, same range, delivery field | same |
| sequence_no | integer | required, 1-50 | same |
| carrier_code | category | required, CX1 CX2 CX3 CX4 | same |
| weight_kg | decimal | required, 0.1-70.0, scale 1 | removed |
| weight_grams | integer | not in v1 | required, 100-70000 (replaces weight_kg) |
| location | object | required | same |
| location.city | string | required, length 1-40, `^[A-Za-z][A-Za-z .'-]*$` | same |
| location.country_code | category | required, US GB IN DE FR SG AU | same |
| location.lat | decimal | required, -90 to 90, scale 4 | same |
| location.lon | decimal | required, -180 to 180, scale 4 | same |
| tags | array of category | optional, items FRAGILE PRIORITY RETURN OVERSIZE, min_items 0, max_items 4 | same |
| temperature_c | decimal | not in v1 | optional, -30 to 60, scale 1 (new) |
| checkpoint_id | string | required, `^CP-[0-9]{6}$`, delivery field | same |
| schema_version | category | required, enum `1.0.0` | enum `2.0.0` |

**v1 vs v2 diff**

| Item | v1 | v2 |
|---|---|---|
| schema_version | 1.0.0 | 2.0.0 |
| weight_kg (decimal kg) | present | renamed to weight_grams (integer grams) |
| temperature_c | absent | new optional |
| schema_version enum | 1.0.0 | 2.0.0 |
| Everything else (incl. stream block, R01) | | unchanged |

**`stream` settings (identical in v1 and v2)**

| Key | Value |
|---|---|
| event_key | event_id |
| event_time_field | event_time |
| ingest_time_field | ingest_time |
| checkpoint_field | checkpoint_id |
| schema_version_field | schema_version |
| delivery_fields | ingest_time, checkpoint_id |

## 2. Relationships and rules

Relationships: none.

| Rule | Entity | Type | Definition |
|---|---|---|---|
| R01 | shipment_events | compare | ingest_time >= event_time ("An event cannot be received before it happened.") |

## 3. Generation config (`input/generation_config.json`)

| Key | P03 |
|---|---|
| config_id | P03-shipment-events-pipeline |
| config_version | 1.0.0 |
| mode | pipeline |
| schema | `01_schemas/event_pipeline/shipment_event.v1.canonical.json` (canonical_json; also `.schema.json`) |
| seed | 20261124 |
| profile | anomaly_rich (`02_generation_config/profiles/anomaly_rich.json`) |
| outputs.formats | jsonl |
| record count | 565 |

**`pipeline` block**

| Key | Value |
|---|---|
| stream | shipment_events |
| start | 2026-11-24T00:00:00Z |
| batches | 12 |
| batch_minutes | 60 |
| events_per_batch | 40 |
| events_minute_window | [0, 50] |
| shipments | 60 |
| allowed_lateness_minutes | 60 |
| checkpoint_start | 101 |
| partitioning | `ingest_date=YYYY-MM-DD/hour=HH/part-00000.jsonl` |
| checkpoint_log | `_checkpoints.jsonl` |

Volume (report): "12 batches x ~40 events", generated 565. Date range: not set separately (batch window 2026-11-24T00:00:00Z to 2026-11-24T12:00:00Z; schema range 2026-01-01 to 2026-12-31).

**Distributions**

| Field | Type | Setting |
|---|---|---|
| event_type | weighted | PICKED_UP 15, IN_TRANSIT 45, OUT_FOR_DELIVERY 20, DELIVERED 17, EXCEPTION 3 |
| carrier_code | weighted | CX1 40, CX2 30, CX3 20, CX4 10 |
| weight_kg | normal | mean 6, stddev 1.5, min 0.1, max 70 |
| tags.count | weighted | 0: 50, 1: 35, 2: 15 |
| ingest_delay_seconds | uniform | min 5, max 540 |

`quality_mix` in config: note only ("Pipeline defects are set by explicit counts and batch targets below."). Profile default: bad_pct 3, anomaly_pct 15.

## 4. Profiles (`02_generation_config/profiles/`)

| profile_id | bad_pct | anomaly_pct | Settings | Used by |
|---|---|---|---|---|
| anomaly_rich | 3 | 15 | suggested: VOLUME_SPIKE, DISTRIBUTION_SHIFT, TIMESTAMP_GAP, VALUE_OUTLIER, LATE_OR_OUT_OF_ORDER_EVENT, DUPLICATE_RECORD, MISSING_BATCH (weight 1 each) | P03 |
| schema_drift | 0 | 0 | drift: from_batch "configurable"; change_types rename_field, add_optional_field, remove_field, change_type; suggested SCHEMA_DRIFT | P03 (named in profile notes; config `profile` field is anomaly_rich) |
| high_volume | 1 | 0.5 | rows_per_entity 1000000; streaming writer, split every 100000 rows; csv, parquet, jsonl; suggested NULL_VALUE, DUPLICATE_RECORD, VOLUME_SPIKE | none (not shipped as data) |

## 5. Defects and anomalies (`defect_catalog.json`)

| defect_id | class | targeting | parameters | expected_check |
|---|---|---|---|---|
| LATE_OR_OUT_OF_ORDER_EVENT | bad | record + batch | to_batch | late_arrival |
| MISSING_BATCH | bad | batch | none | checkpoint_continuity |
| SCHEMA_DRIFT | bad | batch range | to_schema | schema_conformance |
| DUPLICATE_RECORD | bad | entity | none | duplicate_record (in pipelines re-delivered later with new ingest_time, checkpoint_id) |
| TIMESTAMP_GAP | **anomaly** | batch | gap_minutes (40) | timestamp_continuity |
| VOLUME_SPIKE | **anomaly** | batch | multiplier (4) | volume_profile |
| DISTRIBUTION_SHIFT | **anomaly** | field + batch | mean 24, stddev 2 | distribution_drift |

Also used in P03 (field-level bad types): INVALID_ENUM (enum), OUT_OF_RANGE (range), MALFORMED_DATE (type), MISSING_FIELD (required), INCONSISTENT_FIELD_COMBINATION (rule:R01), ILLEGAL_CHARACTERS (pattern).

**Defect rules used in P03 (`defects[]`)**

| ID | defect_id | Target | Count / rows | Params | Check |
|---|---|---|---|---|---|
| S01 | MISSING_BATCH | batch 5 | 1 | | checkpoint_continuity |
| S02 | SCHEMA_DRIFT | from_batch 10 | 80 | to_schema `shipment_event.v2.canonical.json`; changes: weight_kg renamed to weight_grams, new optional temperature_c | schema_conformance |
| S03 | VOLUME_SPIKE | batch 7 | 1 | multiplier 4 | volume_profile |
| S04 | TIMESTAMP_GAP | batch 8 | 1 | gap_minutes 40 | timestamp_continuity |
| S05 | DISTRIBUTION_SHIFT | batch 3, weight_kg | 1 | mean 24, stddev 2 | distribution_drift |
| S06 | DUPLICATE_RECORD | from_batches 0, 1, 2 to_batch 4 | count 4 | | duplicate_record |
| S07 | LATE_OR_OUT_OF_ORDER_EVENT | from_batches 1, 2 to_batch 6 | count 5 | | late_arrival |
| S08 | INVALID_ENUM | event_type, batches 0 1 2 4 6 9 | count 3 | value LOST | enum |
| S09 | OUT_OF_RANGE | weight_kg, batches 0 1 2 4 6 9 | count 2 | mode far | range |
| S10 | MALFORMED_DATE | event_time, batches 0 1 2 4 6 9 | count 2 | | type |
| S11 | MISSING_FIELD | shipment_id, batches 0 1 2 4 6 9 | count 2 | | required |
| S12 | INCONSISTENT_FIELD_COMBINATION | rule R01, batches 0 1 2 4 6 9 | count 2 | | rule:R01 |
| S13 | ILLEGAL_CHARACTERS | location.city, batches 0 1 2 4 6 9 | count 1 | chars `<>` | pattern |

Not used in P03: VALUE_OUTLIER (in profile suggestions only), NULL_VALUE and other entity/relationship defects.

**Batch conditions (README)**

| Batch (hour) | Checkpoint | Records | Condition | Finding |
|---|---|---|---|---|
| 3 | CP-000104 | 39 | weight_kg mean about 6 to about 24 | distribution_drift (flag) |
| 4 | CP-000105 | 46 | 4 events from batches 0 to 2 re-delivered | duplicate_record x4 |
| 5 | CP-000106 | none | never delivered (39 events lost) | checkpoint_continuity |
| 6 | CP-000107 | 46 | 5 events from batches 1 and 2 arrive 3 to 5 hours late | late_arrival x5 |
| 7 | CP-000108 | 156 | 4x normal volume | volume_profile (flag) |
| 8 | CP-000109 | 36 | no events in first 40 minutes | timestamp_continuity (flag) |
| 10, 11 | CP-000111, CP-000112 | 37, 43 | schema 2.0.0 | schema_conformance x80 |

Single-field and rule defects (S08 to S13, 12 events) sit in batches 0, 1, 2, 4, 6, 9.

## 6. Outputs

| Output | P03 |
|---|---|
| data/shipment_events/ingest_date=2026-11-24/hour=HH/part-00000.jsonl | 11 files (hours 00-04 and 06-11; hour=05 absent) |
| data/_checkpoints.jsonl | 11 lines |
| anomaly_ledger.csv | 105 rows |
| manifest.json | yes (15 outputs F001 to F015) |
| quality_report.json / .md | yes |
| expected_results.json | yes |
| records | 565 |
| bad rows / anomaly rows | 101 / 0 (4 batch-level anomalies/failures counted as findings) |
| validity rate | 0.8212 (464/565) |
| findings | 105 (deliberate_failures_expected 105, missed 0, unexplained 0) |

**Records per partition (manifest):** hour 00: 44, 01: 36, 02: 39, 03: 39, 04: 46, 06: 46, 07: 156, 08: 36, 09: 43, 10: 37, 11: 43.

**Partition file row (v1, hour=00):** `event_id, shipment_id, event_type, event_time, ingest_time, sequence_no, carrier_code, weight_kg, location{city, country_code, lat, lon}, tags[], checkpoint_id, schema_version`. Rows in arrival (`ingest_time`) order.
**Partition file row (v2, hour=10):** `weight_grams` (e.g. 9600) instead of `weight_kg`; adds `temperature_c` (e.g. 11.3); `schema_version` 2.0.0.

**`_checkpoints.jsonl` columns:** checkpoint_id, stream, window_start, window_end, record_count, file. Example: CP-000101, shipment_events, 2026-11-24T00:00:00Z to 2026-11-24T01:00:00Z, 44, `shipment_events/ingest_date=2026-11-24/hour=00/part-00000.jsonl`. Ids run CP-000101 to CP-000112 with CP-000106 absent.

**Ledger columns:** ledger_id, pack_id, config_rule_id, case_class, defect_id, entity, record_ref, record_position, field, original_value, injected_value, expected_check, notes (`<null>` = null, `<absent>` = removed key). In P03: `record_ref` = event_id, or checkpoint id for batch-level rows (L0001 CP-000106, L0002 CP-000108, L0003 CP-000109, L0004 CP-000104); `record_position` = `file:line`; `field` may be dotted (`location.city`).

| Ledger rows | Count |
|---|---|
| L0001 S01 MISSING_BATCH | 1 |
| L0002 S03, L0003 S04, L0004 S05 (anomaly) | 3 |
| S06 to S13 | 4, 5, 3, 2, 2, 2, 2, 1 (L0005 to L0025) |
| S02 SCHEMA_DRIFT (injected_value schema_version 2.0.0) | 80 |

**Manifest keys:** manifest_version, pack_id, config_id, config_file, config_sha256, schema (id, version 1.0.0, file, sha256), seed, profile, generator (synthforge-reference-sample-builder 1.0.0), generated_at, record_counts, applied_rules, expected_quality (validity_rate 0.8212, deliberate_findings 105), results (status PASS, validity_rate, findings), outputs[file_id, path, format, entity, records, bytes, sha256].

**Quality report keys:** summary, volume, quality_mix, defects_by_type, checks, referential_integrity (empty), rule_conformance (R01: expected 2, found 2), outputs, reproducibility, missed_defects, unexplained_findings, batch_findings. Summary fields: status, total_records, valid_records, validity_rate, ledger_entries, deliberate_failures_expected, checks_failed_or_flagged, missed_defects, unexplained_findings.

**`batch_findings` (columns check, ref, class, detail)**

| check | ref | class | detail |
|---|---|---|---|
| checkpoint_continuity | CP-000106 | fail | checkpoint CP-000106 missing between CP-000105 and CP-000107 |
| volume_profile | CP-000108 | flag | 156 records vs median 43 |
| distribution_drift | CP-000104 | flag | batch mean 23.7 kg vs median of batch means 6.1 kg |
| timestamp_continuity | CP-000109 | flag | no events between 2026-11-24T07:49:59Z and 2026-11-24T08:40:21Z |

**expected_results.json keys:** record_counts (565), quality_mix (generated_bad_rows 101, expected_valid_records 464), defect_allocation, expected_failures_by_check, expected_rule_violations (R01: 2), expected_referential_integrity_violations (empty).

**Nested formats (`04_format_examples/nested_shipment_events`, 6 valid v1 events)**

| File | How nesting is written |
|---|---|
| events.json / events.jsonl | `location` object, `tags` list |
| events.xml | `<location>` child elements; each tag an `<item>`; empty list `<tags/>` |
| events.parquet | `location` struct column; `tags` list<string>; decimals; UTC timestamps |
| events_flattened.csv / .xlsx | `location.city`, `location.country_code`, `location.lat`, `location.lon`; `tags` joined with `\|` |

P03 itself writes jsonl only.

## 7. Validator checks

| Check | Class | Expected count (P03) | Threshold / meaning |
|---|---|---|---|
| schema_conformance | failure | 80 | record uses a different schema version than expected (1.0.0); then checked against 2.0.0 |
| late_arrival | failure | 5 | `ingest_time - event_time` > allowed_lateness_minutes 60 |
| checkpoint_continuity | failure | 1 | checkpoint id missing from sequence |
| duplicate_record | failure | 4 | exact copy of earlier record, delivery fields ignored |
| enum | failure | 3 | event_type `LOST` |
| range | failure | 2 | weight_kg outside 0.1-70 |
| type | failure | 2 | malformed event_time |
| required | failure | 2 | shipment_id absent |
| pattern | failure | 1 | location.city with `<>` |
| rule:R01 | failure | 2 | ingest_time < event_time |
| volume_profile | flag | 1 | batch count > factor 3 x median batch count |
| distribution_drift | flag | 1 | weight_kg batch mean > factor 2 x median of batch means, min_values 10 |
| timestamp_continuity | flag | 1 | gap > max_gap_minutes 30; ignore gaps explained by a missing checkpoint |

Other checks from the shared list (length, array_size, unique, primary_key_unique, referential_integrity, cardinality, unknown_field, outlier): expected 0 in P03. `anomaly_checks` in config define volume_profile, distribution_drift, timestamp_continuity as above.

## 8. Conventions

| Topic | Convention |
|---|---|
| Batch n | the hour starting at `pipeline.start + n hours`; batch 0 = 00:00 to 01:00 |
| Checkpoint id | `CP-` + `checkpoint_start + n` in six digits; batch 3 = CP-000104; batch 5 = CP-000106 |
| Partition path | `shipment_events/ingest_date=YYYY-MM-DD/hour=HH/part-00000.jsonl`; rows in arrival (`ingest_time`) order |
| `_checkpoints.jsonl` | one line per delivered batch; a missing batch has no file and no log line |
| Delivery fields | `ingest_time`, `checkpoint_id` ignored when deciding duplicates |
| Re-delivered copy | reported only as `duplicate_record` (not also late) |
| Gap from missing batch | reported only as `checkpoint_continuity`, not timestamp_continuity |
| Root cause only | one finding per defect (the ledger row); rule evaluated only when its fields are valid |
| Schema drift | batch 10 onward follows 2.0.0 (batches 10 and 11 = 37 + 43 = 80 records) |
| Class | bad must fail; anomaly valid but flagged; anomaly rows count as valid |
| Validity rate | valid / total = 464 / 565 = 0.8212 |
| Defects per record | at most one deliberate defect |
| Timestamps | UTC, `YYYY-MM-DDThh:mm:ssZ` |
| Decimals | numbers in JSON |
| Reproducibility | same config + seed (20261124) + generator version = identical files; sha256 in manifest |
| Order of work for pipeline | not stated: P03's config has no `defect_options` / `apply_order`; `How_To_Use_Data.md` gives an order of work only for P02 |
