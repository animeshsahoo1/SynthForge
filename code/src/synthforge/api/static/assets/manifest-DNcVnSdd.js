var e=`{\r
  "manifest_version": "1.0",\r
  "pack_id": "P03_shipment_events_pipeline",\r
  "config_id": "P03-shipment-events-pipeline",\r
  "config_file": "input/generation_config.json",\r
  "config_sha256": "b63007d9d35780303076f25cd7d95df8f9e4bde44b5ff78c450bfd25b7dff746",\r
  "schema": {\r
    "schema_id": "shipment_events",\r
    "schema_version": "1.0.0",\r
    "file": "01_schemas/event_pipeline/shipment_event.v1.canonical.json",\r
    "sha256": "8d373a7741a44cccd8b395091cf8544bc416f39a6b32d127806bf2c9171562fe"\r
  },\r
  "seed": 20261124,\r
  "profile": "anomaly_rich",\r
  "generator": {\r
    "name": "synthforge-reference-sample-builder",\r
    "version": "1.0.0"\r
  },\r
  "generated_at": "2026-11-25T10:00:00Z",\r
  "record_counts": {\r
    "shipment_events": 565\r
  },\r
  "applied_rules": [\r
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
  "expected_quality": {\r
    "validity_rate": {\r
      "shipment_events": 0.8212\r
    },\r
    "deliberate_findings": 105\r
  },\r
  "results": {\r
    "status": "PASS",\r
    "validity_rate": 0.8212,\r
    "findings": 105\r
  },\r
  "outputs": [\r
    {\r
      "file_id": "F001",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=00/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 44,\r
      "bytes": 18163,\r
      "sha256": "a4eadc9e2ddfb312d69d2c57617b8fa52d3fa891e8999ac28d6ef08e248aa6b9"\r
    },\r
    {\r
      "file_id": "F002",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=01/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 36,\r
      "bytes": 14923,\r
      "sha256": "9d259b9ac926d81e4603d3fcd255b01afddda98cf8ab2090ec02ef188c258ea2"\r
    },\r
    {\r
      "file_id": "F003",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=02/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 39,\r
      "bytes": 16079,\r
      "sha256": "766cdade744a3fe160b7303eb37810104df8659bb3165333b56b22388f62a3d0"\r
    },\r
    {\r
      "file_id": "F004",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=03/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 39,\r
      "bytes": 16184,\r
      "sha256": "b50d7346af62fe6a04065fcbc9a573d9c5637225c8437c62d1cd7482a0a45928"\r
    },\r
    {\r
      "file_id": "F005",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=04/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 46,\r
      "bytes": 19007,\r
      "sha256": "03f6ac87ba0ffce9091af762d9d8dc22517a73ce74882acc64df123e261ac3d7"\r
    },\r
    {\r
      "file_id": "F006",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=06/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 46,\r
      "bytes": 18890,\r
      "sha256": "1976abdacf5f921ada52d2802a11c1242e7f39bf495c52bd5f092f03fee0b25d"\r
    },\r
    {\r
      "file_id": "F007",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=07/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 156,\r
      "bytes": 64378,\r
      "sha256": "7c956bea04c32a4b6fc330f464eb119c1761112a517c7d5a03cacdc311776b99"\r
    },\r
    {\r
      "file_id": "F008",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=08/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 36,\r
      "bytes": 14861,\r
      "sha256": "4e9365dc79b33c9921ce12a4e1e2aeb482e960ec5364a32bb7a47bb08a6bf5e4"\r
    },\r
    {\r
      "file_id": "F009",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=09/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 43,\r
      "bytes": 17744,\r
      "sha256": "35c76c6d527205baf16eea64c3db76aeabb8e7f8518e508cbfe11e309150de86"\r
    },\r
    {\r
      "file_id": "F010",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=10/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 37,\r
      "bytes": 16136,\r
      "sha256": "d5eb1a3f0489dcdc721d1a6a2f599da95d15b3eda341da0b2858f3862146fdb8"\r
    },\r
    {\r
      "file_id": "F011",\r
      "path": "output/data/shipment_events/ingest_date=2026-11-24/hour=11/part-00000.jsonl",\r
      "format": "jsonl",\r
      "entity": "shipment_events",\r
      "records": 43,\r
      "bytes": 18578,\r
      "sha256": "6e01007a6ef662d783143e9db5c6d0a8cf3eab5673b926d967fc229c3d7ad09f"\r
    },\r
    {\r
      "file_id": "F012",\r
      "path": "output/data/_checkpoints.jsonl",\r
      "format": "jsonl",\r
      "entity": "checkpoint log",\r
      "records": 11,\r
      "bytes": 2564,\r
      "sha256": "43f8b94dbd03cdb18b64b23b101cf7fb803fca4ab53791119066249b8e5c07eb"\r
    },\r
    {\r
      "file_id": "F013",\r
      "path": "output/anomaly_ledger.csv",\r
      "format": "csv",\r
      "entity": "ledger",\r
      "records": 105,\r
      "bytes": 27933,\r
      "sha256": "c214a07c66e414fbefdc301342b7181730cfbfb8ae690e2de56adb36c1a35eba"\r
    },\r
    {\r
      "file_id": "F014",\r
      "path": "output/quality_report.json",\r
      "format": "json",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 8288,\r
      "sha256": "28ae5a59c37b636912530611efcf522a05ada4c5658b6d7e6e69437487c90b55"\r
    },\r
    {\r
      "file_id": "F015",\r
      "path": "output/quality_report.md",\r
      "format": "markdown",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 4390,\r
      "sha256": "f215c5dba5e56b5d0c50a767337b2f96b30859f90fe5127caa51828acca8cba5"\r
    }\r
  ]\r
}\r
`;export{e as default};