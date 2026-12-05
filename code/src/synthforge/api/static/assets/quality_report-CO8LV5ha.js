var e=`{\r
  "report_version": "1.0",\r
  "pack_id": "P05_event_registration_boundary",\r
  "config_id": "P05-event-registration-boundary",\r
  "schema_id": "event_registration",\r
  "schema_version": "1.0.0",\r
  "seed": 20261210,\r
  "profile": "boundary",\r
  "generated_at": "2026-11-25T10:00:00Z",\r
  "summary": {\r
    "status": "PASS",\r
    "total_records": 30,\r
    "valid_records": 21,\r
    "validity_rate": 0.7,\r
    "ledger_entries": 18,\r
    "deliberate_failures_expected": 9,\r
    "checks_failed_or_flagged": 9,\r
    "missed_defects": 0,\r
    "unexplained_findings": 0\r
  },\r
  "volume": [\r
    {\r
      "entity": "registrations",\r
      "requested": 30,\r
      "generated": 30\r
    }\r
  ],\r
  "quality_mix": [\r
    {\r
      "entity": "registrations",\r
      "records": 30,\r
      "requested_bad_pct": 30,\r
      "generated_bad_rows": 9,\r
      "detected_bad_rows": 9,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 9,\r
      "valid_records": 21,\r
      "validity_rate": 0.7\r
    }\r
  ],\r
  "defects_by_type": [\r
    {\r
      "defect_id": "BLANK_VALUE",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "BOUNDARY_VALUE",\r
      "requested_rows": 9,\r
      "injected_rows": 0,\r
      "detected_rows": 0\r
    },\r
    {\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "requested_rows": 2,\r
      "injected_rows": 2,\r
      "detected_rows": 2\r
    },\r
    {\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "requested_rows": 3,\r
      "injected_rows": 3,\r
      "detected_rows": 3\r
    },\r
    {\r
      "defect_id": "INVALID_ENUM",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "OUT_OF_RANGE",\r
      "requested_rows": 2,\r
      "injected_rows": 2,\r
      "detected_rows": 2\r
    }\r
  ],\r
  "checks": [\r
    {\r
      "entity": "registrations",\r
      "check": "array_size",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "enum",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "length",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "range",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "required",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "rule:R01",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "rule:R02",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "rule:R03",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    }\r
  ],\r
  "referential_integrity": [],\r
  "rule_conformance": [\r
    {\r
      "rule_id": "R01",\r
      "entity": "registrations",\r
      "description": "company is required for PROFESSIONAL and SPEAKER attendees.",\r
      "violations_expected": 1,\r
      "violations_found": 1\r
    },\r
    {\r
      "rule_id": "R02",\r
      "entity": "registrations",\r
      "description": "student_id is required for STUDENT attendees and empty for everyone else.",\r
      "violations_expected": 1,\r
      "violations_found": 1\r
    },\r
    {\r
      "rule_id": "R03",\r
      "entity": "registrations",\r
      "description": "Attendee is at least 16 years old on event_date.",\r
      "violations_expected": 1,\r
      "violations_found": 1\r
    },\r
    {\r
      "rule_id": "R04",\r
      "entity": "registrations",\r
      "description": "The form is submitted on or before the event date (compared by date).",\r
      "violations_expected": 0,\r
      "violations_found": 0\r
    }\r
  ],\r
  "outputs": [\r
    {\r
      "file": "output/data/csv/registrations.csv",\r
      "format": "csv",\r
      "records": 30,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/json/registrations.json",\r
      "format": "json",\r
      "records": 30,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/xlsx/registrations.xlsx",\r
      "format": "xlsx",\r
      "records": 30,\r
      "parsed_ok": true\r
    }\r
  ],\r
  "reproducibility": {\r
    "seed": 20261210,\r
    "rerun_rule": "Same configuration file, same seed and same generator version produce byte-identical output files. Compare the sha256 values in manifest.json."\r
  },\r
  "missed_defects": [],\r
  "unexplained_findings": []\r
}\r
`;export{e as default};