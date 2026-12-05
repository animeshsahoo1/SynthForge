var e=`{\r
  "manifest_version": "1.0",\r
  "pack_id": "P02_retail_orders_mixed_quality",\r
  "config_id": "P02-retail-orders-mixed-quality",\r
  "config_file": "input/generation_config.json",\r
  "config_sha256": "e0c4de48755b04f7876d05ee7b0da37b55bef529ae7d70150233b5f53d309156",\r
  "schema": {\r
    "schema_id": "retail_orders",\r
    "schema_version": "1.0.0",\r
    "file": "01_schemas/relational_etl/retail_orders.canonical.json",\r
    "sha256": "89a2ad9d27b85294a4d1d9682a32065dcd7c32273c7f34b79de1489d7bcda40c"\r
  },\r
  "seed": 20261125,\r
  "profile": "mixed_quality",\r
  "generator": {\r
    "name": "synthforge-reference-sample-builder",\r
    "version": "1.0.0"\r
  },\r
  "generated_at": "2026-11-25T10:00:00Z",\r
  "record_counts": {\r
    "suppliers": 6,\r
    "products": 20,\r
    "customers": 40,\r
    "loyalty_accounts": 23,\r
    "orders": 80,\r
    "order_items": 195\r
  },\r
  "applied_rules": [\r
    {\r
      "id": "D05",\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "entity": "products",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D06",\r
      "defect_id": "OUT_OF_RANGE",\r
      "entity": "products",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D01",\r
      "defect_id": "NULL_VALUE",\r
      "entity": "customers",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D02",\r
      "defect_id": "INVALID_TYPE",\r
      "entity": "customers",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D03",\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "entity": "customers",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D04",\r
      "defect_id": "DUPLICATE_RECORD",\r
      "entity": "customers",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D07",\r
      "defect_id": "BLANK_VALUE",\r
      "entity": "loyalty_accounts",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D08",\r
      "defect_id": "OUT_OF_RANGE",\r
      "entity": "loyalty_accounts",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D09",\r
      "defect_id": "BROKEN_FOREIGN_KEY",\r
      "entity": "orders",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "count"\r
    },\r
    {\r
      "id": "D11",\r
      "defect_id": "MALFORMED_DATE",\r
      "entity": "orders",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D12",\r
      "defect_id": "INVALID_ENUM",\r
      "entity": "orders",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D13",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "orders",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D14",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "orders",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D15",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "orders",\r
      "class": "bad",\r
      "requested_rows": 1,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D10",\r
      "defect_id": "ORPHAN_RECORD",\r
      "entity": "orders",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "count 1 parent(s)"\r
    },\r
    {\r
      "id": "D16",\r
      "defect_id": "INVALID_TYPE",\r
      "entity": "order_items",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "record_positions"\r
    },\r
    {\r
      "id": "D17",\r
      "defect_id": "OUT_OF_RANGE",\r
      "entity": "order_items",\r
      "class": "bad",\r
      "requested_rows": 4,\r
      "how": "percentage"\r
    },\r
    {\r
      "id": "D18",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "entity": "order_items",\r
      "class": "bad",\r
      "requested_rows": 5,\r
      "how": "weight 2"\r
    },\r
    {\r
      "id": "D19",\r
      "defect_id": "DUPLICATE_KEY",\r
      "entity": "order_items",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "D20",\r
      "defect_id": "BROKEN_FOREIGN_KEY",\r
      "entity": "order_items",\r
      "class": "bad",\r
      "requested_rows": 2,\r
      "how": "weight 1"\r
    },\r
    {\r
      "id": "A01",\r
      "defect_id": "VALUE_OUTLIER",\r
      "entity": "order_items",\r
      "class": "anomaly",\r
      "requested_rows": 4,\r
      "how": "weight 1"\r
    }\r
  ],\r
  "expected_quality": {\r
    "validity_rate": {\r
      "suppliers": 1.0,\r
      "products": 0.9,\r
      "customers": 0.9,\r
      "loyalty_accounts": 0.913,\r
      "orders": 0.875,\r
      "order_items": 0.9231\r
    },\r
    "deliberate_findings": 37\r
  },\r
  "results": {\r
    "status": "PASS",\r
    "validity_rate": 0.9093,\r
    "findings": 37\r
  },\r
  "outputs": [\r
    {\r
      "file_id": "F001",\r
      "path": "output/data/csv/suppliers.csv",\r
      "format": "csv",\r
      "entity": "suppliers",\r
      "records": 6,\r
      "bytes": 355,\r
      "sha256": "620960d23a3a4665f44622437755d75754a360992f878565e77020dd003f1fe7"\r
    },\r
    {\r
      "file_id": "F002",\r
      "path": "output/data/csv/products.csv",\r
      "format": "csv",\r
      "entity": "products",\r
      "records": 20,\r
      "bytes": 1046,\r
      "sha256": "a477ff906b6c1b45a9de26b13fb00eed299eeb4f44da6d6c8eb96af485a5ca5b"\r
    },\r
    {\r
      "file_id": "F003",\r
      "path": "output/data/csv/customers.csv",\r
      "format": "csv",\r
      "entity": "customers",\r
      "records": 40,\r
      "bytes": 4319,\r
      "sha256": "e34f78d624a6667aa786d7c077e15322f2c3f64025ba9af891a6066bd226cd2d"\r
    },\r
    {\r
      "file_id": "F004",\r
      "path": "output/data/csv/loyalty_accounts.csv",\r
      "format": "csv",\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "bytes": 1697,\r
      "sha256": "00c56d7dbf3a412ba28127857dc0e64dd99c20806991d52c6d0d754660f3487e"\r
    },\r
    {\r
      "file_id": "F005",\r
      "path": "output/data/csv/orders.csv",\r
      "format": "csv",\r
      "entity": "orders",\r
      "records": 80,\r
      "bytes": 9018,\r
      "sha256": "b603664148daec6295f47d811cd1d9c9135c5e9b3b5be93403717f61f9b22636"\r
    },\r
    {\r
      "file_id": "F006",\r
      "path": "output/data/csv/order_items.csv",\r
      "format": "csv",\r
      "entity": "order_items",\r
      "records": 195,\r
      "bytes": 12191,\r
      "sha256": "aa8e4ee71a92514edb8b64afe4d1318340181aeab2afb3ea4ec780bfd45db1d0"\r
    },\r
    {\r
      "file_id": "F007",\r
      "path": "output/data/json/suppliers.json",\r
      "format": "json",\r
      "entity": "suppliers",\r
      "records": 6,\r
      "bytes": 885,\r
      "sha256": "d94acf93df1d1b1b293fef97689fa529778f0590880491ea394c0eb780804a34"\r
    },\r
    {\r
      "file_id": "F008",\r
      "path": "output/data/json/products.json",\r
      "format": "json",\r
      "entity": "products",\r
      "records": 20,\r
      "bytes": 3567,\r
      "sha256": "663a9d4816daf6f448a1cb7cf00b1c02cdabccc1b73ef67c2fdea46376c760d4"\r
    },\r
    {\r
      "file_id": "F009",\r
      "path": "output/data/json/customers.json",\r
      "format": "json",\r
      "entity": "customers",\r
      "records": 40,\r
      "bytes": 10209,\r
      "sha256": "1fb7d90bacca8ba80bcae481bbe1472435ebe3a332965f907bf0e20f6fe6796b"\r
    },\r
    {\r
      "file_id": "F010",\r
      "path": "output/data/json/loyalty_accounts.json",\r
      "format": "json",\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "bytes": 4154,\r
      "sha256": "7b596ae2aeb16f15152dd3df2535bdc4b9f6ae267691cb466ae0cd737ff0a4cb"\r
    },\r
    {\r
      "file_id": "F011",\r
      "path": "output/data/json/orders.json",\r
      "format": "json",\r
      "entity": "orders",\r
      "records": 80,\r
      "bytes": 20991,\r
      "sha256": "b204ca33d745d6eac25400dd186960d5c3c83ee666dc599579e67ec7d49b9c8c"\r
    },\r
    {\r
      "file_id": "F012",\r
      "path": "output/data/json/order_items.json",\r
      "format": "json",\r
      "entity": "order_items",\r
      "records": 195,\r
      "bytes": 33914,\r
      "sha256": "dc7efc07ffbc7fb18079d630dab6f7a299a3bd45e45adc775bff1f8195f454ba"\r
    },\r
    {\r
      "file_id": "F013",\r
      "path": "output/data/xlsx/retail_orders.xlsx",\r
      "format": "xlsx",\r
      "entity": "all (one sheet per entity)",\r
      "records": 364,\r
      "bytes": 26545,\r
      "sha256": "1739d32ba63bc8653835517050dc4bae502ded3f80bf51c2f46018b4ef604b3a"\r
    },\r
    {\r
      "file_id": "F014",\r
      "path": "output/anomaly_ledger.csv",\r
      "format": "csv",\r
      "entity": "ledger",\r
      "records": 38,\r
      "bytes": 7130,\r
      "sha256": "8bf6dc38f4bd1890dd0d20b8fa99c32389b0edc6a38aa0ef3ad6a72bf8862b3d"\r
    },\r
    {\r
      "file_id": "F015",\r
      "path": "output/quality_report.json",\r
      "format": "json",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 12065,\r
      "sha256": "6603350434d13d15f245fe5e1247b33fc405d9e4d184fafea26dbd3cad3ce0d5"\r
    },\r
    {\r
      "file_id": "F016",\r
      "path": "output/quality_report.md",\r
      "format": "markdown",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 4558,\r
      "sha256": "f9e69771b1c0770c778b4e0bb99627579da610aa4173a435f1da41c09ba5c9a8"\r
    }\r
  ]\r
}\r
`;export{e as default};