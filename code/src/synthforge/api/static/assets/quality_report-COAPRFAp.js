var e=`{\r
  "report_version": "1.0",\r
  "pack_id": "P04_appointments_api_negative",\r
  "config_id": "P04-appointments-api-negative",\r
  "schema_id": "service_appointments_api",\r
  "schema_version": "1.0.0",\r
  "seed": 20261201,\r
  "profile": "negative",\r
  "generated_at": "2026-11-25T10:00:00Z",\r
  "summary": {\r
    "status": "PASS",\r
    "total_records": 32,\r
    "valid_records": 15,\r
    "validity_rate": 0.4688,\r
    "ledger_entries": 17,\r
    "deliberate_failures_expected": 17,\r
    "checks_failed_or_flagged": 17,\r
    "missed_defects": 0,\r
    "unexplained_findings": 0\r
  },\r
  "volume": [\r
    {\r
      "entity": "appointment_request",\r
      "requested": "20 single + 8 batch items",\r
      "generated": 28\r
    },\r
    {\r
      "entity": "appointment_created",\r
      "requested": "4 response contract cases",\r
      "generated": 4\r
    }\r
  ],\r
  "quality_mix": [\r
    {\r
      "entity": "appointment_request",\r
      "records": 28,\r
      "requested_bad_pct": 60,\r
      "generated_bad_rows": 15,\r
      "detected_bad_rows": 15,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 13,\r
      "validity_rate": 0.4643\r
    },\r
    {\r
      "entity": "appointment_created",\r
      "records": 4,\r
      "requested_bad_pct": 60,\r
      "generated_bad_rows": 2,\r
      "detected_bad_rows": 2,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 2,\r
      "validity_rate": 0.5\r
    }\r
  ],\r
  "defects_by_type": [\r
    {\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "requested_rows": 3,\r
      "injected_rows": 3,\r
      "detected_rows": 3\r
    },\r
    {\r
      "defect_id": "INVALID_ENUM",\r
      "requested_rows": 3,\r
      "injected_rows": 3,\r
      "detected_rows": 3\r
    },\r
    {\r
      "defect_id": "INVALID_TYPE",\r
      "requested_rows": 2,\r
      "injected_rows": 2,\r
      "detected_rows": 2\r
    },\r
    {\r
      "defect_id": "MALFORMED_DATE",\r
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
      "defect_id": "NULL_VALUE",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "OUT_OF_RANGE",\r
      "requested_rows": 3,\r
      "injected_rows": 3,\r
      "detected_rows": 3\r
    }\r
  ],\r
  "checks": [\r
    {\r
      "entity": "appointment_created",\r
      "check": "enum",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_created",\r
      "check": "required",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "array_size",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "enum",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "length",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "pattern",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "range",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "required",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "rule:R01",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "rule:R02",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "type",\r
      "class": "failure",\r
      "expected": 3,\r
      "actual": 3,\r
      "match": true\r
    }\r
  ],\r
  "referential_integrity": [],\r
  "rule_conformance": [\r
    {\r
      "rule_id": "R01",\r
      "entity": "appointment_request",\r
      "description": "end_time is after start_time.",\r
      "violations_expected": 2,\r
      "violations_found": 2\r
    },\r
    {\r
      "rule_id": "R02",\r
      "entity": "appointment_request",\r
      "description": "An appointment lasts at most 240 minutes.",\r
      "violations_expected": 1,\r
      "violations_found": 1\r
    }\r
  ],\r
  "outputs": [\r
    {\r
      "file": "output/data/requests.jsonl",\r
      "format": "jsonl",\r
      "records": 20,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/responses.jsonl",\r
      "format": "jsonl",\r
      "records": 20,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/batch_request.json",\r
      "format": "json",\r
      "records": 1,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/batch_response.json",\r
      "format": "json",\r
      "records": 1,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/response_contract_cases.jsonl",\r
      "format": "jsonl",\r
      "records": 4,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/expected_validation_outcomes.csv",\r
      "format": "csv",\r
      "records": 32,\r
      "parsed_ok": true\r
    }\r
  ],\r
  "reproducibility": {\r
    "seed": 20261201,\r
    "rerun_rule": "Same configuration file, same seed and same generator version produce byte-identical output files. Compare the sha256 values in manifest.json."\r
  },\r
  "missed_defects": [],\r
  "unexplained_findings": []\r
}\r
`;export{e as default};