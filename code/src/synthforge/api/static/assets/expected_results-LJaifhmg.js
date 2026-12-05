var e=`{\r
  "expected_results_version": "1.0",\r
  "pack_id": "P02_retail_orders_mixed_quality",\r
  "config_id": "P02-retail-orders-mixed-quality",\r
  "seed": 20261125,\r
  "purpose": "Reference results for input/generation_config.json under the sample conventions (How_To_Use_Data.md, Part C). Compare with output/quality_report.json.",\r
  "record_counts": {\r
    "suppliers": 6,\r
    "products": 20,\r
    "customers": 40,\r
    "loyalty_accounts": 23,\r
    "orders": 80,\r
    "order_items": 195\r
  },\r
  "quality_mix": [\r
    {\r
      "entity": "suppliers",\r
      "records": 6,\r
      "requested_bad_pct": 8,\r
      "generated_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 6\r
    },\r
    {\r
      "entity": "products",\r
      "records": 20,\r
      "requested_bad_pct": 8,\r
      "generated_bad_rows": 2,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 18\r
    },\r
    {\r
      "entity": "customers",\r
      "records": 40,\r
      "requested_bad_pct": 10,\r
      "generated_bad_rows": 4,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 36\r
    },\r
    {\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "requested_bad_pct": 8,\r
      "generated_bad_rows": 2,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 21\r
    },\r
    {\r
      "entity": "orders",\r
      "records": 80,\r
      "requested_bad_pct": 12,\r
      "generated_bad_rows": 10,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 70\r
    },\r
    {\r
      "entity": "order_items",\r
      "records": 195,\r
      "requested_bad_pct": 8,\r
      "generated_bad_rows": 15,\r
      "requested_anomaly_pct": 2,\r
      "generated_anomaly_rows": 4,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 180\r
    }\r
  ],\r
  "defect_allocation": [\r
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
  "expected_failures_by_check": [\r
    {\r
      "entity": "customers",\r
      "check": "duplicate_record",\r
      "count": 1\r
    },\r
    {\r
      "entity": "customers",\r
      "check": "pattern",\r
      "count": 1\r
    },\r
    {\r
      "entity": "customers",\r
      "check": "required",\r
      "count": 1\r
    },\r
    {\r
      "entity": "customers",\r
      "check": "type",\r
      "count": 1\r
    },\r
    {\r
      "entity": "loyalty_accounts",\r
      "check": "range",\r
      "count": 1\r
    },\r
    {\r
      "entity": "loyalty_accounts",\r
      "check": "required",\r
      "count": 1\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "outlier",\r
      "count": 4\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "primary_key_unique",\r
      "count": 2\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "range",\r
      "count": 4\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "referential_integrity",\r
      "count": 2\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "rule:R01",\r
      "count": 5\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "type",\r
      "count": 2\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "enum",\r
      "count": 1\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "referential_integrity",\r
      "count": 4\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "rule:R02",\r
      "count": 1\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "rule:R03",\r
      "count": 1\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "rule:R04",\r
      "count": 1\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "type",\r
      "count": 2\r
    },\r
    {\r
      "entity": "products",\r
      "check": "length",\r
      "count": 1\r
    },\r
    {\r
      "entity": "products",\r
      "check": "range",\r
      "count": 1\r
    }\r
  ],\r
  "expected_rule_violations": {\r
    "R01": 5,\r
    "R02": 1,\r
    "R03": 1,\r
    "R04": 1\r
  },\r
  "expected_referential_integrity_violations": {\r
    "REL1": 0,\r
    "REL2": 0,\r
    "REL3": 4,\r
    "REL4": 0,\r
    "REL5": 2\r
  }\r
}\r
`;export{e as default};