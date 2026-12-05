var e=`{\r
  "expected_results_version": "1.0",\r
  "pack_id": "P04_appointments_api_negative",\r
  "config_id": "P04-appointments-api-negative",\r
  "seed": 20261201,\r
  "purpose": "Reference results for input/generation_config.json under the sample conventions (How_To_Use_Data.md, Part C). Compare with output/quality_report.json.",\r
  "record_counts": {\r
    "appointment_request": 28,\r
    "appointment_created": 4\r
  },\r
  "quality_mix": [\r
    {\r
      "entity": "appointment_request",\r
      "records": 28,\r
      "requested_bad_pct": 60,\r
      "generated_bad_rows": 15,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 13\r
    },\r
    {\r
      "entity": "appointment_created",\r
      "records": 4,\r
      "requested_bad_pct": 60,\r
      "generated_bad_rows": 2,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 2\r
    }\r
  ],\r
  "defect_allocation": [\r
    {\r
      "id": "D01",\r
      "defect_id": "MISSING_FIELD",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D02",\r
      "defect_id": "NULL_VALUE",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D03",\r
      "defect_id": "INVALID_TYPE",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D04",\r
      "defect_id": "OUT_OF_RANGE",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D05",\r
      "defect_id": "INVALID_ENUM",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D06",\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D07",\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D08",\r
      "defect_id": "MALFORMED_DATE",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D09",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D10",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D11",\r
      "defect_id": "OUT_OF_RANGE",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D12",\r
      "defect_id": "INVALID_TYPE",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "B01",\r
      "defect_id": "INVALID_ENUM",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "B02",\r
      "defect_id": "OUT_OF_RANGE",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "B03",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "appointment_request",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "R01",\r
      "defect_id": "MISSING_FIELD",\r
      "entity": "appointment_created",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "R02",\r
      "defect_id": "INVALID_ENUM",\r
      "entity": "appointment_created",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    }\r
  ],\r
  "expected_failures_by_check": [\r
    {\r
      "entity": "appointment_created",\r
      "check": "enum",\r
      "count": 1\r
    },\r
    {\r
      "entity": "appointment_created",\r
      "check": "required",\r
      "count": 1\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "array_size",\r
      "count": 1\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "enum",\r
      "count": 2\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "length",\r
      "count": 1\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "pattern",\r
      "count": 1\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "range",\r
      "count": 2\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "required",\r
      "count": 2\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "rule:R01",\r
      "count": 2\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "rule:R02",\r
      "count": 1\r
    },\r
    {\r
      "entity": "appointment_request",\r
      "check": "type",\r
      "count": 3\r
    }\r
  ],\r
  "expected_rule_violations": {\r
    "R01": 2,\r
    "R02": 1\r
  },\r
  "expected_referential_integrity_violations": {}\r
}\r
`;export{e as default};