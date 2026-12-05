var e=`{\r
  "manifest_version": "1.0",\r
  "pack_id": "P05_event_registration_boundary",\r
  "config_id": "P05-event-registration-boundary",\r
  "config_file": "input/generation_config.json",\r
  "config_sha256": "7b0412a4ad52636d6c08952c5504c1a4cd3a344f50f0638450f9b8002662b000",\r
  "schema": {\r
    "schema_id": "event_registration",\r
    "schema_version": "1.0.0",\r
    "file": "01_schemas/web_form/event_registration.canonical.json",\r
    "sha256": "33739847f335f0c20ca9d04f3c04deec5df72fe6ceb3fe3aab05e36acc2398e8"\r
  },\r
  "seed": 20261210,\r
  "profile": "boundary",\r
  "generator": {\r
    "name": "synthforge-reference-sample-builder",\r
    "version": "1.0.0"\r
  },\r
  "generated_at": "2026-11-25T10:00:00Z",\r
  "record_counts": {\r
    "registrations": 30\r
  },\r
  "applied_rules": [\r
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
  "expected_quality": {\r
    "validity_rate": {\r
      "registrations": 0.7\r
    },\r
    "deliberate_findings": 9\r
  },\r
  "results": {\r
    "status": "PASS",\r
    "validity_rate": 0.7,\r
    "findings": 9\r
  },\r
  "outputs": [\r
    {\r
      "file_id": "F001",\r
      "path": "output/data/csv/registrations.csv",\r
      "format": "csv",\r
      "entity": "registrations",\r
      "records": 30,\r
      "bytes": 6575,\r
      "sha256": "3f5c7e6e1111d585d2b5c60b1c4a4397805bcf41af1700705040ce606ae82a99"\r
    },\r
    {\r
      "file_id": "F002",\r
      "path": "output/data/json/registrations.json",\r
      "format": "json",\r
      "entity": "registrations",\r
      "records": 30,\r
      "bytes": 17662,\r
      "sha256": "442895449e00d67f3f64585c49d1cca399b59fcc598bb73fd27573d91a2b1287"\r
    },\r
    {\r
      "file_id": "F003",\r
      "path": "output/data/xlsx/registrations.xlsx",\r
      "format": "xlsx",\r
      "entity": "registrations",\r
      "records": 30,\r
      "bytes": 8137,\r
      "sha256": "6349d8b99bc5a1d42a41e23559cbaa252cb8a84d2e1c6f0d6d049fd289b2af89"\r
    },\r
    {\r
      "file_id": "F004",\r
      "path": "output/anomaly_ledger.csv",\r
      "format": "csv",\r
      "entity": "ledger",\r
      "records": 18,\r
      "bytes": 4292,\r
      "sha256": "d4c6eeb436b91e8794b69ed6929fbd4da486d2acfaa9aeca9a5348d433441bbd"\r
    },\r
    {\r
      "file_id": "F005",\r
      "path": "output/quality_report.json",\r
      "format": "json",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 4738,\r
      "sha256": "63f04b098f25915b9e4cd580ee28ccdcf3cc8f46eb7b13042da1c120ee048a27"\r
    },\r
    {\r
      "file_id": "F006",\r
      "path": "output/quality_report.md",\r
      "format": "markdown",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 2505,\r
      "sha256": "29814a0e5c5f75dd45747985b9e5531e451d809d8247685e9acdcf0ceee3517c"\r
    }\r
  ]\r
}\r
`;export{e as default};