var e=`{\r
  "report_version": "1.0",\r
  "pack_id": "P03_shipment_events_pipeline",\r
  "config_id": "P03-shipment-events-pipeline",\r
  "schema_id": "shipment_events",\r
  "schema_version": "1.0.0",\r
  "seed": 20261124,\r
  "profile": "anomaly_rich",\r
  "generated_at": "2026-11-25T10:00:00Z",\r
  "summary": {\r
    "status": "PASS",\r
    "total_records": 565,\r
    "valid_records": 464,\r
    "validity_rate": 0.8212,\r
    "ledger_entries": 105,\r
    "deliberate_failures_expected": 105,\r
    "checks_failed_or_flagged": 105,\r
    "missed_defects": 0,\r
    "unexplained_findings": 0\r
  },\r
  "volume": [\r
    {\r
      "entity": "shipment_events",\r
      "requested": "12 batches x ~40 events",\r
      "generated": 565\r
    }\r
  ],\r
  "quality_mix": [\r
    {\r
      "entity": "shipment_events",\r
      "records": 565,\r
      "requested_bad_pct": 3,\r
      "generated_bad_rows": 101,\r
      "detected_bad_rows": 101,\r
      "requested_anomaly_pct": 15,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 464,\r
      "validity_rate": 0.8212\r
    }\r
  ],\r
  "defects_by_type": [\r
    {\r
      "defect_id": "DISTRIBUTION_SHIFT",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "DUPLICATE_RECORD",\r
      "requested_rows": 4,\r
      "injected_rows": 4,\r
      "detected_rows": 4\r
    },\r
    {\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "requested_rows": 2,\r
      "injected_rows": 2,\r
      "detected_rows": 2\r
    },\r
    {\r
      "defect_id": "INVALID_ENUM",\r
      "requested_rows": 3,\r
      "injected_rows": 3,\r
      "detected_rows": 3\r
    },\r
    {\r
      "defect_id": "LATE_OR_OUT_OF_ORDER_EVENT",\r
      "requested_rows": 5,\r
      "injected_rows": 5,\r
      "detected_rows": 5\r
    },\r
    {\r
      "defect_id": "MALFORMED_DATE",\r
      "requested_rows": 2,\r
      "injected_rows": 2,\r
      "detected_rows": 2\r
    },\r
    {\r
      "defect_id": "MISSING_BATCH",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "MISSING_FIELD",\r
      "requested_rows": 2,\r
      "injected_rows": 2,\r
      "detected_rows": 2\r
    },\r
    {\r
      "defect_id": "OUT_OF_RANGE",\r
      "requested_rows": 2,\r
      "injected_rows": 2,\r
      "detected_rows": 2\r
    },\r
    {\r
      "defect_id": "SCHEMA_DRIFT",\r
      "requested_rows": 80,\r
      "injected_rows": 80,\r
      "detected_rows": 80\r
    },\r
    {\r
      "defect_id": "TIMESTAMP_GAP",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "VOLUME_SPIKE",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    }\r
  ],\r
  "checks": [\r
    {\r
      "entity": "shipment_events",\r
      "check": "checkpoint_continuity",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "distribution_drift",\r
      "class": "anomaly_flag",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "duplicate_record",\r
      "class": "failure",\r
      "expected": 4,\r
      "actual": 4,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "enum",\r
      "class": "failure",\r
      "expected": 3,\r
      "actual": 3,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "late_arrival",\r
      "class": "failure",\r
      "expected": 5,\r
      "actual": 5,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "pattern",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "range",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "required",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "rule:R01",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "schema_conformance",\r
      "class": "failure",\r
      "expected": 80,\r
      "actual": 80,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "timestamp_continuity",\r
      "class": "anomaly_flag",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "type",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "volume_profile",\r
      "class": "anomaly_flag",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    }\r
  ],\r
  "referential_integrity": [],\r
  "rule_conformance": [\r
    {\r
      "rule_id": "R01",\r
      "entity": "shipment_events",\r
      "description": "An event cannot be received before it happened.",\r
      "violations_expected": 2,\r
      "violations_found": 2\r
    }\r
  ],\r
  "outputs": [\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=00/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 44,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=01/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 36,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=02/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 39,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=03/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 39,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=04/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 46,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=06/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 46,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=07/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 156,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=08/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 36,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=09/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 43,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=10/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 37,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/shipment_events/ingest_date=2026-11-24/hour=11/part-00000.jsonl",\r
      "format": "jsonl",\r
      "records": 43,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/_checkpoints.jsonl",\r
      "format": "jsonl",\r
      "records": 11,\r
      "parsed_ok": true\r
    }\r
  ],\r
  "reproducibility": {\r
    "seed": 20261124,\r
    "rerun_rule": "Same configuration file, same seed and same generator version produce byte-identical output files. Compare the sha256 values in manifest.json."\r
  },\r
  "missed_defects": [],\r
  "unexplained_findings": [],\r
  "batch_findings": [\r
    {\r
      "check": "checkpoint_continuity",\r
      "ref": "CP-000106",\r
      "class": "fail",\r
      "detail": "checkpoint CP-000106 missing between CP-000105 and CP-000107"\r
    },\r
    {\r
      "check": "volume_profile",\r
      "ref": "CP-000108",\r
      "class": "flag",\r
      "detail": "156 records vs median 43"\r
    },\r
    {\r
      "check": "distribution_drift",\r
      "ref": "CP-000104",\r
      "class": "flag",\r
      "detail": "batch mean 23.7 kg vs median of batch means 6.1 kg"\r
    },\r
    {\r
      "check": "timestamp_continuity",\r
      "ref": "CP-000109",\r
      "class": "flag",\r
      "detail": "no events between 2026-11-24T07:49:59Z and 2026-11-24T08:40:21Z"\r
    }\r
  ]\r
}\r
`;export{e as default};