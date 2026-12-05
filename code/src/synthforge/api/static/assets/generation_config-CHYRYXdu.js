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
  "config_id": "P01-retail-orders-valid",\r
  "description": "Relational ETL baseline: six related tables, all valid, written in all seven output formats.",\r
  "profile": "valid",\r
  "profile_file": "02_generation_config/profiles/valid.json",\r
  "outputs": {\r
    "formats": [\r
      "csv",\r
      "json",\r
      "jsonl",\r
      "xml",\r
      "sql_insert",\r
      "parquet",\r
      "xlsx"\r
    ],\r
    "file_naming": "data/<format>/<entity>.<ext>"\r
  }\r
}\r
`;export{e as default};