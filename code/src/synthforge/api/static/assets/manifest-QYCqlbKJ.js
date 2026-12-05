var e=`{\r
  "manifest_version": "1.0",\r
  "pack_id": "P04_appointments_api_negative",\r
  "config_id": "P04-appointments-api-negative",\r
  "config_file": "input/generation_config.json",\r
  "config_sha256": "c9a1befdf753d8055e4cd8d4ffff92e89bd03ccb5f55e4d69b3ce8b2d232baca",\r
  "schema": {\r
    "schema_id": "service_appointments_api",\r
    "schema_version": "1.0.0",\r
    "file": "01_schemas/api_contract/appointments.canonical.json",\r
    "sha256": "02437d3d7bfe6f61889b5e8f7b293024393481f16abe4e2cedadd9ecbfc5fc35"\r
  },\r
  "seed": 20261201,\r
  "profile": "negative",\r
  "generator": {\r
    "name": "synthforge-reference-sample-builder",\r
    "version": "1.0.0"\r
  },\r
  "generated_at": "2026-11-25T10:00:00Z",\r
  "record_counts": {\r
    "appointment_request": 28,\r
    "appointment_created": 4\r
  },\r
  "applied_rules": [\r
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
  "expected_quality": {\r
    "validity_rate": {\r
      "appointment_request": 0.4643,\r
      "appointment_created": 0.5\r
    },\r
    "deliberate_findings": 17\r
  },\r
  "results": {\r
    "status": "PASS",\r
    "validity_rate": 0.4688,\r
    "findings": 17\r
  },\r
  "outputs": [\r
    {\r
      "file_id": "F001",\r
      "path": "output/data/requests.jsonl",\r
      "format": "jsonl",\r
      "entity": "appointment_request",\r
      "records": 20,\r
      "bytes": 9458,\r
      "sha256": "516488e83d00c1a0e6b88d99fc3b7fb98bc84c6bb7f57cf661a652821cfb8e4d"\r
    },\r
    {\r
      "file_id": "F002",\r
      "path": "output/data/responses.jsonl",\r
      "format": "jsonl",\r
      "entity": "responses",\r
      "records": 20,\r
      "bytes": 5144,\r
      "sha256": "7a083780bd107842e7e847f2705c3d2be97c35c924075d8f078813e8eaaa9ab2"\r
    },\r
    {\r
      "file_id": "F003",\r
      "path": "output/data/batch_request.json",\r
      "format": "json",\r
      "entity": "batch",\r
      "records": 1,\r
      "bytes": 3664,\r
      "sha256": "eb8a9b6d03dab9a5b05b4db752212a4bccf1936f244080c843260e5b3b4cee8b"\r
    },\r
    {\r
      "file_id": "F004",\r
      "path": "output/data/batch_response.json",\r
      "format": "json",\r
      "entity": "batch",\r
      "records": 1,\r
      "bytes": 1475,\r
      "sha256": "776243a2bc5aa16172d33e1fa47ad569648f90c2f27e42b28b7b1c0e5eece36e"\r
    },\r
    {\r
      "file_id": "F005",\r
      "path": "output/data/response_contract_cases.jsonl",\r
      "format": "jsonl",\r
      "entity": "appointment_created",\r
      "records": 4,\r
      "bytes": 1346,\r
      "sha256": "ec7550ab50efe5e18b1df8460796a678633fa71147a30b71378c7a7d647a83ac"\r
    },\r
    {\r
      "file_id": "F006",\r
      "path": "output/data/expected_validation_outcomes.csv",\r
      "format": "csv",\r
      "entity": "expected outcomes",\r
      "records": 32,\r
      "bytes": 1977,\r
      "sha256": "7298531db1fb4317abf8b96f9249d1c42b081c422c81b59d996b8ce2bbf74b2d"\r
    },\r
    {\r
      "file_id": "F007",\r
      "path": "output/anomaly_ledger.csv",\r
      "format": "csv",\r
      "entity": "ledger",\r
      "records": 17,\r
      "bytes": 3194,\r
      "sha256": "94225dccd653187f15a5e32bd0c96aa61eb46f61317a166ceca91085cc5d62b1"\r
    },\r
    {\r
      "file_id": "F008",\r
      "path": "output/quality_report.json",\r
      "format": "json",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 6096,\r
      "sha256": "66584c873237c92856fc914ecb61230250c090daadb090e3ce8b918d5ec98e28"\r
    },\r
    {\r
      "file_id": "F009",\r
      "path": "output/quality_report.md",\r
      "format": "markdown",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 2825,\r
      "sha256": "8b71fae971bb86d82e598f15423fbc478457a70977cf19cbd26d3e307329f634"\r
    }\r
  ]\r
}\r
`;export{e as default};