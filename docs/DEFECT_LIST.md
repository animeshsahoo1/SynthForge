# Defect list

One shared catalog of 30 defects (`code/src/synthforge/defects/data/defect_catalog.json`): the organisers' 22 plus 8 API-mode extras. Each mode uses the defects that fit its data (`compatible_types` and `targeting` in the catalog). X = used by our sample config for that mode (`samples/etl/config_defects.json`, `samples/pipeline/config.json`, `samples/api/config.json`, `samples/form/config.json`).

| Defect | Class | Source | ETL | Pipeline | API | Web form |
|---|---|---|---|---|---|---|
| NULL_VALUE | bad | organisers | X |  | X |  |
| BLANK_VALUE | bad | organisers |  |  |  | X |
| MISSING_FIELD | bad | organisers |  | X | X |  |
| INVALID_TYPE | bad | organisers | X |  | X |  |
| MALFORMED_DATE | bad | organisers | X | X | X |  |
| OUT_OF_RANGE | bad | organisers | X | X |  | X |
| EXCESSIVE_LENGTH | bad | organisers | X |  |  | X |
| ILLEGAL_CHARACTERS | bad | organisers | X | X |  |  |
| INVALID_ENUM | bad | organisers | X | X | X | X |
| INCONSISTENT_FIELD_COMBINATION | bad | organisers | X | X | X | X |
| DUPLICATE_RECORD | bad | organisers |  | X |  |  |
| DUPLICATE_KEY | bad | organisers | X |  |  |  |
| BROKEN_FOREIGN_KEY | bad | organisers | X |  |  |  |
| ORPHAN_RECORD | bad | organisers |  |  |  |  |
| VALUE_OUTLIER | anomaly | organisers | X |  |  |  |
| LATE_OR_OUT_OF_ORDER_EVENT | bad | organisers |  | X |  |  |
| MISSING_BATCH | bad | organisers |  | X |  |  |
| SCHEMA_DRIFT | bad | organisers |  | X |  |  |
| TIMESTAMP_GAP | anomaly | organisers |  | X |  |  |
| VOLUME_SPIKE | anomaly | organisers |  | X |  |  |
| DISTRIBUTION_SHIFT | anomaly | organisers |  | X |  |  |
| BOUNDARY_VALUE | boundary_valid | organisers |  |  |  | X |
| ARRAY_DUPLICATE_ITEMS | bad | ours (API-mode extra) |  |  | X |  |
| UNKNOWN_FIELD | bad | ours (API-mode extra) |  |  | X |  |
| MALFORMED_JSON | bad | ours (API-mode extra) |  |  | X |  |
| WRONG_CONTENT_TYPE | bad | ours (API-mode extra) |  |  | X |  |
| MISSING_REQUIRED_HEADER | bad | ours (API-mode extra) |  |  | X |  |
| IDEMPOTENCY_REPLAY | bad | ours (API-mode extra) |  |  | X |  |
| BATCH_SIZE_VIOLATION | bad | ours (API-mode extra) |  |  | X |  |
| RESPONSE_CONTRACT_BREAK | bad | ours (API-mode extra) |  |  | X |  |

Notes:
- `BOUNDARY_VALUE` is used through `boundary_cases` (not `defects`) in the web-form config.
- Batch defects (late events, missing batch, schema drift, timestamp gap, volume spike, distribution shift) need pipeline mode. The 8 API extras need API mode; a dataset config that names one gets a shortfall.
- Class: `bad` must fail a check, `anomaly` is valid but flagged, `boundary_valid` is valid and must pass.
- The pipeline and web-form samples are interim copies of the organisers' P03 and P05 configs, so their columns match the organisers' packs.
