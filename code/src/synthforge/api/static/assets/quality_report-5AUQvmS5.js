var e=`{\r
  "report_version": "1.0",\r
  "pack_id": "P01_retail_orders_valid",\r
  "config_id": "P01-retail-orders-valid",\r
  "schema_id": "retail_orders",\r
  "schema_version": "1.0.0",\r
  "seed": 20261125,\r
  "profile": "valid",\r
  "generated_at": "2026-11-25T10:00:00Z",\r
  "summary": {\r
    "status": "PASS",\r
    "total_records": 362,\r
    "valid_records": 362,\r
    "validity_rate": 1.0,\r
    "ledger_entries": 0,\r
    "deliberate_failures_expected": 0,\r
    "checks_failed_or_flagged": 0,\r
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
      "generated": 193\r
    }\r
  ],\r
  "quality_mix": [\r
    {\r
      "entity": "suppliers",\r
      "records": 6,\r
      "requested_bad_pct": 0,\r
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
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "detected_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 20,\r
      "validity_rate": 1.0\r
    },\r
    {\r
      "entity": "customers",\r
      "records": 40,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "detected_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 40,\r
      "validity_rate": 1.0\r
    },\r
    {\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "detected_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 23,\r
      "validity_rate": 1.0\r
    },\r
    {\r
      "entity": "orders",\r
      "records": 80,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "detected_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 80,\r
      "validity_rate": 1.0\r
    },\r
    {\r
      "entity": "order_items",\r
      "records": 193,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "detected_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "flagged_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "valid_records": 193,\r
      "validity_rate": 1.0\r
    }\r
  ],\r
  "defects_by_type": [],\r
  "checks": [],\r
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
      "violations_expected": 0,\r
      "violations_found": 0\r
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
      "violations_expected": 0,\r
      "violations_found": 0\r
    }\r
  ],\r
  "rule_conformance": [\r
    {\r
      "rule_id": "R01",\r
      "entity": "order_items",\r
      "description": "line_total equals quantity x unit_price.",\r
      "violations_expected": 0,\r
      "violations_found": 0\r
    },\r
    {\r
      "rule_id": "R02",\r
      "entity": "orders",\r
      "description": "total_amount equals the sum of the order's line_total values.",\r
      "violations_expected": 0,\r
      "violations_found": 0\r
    },\r
    {\r
      "rule_id": "R03",\r
      "entity": "orders",\r
      "description": "shipped_date is required when status is SHIPPED or DELIVERED, and empty otherwise.",\r
      "violations_expected": 0,\r
      "violations_found": 0\r
    },\r
    {\r
      "rule_id": "R04",\r
      "entity": "orders",\r
      "description": "shipped_date is on or after order_date.",\r
      "violations_expected": 0,\r
      "violations_found": 0\r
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
      "records": 193,\r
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
      "records": 193,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/jsonl/suppliers.jsonl",\r
      "format": "jsonl",\r
      "records": 6,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/jsonl/products.jsonl",\r
      "format": "jsonl",\r
      "records": 20,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/jsonl/customers.jsonl",\r
      "format": "jsonl",\r
      "records": 40,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/jsonl/loyalty_accounts.jsonl",\r
      "format": "jsonl",\r
      "records": 23,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/jsonl/orders.jsonl",\r
      "format": "jsonl",\r
      "records": 80,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/jsonl/order_items.jsonl",\r
      "format": "jsonl",\r
      "records": 193,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/xml/suppliers.xml",\r
      "format": "xml",\r
      "records": 6,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/xml/products.xml",\r
      "format": "xml",\r
      "records": 20,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/xml/customers.xml",\r
      "format": "xml",\r
      "records": 40,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/xml/loyalty_accounts.xml",\r
      "format": "xml",\r
      "records": 23,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/xml/orders.xml",\r
      "format": "xml",\r
      "records": 80,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/xml/order_items.xml",\r
      "format": "xml",\r
      "records": 193,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/sql_insert/retail_orders_inserts.sql",\r
      "format": "sql_insert",\r
      "records": 362,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/parquet/suppliers.parquet",\r
      "format": "parquet",\r
      "records": 6,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/parquet/products.parquet",\r
      "format": "parquet",\r
      "records": 20,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/parquet/customers.parquet",\r
      "format": "parquet",\r
      "records": 40,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/parquet/loyalty_accounts.parquet",\r
      "format": "parquet",\r
      "records": 23,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/parquet/orders.parquet",\r
      "format": "parquet",\r
      "records": 80,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/parquet/order_items.parquet",\r
      "format": "parquet",\r
      "records": 193,\r
      "parsed_ok": true\r
    },\r
    {\r
      "file": "output/data/xlsx/retail_orders.xlsx",\r
      "format": "xlsx",\r
      "records": 362,\r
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