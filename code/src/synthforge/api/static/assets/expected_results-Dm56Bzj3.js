var e=`{\r
  "expected_results_version": "1.0",\r
  "pack_id": "P05_event_registration_boundary",\r
  "config_id": "P05-event-registration-boundary",\r
  "seed": 20261210,\r
  "purpose": "Reference results for input/generation_config.json under the sample conventions (How_To_Use_Data.md, Part C). Compare with output/quality_report.json.",\r
  "record_counts": {\r
    "registrations": 30\r
  },\r
  "quality_mix": [\r
    {\r
      "entity": "registrations",\r
      "records": 30,\r
      "requested_bad_pct": 30,\r
      "generated_bad_rows": 9,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 9,\r
      "expected_valid_records": 21\r
    }\r
  ],\r
  "defect_allocation": [\r
    {\r
      "id": "D01",\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "entity": "registrations",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D02",\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "entity": "registrations",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D03",\r
      "defect_id": "OUT_OF_RANGE",\r
      "entity": "registrations",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D04",\r
      "defect_id": "OUT_OF_RANGE",\r
      "entity": "registrations",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D05",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "registrations",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D06",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "registrations",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D07",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "registrations",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D08",\r
      "defect_id": "INVALID_ENUM",\r
      "entity": "registrations",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D09",\r
      "defect_id": "BLANK_VALUE",\r
      "entity": "registrations",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "count"\r
    },\r
    {\r
      "id": "BV01",\r
      "defect_id": "BOUNDARY_VALUE",\r
      "entity": "registrations",\r
      "class": "boundary_valid",\r
      "requested_rows": 1,\r
      "how": "boundary case"\r
    },\r
    {\r
      "id": "BV02",\r
      "defect_id": "BOUNDARY_VALUE",\r
      "entity": "registrations",\r
      "class": "boundary_valid",\r
      "requested_rows": 1,\r
      "how": "boundary case"\r
    },\r
    {\r
      "id": "BV03",\r
      "defect_id": "BOUNDARY_VALUE",\r
      "entity": "registrations",\r
      "class": "boundary_valid",\r
      "requested_rows": 1,\r
      "how": "boundary case"\r
    },\r
    {\r
      "id": "BV04",\r
      "defect_id": "BOUNDARY_VALUE",\r
      "entity": "registrations",\r
      "class": "boundary_valid",\r
      "requested_rows": 1,\r
      "how": "boundary case"\r
    },\r
    {\r
      "id": "BV05",\r
      "defect_id": "BOUNDARY_VALUE",\r
      "entity": "registrations",\r
      "class": "boundary_valid",\r
      "requested_rows": 1,\r
      "how": "boundary case"\r
    },\r
    {\r
      "id": "BV06",\r
      "defect_id": "BOUNDARY_VALUE",\r
      "entity": "registrations",\r
      "class": "boundary_valid",\r
      "requested_rows": 1,\r
      "how": "boundary case"\r
    },\r
    {\r
      "id": "BV07",\r
      "defect_id": "BOUNDARY_VALUE",\r
      "entity": "registrations",\r
      "class": "boundary_valid",\r
      "requested_rows": 1,\r
      "how": "boundary case"\r
    },\r
    {\r
      "id": "BV08",\r
      "defect_id": "BOUNDARY_VALUE",\r
      "entity": "registrations",\r
      "class": "boundary_valid",\r
      "requested_rows": 1,\r
      "how": "boundary case"\r
    },\r
    {\r
      "id": "BV09",\r
      "defect_id": "BOUNDARY_VALUE",\r
      "entity": "registrations",\r
      "class": "boundary_valid",\r
      "requested_rows": 1,\r
      "how": "boundary case"\r
    }\r
  ],\r
  "expected_failures_by_check": [\r
    {\r
      "entity": "registrations",\r
      "check": "array_size",\r
      "count": 1\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "enum",\r
      "count": 1\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "length",\r
      "count": 2\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "range",\r
      "count": 1\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "required",\r
      "count": 1\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "rule:R01",\r
      "count": 1\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "rule:R02",\r
      "count": 1\r
    },\r
    {\r
      "entity": "registrations",\r
      "check": "rule:R03",\r
      "count": 1\r
    }\r
  ],\r
  "expected_rule_violations": {\r
    "R01": 1,\r
    "R02": 1,\r
    "R03": 1,\r
    "R04": 0\r
  },\r
  "expected_referential_integrity_violations": {}\r
}\r
`;export{e as default};