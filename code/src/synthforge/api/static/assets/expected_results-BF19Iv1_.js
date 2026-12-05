var e=`{\r
  "expected_results_version": "1.0",\r
  "pack_id": "P01_retail_orders_valid",\r
  "config_id": "P01-retail-orders-valid",\r
  "seed": 20261125,\r
  "purpose": "Reference results for input/generation_config.json under the sample conventions (How_To_Use_Data.md, Part C). Compare with output/quality_report.json.",\r
  "record_counts": {\r
    "suppliers": 6,\r
    "products": 20,\r
    "customers": 40,\r
    "loyalty_accounts": 23,\r
    "orders": 80,\r
    "order_items": 193\r
  },\r
  "quality_mix": [\r
    {\r
      "entity": "suppliers",\r
      "records": 6,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 6\r
    },\r
    {\r
      "entity": "products",\r
      "records": 20,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 20\r
    },\r
    {\r
      "entity": "customers",\r
      "records": 40,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 40\r
    },\r
    {\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 23\r
    },\r
    {\r
      "entity": "orders",\r
      "records": 80,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 80\r
    },\r
    {\r
      "entity": "order_items",\r
      "records": 193,\r
      "requested_bad_pct": 0,\r
      "generated_bad_rows": 0,\r
      "requested_anomaly_pct": 0,\r
      "generated_anomaly_rows": 0,\r
      "boundary_valid_rows": 0,\r
      "expected_valid_records": 193\r
    }\r
  ],\r
  "defect_allocation": [],\r
  "expected_failures_by_check": [],\r
  "expected_rule_violations": {\r
    "R01": 0,\r
    "R02": 0,\r
    "R03": 0,\r
    "R04": 0\r
  },\r
  "expected_referential_integrity_violations": {\r
    "REL1": 0,\r
    "REL2": 0,\r
    "REL3": 0,\r
    "REL4": 0,\r
    "REL5": 0\r
  }\r
}\r
`;export{e as default};