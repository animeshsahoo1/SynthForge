var e=`{\r
  "config_version": "1.0.0",\r
  "schema": {\r
    "path": "01_schemas/relational_etl/retail_orders.canonical.json",\r
    "format": "canonical_json",\r
    "also_available_as": "01_schemas/relational_etl/retail_orders.sql"\r
  },\r
  "seed": 20261125,\r
  "volume": {\r
    "suppliers": 6,\r
    "products": 20,\r
    "customers": 40,\r
    "loyalty_accounts": {\r
      "relationship": "REL2",\r
      "per_parent_probability": 0.6\r
    },\r
    "orders": 80,\r
    "order_items": {\r
      "relationship": "REL4",\r
      "per_parent": {\r
        "min": 1,\r
        "max": 4\r
      }\r
    }\r
  },\r
  "date_range": {\r
    "field": "orders.order_date",\r
    "start": "2026-06-01",\r
    "end": "2026-11-20"\r
  },\r
  "distributions": {\r
    "customers.customer_no": {\r
      "type": "sequential",\r
      "start": 100001,\r
      "step": 1\r
    },\r
    "customers.country_code": {\r
      "type": "weighted",\r
      "weights": {\r
        "US": 30,\r
        "GB": 20,\r
        "IN": 20,\r
        "DE": 10,\r
        "FR": 8,\r
        "SG": 7,\r
        "AU": 5\r
      }\r
    },\r
    "suppliers.country_code": {\r
      "type": "weighted",\r
      "weights": {\r
        "US": 2,\r
        "DE": 1,\r
        "IN": 1,\r
        "GB": 1\r
      }\r
    },\r
    "products.category": {\r
      "type": "weighted",\r
      "weights": {\r
        "HOME": 30,\r
        "GARDEN": 20,\r
        "TOOLS": 25,\r
        "KIDS": 15,\r
        "OUTDOOR": 10\r
      }\r
    },\r
    "products.unit_price": {\r
      "type": "normal",\r
      "mean": 45,\r
      "stddev": 30,\r
      "min": 1.5,\r
      "max": 180\r
    },\r
    "products.supplier_id": {\r
      "type": "optional_parent",\r
      "relationship": "REL1",\r
      "null_rate": 0.15\r
    },\r
    "loyalty_accounts.tier": {\r
      "type": "weighted",\r
      "weights": {\r
        "BRONZE": 50,\r
        "SILVER": 30,\r
        "GOLD": 15,\r
        "PLATINUM": 5\r
      }\r
    },\r
    "orders.status": {\r
      "type": "weighted",\r
      "weights": {\r
        "NEW": 10,\r
        "PAID": 15,\r
        "SHIPPED": 20,\r
        "DELIVERED": 45,\r
        "CANCELLED": 10\r
      }\r
    },\r
    "orders.currency": {\r
      "type": "weighted",\r
      "weights": {\r
        "USD": 70,\r
        "EUR": 20,\r
        "GBP": 10\r
      }\r
    },\r
    "order_items.quantity": {\r
      "type": "skewed",\r
      "min": 1,\r
      "max": 4,\r
      "decay": 0.55\r
    }\r
  },\r
  "config_id": "P02-retail-orders-mixed-quality",\r
  "description": "Same schema, seed and volume as P01, so the base rows are identical. Adds bad rows and anomalies by percentage, count, weight and record position.",\r
  "profile": "mixed_quality",\r
  "profile_file": "02_generation_config/profiles/mixed_quality.json",\r
  "quality_mix": {\r
    "precedence": "rule (count | percentage | record_positions) > entity > dataset > profile",\r
    "dataset": {\r
      "bad_pct": 8,\r
      "anomaly_pct": 0\r
    },\r
    "entities": {\r
      "customers": {\r
        "bad_pct": 10\r
      },\r
      "orders": {\r
        "bad_pct": 12\r
      },\r
      "order_items": {\r
        "anomaly_pct": 2\r
      }\r
    }\r
  },\r
  "defects": [\r
    {\r
      "id": "D01",\r
      "defect_id": "NULL_VALUE",\r
      "target": {\r
        "entity": "customers",\r
        "field": "full_name"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "D02",\r
      "defect_id": "INVALID_TYPE",\r
      "target": {\r
        "entity": "customers",\r
        "field": "email"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "D03",\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "target": {\r
        "entity": "customers",\r
        "field": "full_name"\r
      },\r
      "weight": 1,\r
      "params": {\r
        "chars": "<>"\r
      }\r
    },\r
    {\r
      "id": "D04",\r
      "defect_id": "DUPLICATE_RECORD",\r
      "target": {\r
        "entity": "customers"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "D05",\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "target": {\r
        "entity": "products",\r
        "field": "product_name"\r
      },\r
      "weight": 1,\r
      "params": {\r
        "extra": 15\r
      }\r
    },\r
    {\r
      "id": "D06",\r
      "defect_id": "OUT_OF_RANGE",\r
      "target": {\r
        "entity": "products",\r
        "field": "unit_price"\r
      },\r
      "weight": 1,\r
      "params": {\r
        "mode": "far",\r
        "side": "above"\r
      }\r
    },\r
    {\r
      "id": "D07",\r
      "defect_id": "BLANK_VALUE",\r
      "target": {\r
        "entity": "loyalty_accounts",\r
        "field": "tier"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "D08",\r
      "defect_id": "OUT_OF_RANGE",\r
      "target": {\r
        "entity": "loyalty_accounts",\r
        "field": "points_balance"\r
      },\r
      "weight": 1,\r
      "params": {\r
        "mode": "far",\r
        "side": "above"\r
      }\r
    },\r
    {\r
      "id": "D09",\r
      "defect_id": "BROKEN_FOREIGN_KEY",\r
      "target": {\r
        "entity": "orders",\r
        "field": "customer_id",\r
        "relationship": "REL3"\r
      },\r
      "count": 2\r
    },\r
    {\r
      "id": "D10",\r
      "defect_id": "ORPHAN_RECORD",\r
      "target": {\r
        "relationship": "REL3"\r
      },\r
      "count": 1,\r
      "note": "Removes one customer that has orders and no loyalty account; that customer's orders become orphans."\r
    },\r
    {\r
      "id": "D11",\r
      "defect_id": "MALFORMED_DATE",\r
      "target": {\r
        "entity": "orders",\r
        "field": "order_date"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "D12",\r
      "defect_id": "INVALID_ENUM",\r
      "target": {\r
        "entity": "orders",\r
        "field": "status"\r
      },\r
      "weight": 1,\r
      "params": {\r
        "value": "ON_HOLD"\r
      }\r
    },\r
    {\r
      "id": "D13",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "orders",\r
        "rule": "R02"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "D14",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "orders",\r
        "rule": "R03"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "D15",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "orders",\r
        "rule": "R04"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "D16",\r
      "defect_id": "INVALID_TYPE",\r
      "target": {\r
        "entity": "order_items",\r
        "field": "quantity"\r
      },\r
      "record_positions": [\r
        1,\r
        50\r
      ]\r
    },\r
    {\r
      "id": "D17",\r
      "defect_id": "OUT_OF_RANGE",\r
      "target": {\r
        "entity": "order_items",\r
        "field": "quantity"\r
      },\r
      "percentage": 2,\r
      "params": {\r
        "mode": "far"\r
      }\r
    },\r
    {\r
      "id": "D18",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "order_items",\r
        "rule": "R01"\r
      },\r
      "weight": 2\r
    },\r
    {\r
      "id": "D19",\r
      "defect_id": "DUPLICATE_KEY",\r
      "target": {\r
        "entity": "order_items"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "D20",\r
      "defect_id": "BROKEN_FOREIGN_KEY",\r
      "target": {\r
        "entity": "order_items",\r
        "field": "sku",\r
        "relationship": "REL5"\r
      },\r
      "weight": 1\r
    },\r
    {\r
      "id": "A01",\r
      "defect_id": "VALUE_OUTLIER",\r
      "target": {\r
        "entity": "order_items",\r
        "field": "quantity"\r
      },\r
      "weight": 1,\r
      "params": {\r
        "min": 18,\r
        "max": 20\r
      }\r
    }\r
  ],\r
  "anomaly_checks": [\r
    {\r
      "check": "outlier",\r
      "entity": "order_items",\r
      "field": "quantity",\r
      "method": "iqr",\r
      "k": 3\r
    }\r
  ],\r
  "defect_options": {\r
    "defects_per_row": 1,\r
    "apply_order": [\r
      "anomalies",\r
      "recalculate derived fields",\r
      "bad defects"\r
    ]\r
  },\r
  "outputs": {\r
    "formats": [\r
      "csv",\r
      "json",\r
      "xlsx"\r
    ],\r
    "file_naming": "data/<format>/<entity>.<ext>",\r
    "note": "Parquet and SQL INSERT are not used for bad data: invalid types cannot be stored in typed columns."\r
  }\r
}\r
`;export{e as default};