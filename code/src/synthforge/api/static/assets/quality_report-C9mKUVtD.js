var e=`{\r
  "report_version": "1.0",\r
  "pack_id": "P02_retail_orders_mixed_quality",\r
  "config_id": "P02-retail-orders-mixed-quality",\r
  "schema_id": "retail_orders",\r
  "schema_version": "1.0.0",\r
  "seed": 20261125,\r
  "profile": "mixed_quality",\r
  "generated_at": "2026-11-25T10:00:00Z",\r
  "summary": {\r
    "status": "PASS",\r
    "total_records": 364,\r
    "valid_records": 331,\r
    "validity_rate": 0.9093,\r
    "ledger_entries": 38,\r
    "deliberate_failures_expected": 37,\r
    "checks_failed_or_flagged": 37,\r
    "missed_defects": 0,\r
    "unexplained_findings": 0\r
  },\r
  "volume": [\r
    {\r
      "entity": "suppliers",\r
      "requested": 6,\r
      "generated": 6\r
    },\r
    {\r
      "entity": "products",\r
      "requested": 20,\r
      "generated": 20\r
    },\r
    {\r
      "entity": "customers",\r
      "requested": 40,\r
      "generated": 40\r
    },\r
    {\r
      "entity": "loyalty_accounts",\r
      "requested": "60% of customers",\r
      "generated": 23\r
    },\r
    {\r
      "entity": "orders",\r
      "requested": 80,\r
      "generated": 80\r
    },\r
    {\r
      "entity": "order_items",\r
      "requested": "1-4 per order",\r
      "generated": 195\r
    }\r
  ],\r
  "quality_mix": [\r
    {\r
      "entity": "suppliers",\r
      "records": 6,\r
      "requested_bad_pct": 8,\r
      "generated_bad_rows": 0,\r
      "detected_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 6,\r
      "validity_rate": 1.0\r
    },\r
    {\r
      "entity": "products",\r
      "records": 20,\r
      "requested_bad_pct": 8,\r
      "generated_bad_rows": 2,\r
      "detected_bad_rows": 2,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 18,\r
      "validity_rate": 0.9\r
    },\r
    {\r
      "entity": "customers",\r
      "records": 40,\r
      "requested_bad_pct": 10,\r
      "generated_bad_rows": 4,\r
      "detected_bad_rows": 4,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 36,\r
      "validity_rate": 0.9\r
    },\r
    {\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "requested_bad_pct": 8,\r
      "generated_bad_rows": 2,\r
      "detected_bad_rows": 2,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 21,\r
      "validity_rate": 0.913\r
    },\r
    {\r
      "entity": "orders",\r
      "records": 80,\r
      "requested_bad_pct": 12,\r
      "generated_bad_rows": 10,\r
      "detected_bad_rows": 10,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 70,\r
      "validity_rate": 0.875\r
    },\r
    {\r
      "entity": "order_items",\r
      "records": 195,\r
      "requested_bad_pct": 8,\r
      "generated_bad_rows": 15,\r
      "detected_bad_rows": 15,\r
      "requested_anomaly_pct": 2,\r
      "generated_anomaly_rows": 4,\r
      "flagged_anomaly_rows": 4,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 180,\r
      "validity_rate": 0.9231\r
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
      "defect_id": "BROKEN_FOREIGN_KEY",\r
      "requested_rows": 4,\r
      "injected_rows": 4,\r
      "detected_rows": 4\r
    },\r
    {\r
      "defect_id": "DUPLICATE_KEY",\r
      "requested_rows": 2,\r
      "injected_rows": 2,\r
      "detected_rows": 2\r
    },\r
    {\r
      "defect_id": "DUPLICATE_RECORD",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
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
      "requested_rows": 8,\r
      "injected_rows": 8,\r
      "detected_rows": 8\r
    },\r
    {\r
      "defect_id": "INVALID_ENUM",\r
      "requested_rows": 1,\r
      "injected_rows": 1,\r
      "detected_rows": 1\r
    },\r
    {\r
      "defect_id": "INVALID_TYPE",\r
      "requested_rows": 3,\r
      "injected_rows": 3,\r
      "detected_rows": 3\r
    },\r
    {\r
      "defect_id": "MALFORMED_DATE",\r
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
      "defect_id": "ORPHAN_RECORD",\r
      "requested_rows": 2,\r
      "injected_rows": 2,\r
      "detected_rows": 2\r
    },\r
    {\r
      "defect_id": "OUT_OF_RANGE",\r
      "requested_rows": 6,\r
      "injected_rows": 6,\r
      "detected_rows": 6\r
    },\r
    {\r
      "defect_id": "VALUE_OUTLIER",\r
      "requested_rows": 4,\r
      "injected_rows": 4,\r
      "detected_rows": 4\r
    }\r
  ],\r
  "checks": [\r
    {\r
      "entity": "customers",\r
      "check": "duplicate_record",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "customers",\r
      "check": "pattern",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "customers",\r
      "check": "required",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "customers",\r
      "check": "type",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "loyalty_accounts",\r
      "check": "range",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "loyalty_accounts",\r
      "check": "required",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "outlier",\r
      "class": "anomaly_flag",\r
      "expected": 4,\r
      "actual": 4,\r
      "match": true\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "primary_key_unique",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "range",\r
      "class": "failure",\r
      "expected": 4,\r
      "actual": 4,\r
      "match": true\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "referential_integrity",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "rule:R01",\r
      "class": "failure",\r
      "expected": 5,\r
      "actual": 5,\r
      "match": true\r
    },\r
    {\r
      "entity": "order_items",\r
      "check": "type",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "enum",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "referential_integrity",\r
      "class": "failure",\r
      "expected": 4,\r
      "actual": 4,\r
      "match": true\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "rule:R02",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "rule:R03",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "rule:R04",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "orders",\r
      "check": "type",\r
      "class": "failure",\r
      "expected": 2,\r
      "actual": 2,\r
      "match": true\r
    },\r
    {\r
      "entity": "products",\r
      "check": "length",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    },\r
    {\r
      "entity": "products",\r
      "check": "range",\r
      "class": "failure",\r
      "expected": 1,\r
      "actual": 1,\r
      "match": true\r
    }\r
  ],\r
  "referential_integrity": [\r
    {\r
      "relationship_id": "REL1",\r
      "parent": "suppliers",\r
      "child": "products",\r
      "cardinality": "one_to_many",\r
      "violations_expected": 0,\r
      "violations_found": 0\r
    },\r
    {\r
      "relationship_id": "REL2",\r
      "parent": "customers",\r
      "child": "loyalty_accounts",\r
      "cardinality": "one_to_one",\r
      "violations_expected": 0,\r
      "violations_found": 0\r
    },\r
    {\r
      "relationship_id": "REL3",\r
      "parent": "customers",\r
      "child": "orders",\r
      "cardinality": "one_to_many",\r
      "violations_expected": 4,\r
      "violations_found": 4\r
    },\r
    {\r
      "relationship_id": "REL4",\r
      "parent": "orders",\r
      "child": "order_items",\r
      "cardinality": "one_to_many",\r
      "violations_expected": 0,\r
      "violations_found": 0\r
    },\r
    {\r
      "relationship_id": "REL5",\r
      "parent": "products",\r
      "child": "order_items",\r
      "cardinality": "one_to_many",\r
      "violations_expected": 2,\r
      "violations_found": 2\r
    }\r
  ],\r
  "rule_conformance": [\r
    {\r
      "rule_id": "R01",\r
      "entity": "order_items",\r
      "description": "line_total equals quantity x unit_price.",\r
      "violations_expected": 5,\r
      "violations_found": 5\r
    },\r
    {\r
      "rule_id": "R02",\r
      "entity": "orders",\r
      "description": "total_amount equals the sum of the order's line_total values.",\r
      "violations_expected": 1,\r
      "violations_found": 1\r
    },\r
    {\r
      "rule_id": "R03",\r
      "entity": "orders",\r
      "description": "shipped_date is required when status is SHIPPED or DELIVERED, and empty otherwise.",\r
      "violations_expected": 1,\r
      "violations_found": 1\r
    },\r
    {\r
      "rule_id": "R04",\r
      "entity": "orders",\r
      "description": "shipped_date is on or after order_date.",\r
      "violations_expected": 1,\r
      "violations_found": 1\r
    }\r
  ],\r
  "outputs": [\r
    {\r
      "file": "output/data/csv/suppliers.csv",\r
      "format": "csv",\r
      "records": 6,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/csv/products.csv",\r
      "format": "csv",\r
      "records": 20,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/csv/customers.csv",\r
      "format": "csv",\r
      "records": 40,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/csv/loyalty_accounts.csv",\r
      "format": "csv",\r
      "records": 23,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/csv/orders.csv",\r
      "format": "csv",\r
      "records": 80,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/csv/order_items.csv",\r
      "format": "csv",\r
      "records": 195,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/json/suppliers.json",\r
      "format": "json",\r
      "records": 6,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/json/products.json",\r
      "format": "json",\r
      "records": 20,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/json/customers.json",\r
      "format": "json",\r
      "records": 40,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/json/loyalty_accounts.json",\r
      "format": "json",\r
      "records": 23,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/json/orders.json",\r
      "format": "json",\r
      "records": 80,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/json/order_items.json",\r
      "format": "json",\r
      "records": 195,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/xlsx/retail_orders.xlsx",\r
      "format": "xlsx",\r
      "records": 364,\r
      "parsed_ok": true\r
    }\r
  ],\r
  "reproducibility": {\r
    "seed": 20261125,\r
    "rerun_rule": "Same configuration file, same seed and same generator version produce byte-identical output files. Compare the sha256 values in manifest.json."\r
  },\r
  "missed_defects": [],\r
  "unexplained_findings": []\r
}\r
`;export{e as default};