var e=`{\r
  "expected_results_version": "1.0",\r
  "pack_id": "P03_shipment_events_pipeline",\r
  "config_id": "P03-shipment-events-pipeline",\r
  "seed": 20261124,\r
  "purpose": "Reference results for input/generation_config.json under the sample conventions (How_To_Use_Data.md, Part C). Compare with output/quality_report.json.",\r
  "record_counts": {\r
    "shipment_events": 565\r
  },\r
  "quality_mix": [\r
    {\r
      "entity": "shipment_events",\r
      "records": 565,\r
      "requested_bad_pct": 3,\r
      "generated_bad_rows": 101,\r
      "requested_anomaly_pct": 15,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 464\r
    }\r
  ],\r
  "defect_allocation": [\r
    {\r
      "id": "S01",\r
      "defect_id": "MISSING_BATCH",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "batch target {'batch': 5}"\r
    },\r
    {\r
      "id": "S02",\r
      "defect_id": "SCHEMA_DRIFT",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 80,\r
      "how": "batch target {'from_batch': 10}"\r
    },\r
    {\r
      "id": "S03",\r
      "defect_id": "VOLUME_SPIKE",\r
      "entity": "shipment_events",\r
      "class": "anomaly",\r
      "requested_rows": 1,\r
      "how": "batch target {'batch': 7}"\r
    },\r
    {\r
      "id": "S04",\r
      "defect_id": "TIMESTAMP_GAP",\r
      "entity": "shipment_events",\r
      "class": "anomaly",\r
      "requested_rows": 1,\r
      "how": "batch target {'batch': 8}"\r
    },\r
    {\r
      "id": "S05",\r
      "defect_id": "DISTRIBUTION_SHIFT",\r
      "entity": "shipment_events",\r
      "class": "anomaly",\r
      "requested_rows": 1,\r
      "how": "batch target {'batch': 3, 'field': 'weight_kg'}"\r
    },\r
    {\r
      "id": "S06",\r
      "defect_id": "DUPLICATE_RECORD",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 4,\r
      "how": "count"\r
    },\r
    {\r
      "id": "S07",\r
      "defect_id": "LATE_OR_OUT_OF_ORDER_EVENT",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 5,\r
      "how": "count"\r
    },\r
    {\r
      "id": "S08",\r
      "defect_id": "INVALID_ENUM",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 3,\r
      "how": "count"\r
    },\r
    {\r
      "id": "S09",\r
      "defect_id": "OUT_OF_RANGE",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "count"\r
    },\r
    {\r
      "id": "S10",\r
      "defect_id": "MALFORMED_DATE",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "count"\r
    },\r
    {\r
      "id": "S11",\r
      "defect_id": "MISSING_FIELD",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "count"\r
    },\r
    {\r
      "id": "S12",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "count"\r
    },\r
    {\r
      "id": "S13",\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "entity": "shipment_events",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    }\r
  ],\r
  "expected_failures_by_check": [\r
    {\r
      "entity": "shipment_events",\r
      "check": "checkpoint_continuity",\r
      "count": 1\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "distribution_drift",\r
      "count": 1\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "duplicate_record",\r
      "count": 4\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "enum",\r
      "count": 3\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "late_arrival",\r
      "count": 5\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "pattern",\r
      "count": 1\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "range",\r
      "count": 2\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "required",\r
      "count": 2\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "rule:R01",\r
      "count": 2\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "schema_conformance",\r
      "count": 80\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "timestamp_continuity",\r
      "count": 1\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "type",\r
      "count": 2\r
    },\r
    {\r
      "entity": "shipment_events",\r
      "check": "volume_profile",\r
      "count": 1\r
    }\r
  ],\r
  "expected_rule_violations": {\r
    "R01": 2\r
  },\r
  "expected_referential_integrity_violations": {}\r
}\r
`;export{e as default};