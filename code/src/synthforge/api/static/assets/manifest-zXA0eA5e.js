var e=`{\r
  "manifest_version": "1.0",\r
  "pack_id": "P01_retail_orders_valid",\r
  "config_id": "P01-retail-orders-valid",\r
  "config_file": "input/generation_config.json",\r
  "config_sha256": "163e4ff6de7c368819b756a1fe4f0632b06ed5ac636e03027734985d5754878e",\r
  "schema": {\r
    "schema_id": "retail_orders",\r
    "schema_version": "1.0.0",\r
    "file": "01_schemas/relational_etl/retail_orders.canonical.json",\r
    "sha256": "89a2ad9d27b85294a4d1d9682a32065dcd7c32273c7f34b79de1489d7bcda40c"\r
  },\r
  "seed": 20261125,\r
  "profile": "valid",\r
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
    "order_items": 193\r
  },\r
  "applied_rules": [],\r
  "expected_quality": {\r
    "validity_rate": {\r
      "suppliers": 1.0,\r
      "products": 1.0,\r
      "customers": 1.0,\r
      "loyalty_accounts": 1.0,\r
      "orders": 1.0,\r
      "order_items": 1.0\r
    },\r
    "deliberate_findings": 0\r
  },\r
  "results": {\r
    "status": "PASS",\r
    "validity_rate": 1.0,\r
    "findings": 0\r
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
      "bytes": 983,\r
      "sha256": "3c76139694af5865fe594bffb360dc4c12eb0567af8f25cc98d897dbfcd86b58"\r
    },\r
    {\r
      "file_id": "F003",\r
      "path": "output/data/csv/customers.csv",\r
      "format": "csv",\r
      "entity": "customers",\r
      "records": 40,\r
      "bytes": 4327,\r
      "sha256": "2cc7ac75cb10480e50eff62382275e3328cf35a1c9a14b60116613bbb1f657af"\r
    },\r
    {\r
      "file_id": "F004",\r
      "path": "output/data/csv/loyalty_accounts.csv",\r
      "format": "csv",\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "bytes": 1697,\r
      "sha256": "b6d58d8da270eac241e413b87664c54d1b05169f4cccf3d3cc9d2f8fee91a65c"\r
    },\r
    {\r
      "file_id": "F005",\r
      "path": "output/data/csv/orders.csv",\r
      "format": "csv",\r
      "entity": "orders",\r
      "records": 80,\r
      "bytes": 9028,\r
      "sha256": "6904d863a81a69886ac53a8aba65c044913e600af7ae84f353c92a618f79970d"\r
    },\r
    {\r
      "file_id": "F006",\r
      "path": "output/data/csv/order_items.csv",\r
      "format": "csv",\r
      "entity": "order_items",\r
      "records": 193,\r
      "bytes": 12047,\r
      "sha256": "660e5382ed1247604143cb71d13d325fa2d7e72e2594fa64e80d27286164c8b8"\r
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
      "bytes": 3503,\r
      "sha256": "ab720e6d81178e6ba4e16d7a8ef57ff33c7a543848c1d20328b68b40d2e5d6b7"\r
    },\r
    {\r
      "file_id": "F009",\r
      "path": "output/data/json/customers.json",\r
      "format": "json",\r
      "entity": "customers",\r
      "records": 40,\r
      "bytes": 10215,\r
      "sha256": "7cd056f134f2a15c5a4fc5bce333f27e505ba67771988460f0f770ed0d71e874"\r
    },\r
    {\r
      "file_id": "F010",\r
      "path": "output/data/json/loyalty_accounts.json",\r
      "format": "json",\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "bytes": 4154,\r
      "sha256": "f2f84fd5d2402f07358ac905f8098baa08cdd00c84a766e39521c94863d5efb7"\r
    },\r
    {\r
      "file_id": "F011",\r
      "path": "output/data/json/orders.json",\r
      "format": "json",\r
      "entity": "orders",\r
      "records": 80,\r
      "bytes": 20999,\r
      "sha256": "351d188ff5486977a21cc715e038128bddca72769e81203cbb2c0072113d4bb7"\r
    },\r
    {\r
      "file_id": "F012",\r
      "path": "output/data/json/order_items.json",\r
      "format": "json",\r
      "entity": "order_items",\r
      "records": 193,\r
      "bytes": 33541,\r
      "sha256": "22903668fc027f06f0c3170363c09a0992a8a62b4d43c9c31f1ed77410eb9d3b"\r
    },\r
    {\r
      "file_id": "F013",\r
      "path": "output/data/jsonl/suppliers.jsonl",\r
      "format": "jsonl",\r
      "entity": "suppliers",\r
      "records": 6,\r
      "bytes": 744,\r
      "sha256": "ae39d5570fc7e00ba10d1ee65a4d2aad018b7d4c1bc00c7a4f1809635a0b453c"\r
    },\r
    {\r
      "file_id": "F014",\r
      "path": "output/data/jsonl/products.jsonl",\r
      "format": "jsonl",\r
      "entity": "products",\r
      "records": 20,\r
      "bytes": 2880,\r
      "sha256": "2bd065bf99c1b5463b97707617508b6184cad14e3d0ae5a3934227af0d6daed1"\r
    },\r
    {\r
      "file_id": "F015",\r
      "path": "output/data/jsonl/customers.jsonl",\r
      "format": "jsonl",\r
      "entity": "customers",\r
      "records": 40,\r
      "bytes": 8812,\r
      "sha256": "fc7e0d9118a6a2d63941d1df13bd0713600ca05897f386fe6bd27e6efcc0572b"\r
    },\r
    {\r
      "file_id": "F016",\r
      "path": "output/data/jsonl/loyalty_accounts.jsonl",\r
      "format": "jsonl",\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "bytes": 3530,\r
      "sha256": "fc8aa04fe6284dae7e073e1866b218709965a7fe77e4e9b369d8d97d8265e7a2"\r
    },\r
    {\r
      "file_id": "F017",\r
      "path": "output/data/jsonl/orders.jsonl",\r
      "format": "jsonl",\r
      "entity": "orders",\r
      "records": 80,\r
      "bytes": 18196,\r
      "sha256": "79255323b6cfed2136fc7e4629eecdbeb7a07e7ed8ce83ee937f67b23354ec1c"\r
    },\r
    {\r
      "file_id": "F018",\r
      "path": "output/data/jsonl/order_items.jsonl",\r
      "format": "jsonl",\r
      "entity": "order_items",\r
      "records": 193,\r
      "bytes": 27555,\r
      "sha256": "e18ef5e5e82a0f99e73ba2064142673e08f07291c09786632ac1b67d4ee993c6"\r
    },\r
    {\r
      "file_id": "F019",\r
      "path": "output/data/xml/suppliers.xml",\r
      "format": "xml",\r
      "entity": "suppliers",\r
      "records": 6,\r
      "bytes": 1273,\r
      "sha256": "574b8d007d8f5434be6e80fc88ddd100391c77bae550ea2dc6f2bb9c6a9141e1"\r
    },\r
    {\r
      "file_id": "F020",\r
      "path": "output/data/xml/products.xml",\r
      "format": "xml",\r
      "entity": "products",\r
      "records": 20,\r
      "bytes": 4903,\r
      "sha256": "bf6259c16fb2953545ef825260ef6ad76d8360f6570d444358d34d79b8a0918b"\r
    },\r
    {\r
      "file_id": "F021",\r
      "path": "output/data/xml/customers.xml",\r
      "format": "xml",\r
      "entity": "customers",\r
      "records": 40,\r
      "bytes": 13224,\r
      "sha256": "9855a7377cfc23f7db6bcd4d4e80ae393069f2b1c85655a4fb5b6e47441b0b23"\r
    },\r
    {\r
      "file_id": "F022",\r
      "path": "output/data/xml/loyalty_accounts.xml",\r
      "format": "xml",\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "bytes": 5515,\r
      "sha256": "456b6b4193363849d187cd0cb9407a98244a53144b1e6a9523f487d865214b49"\r
    },\r
    {\r
      "file_id": "F023",\r
      "path": "output/data/xml/orders.xml",\r
      "format": "xml",\r
      "entity": "orders",\r
      "records": 80,\r
      "bytes": 26565,\r
      "sha256": "2b700da3df0e332e8a581d0e4aefd5157688ddee53b1da9738c60b8c40718eb9"\r
    },\r
    {\r
      "file_id": "F024",\r
      "path": "output/data/xml/order_items.xml",\r
      "format": "xml",\r
      "entity": "order_items",\r
      "records": 193,\r
      "bytes": 44707,\r
      "sha256": "80e05d8c0ea382870489002c1d7af8a96a18a54b5aafda047f95be13766a3cce"\r
    },\r
    {\r
      "file_id": "F025",\r
      "path": "output/data/sql_insert/retail_orders_inserts.sql",\r
      "format": "sql_insert",\r
      "entity": "all",\r
      "records": 362,\r
      "bytes": 69062,\r
      "sha256": "405254f2121a3cc8917f71631f73d243bb1aa55beaadfd121874b8fb0668b0d8"\r
    },\r
    {\r
      "file_id": "F026",\r
      "path": "output/data/parquet/suppliers.parquet",\r
      "format": "parquet",\r
      "entity": "suppliers",\r
      "records": 6,\r
      "bytes": 1625,\r
      "sha256": "dafb08af6b11551169bbac3b89bf25ea6da30bb3c462f8582eb32c3c98775f4c"\r
    },\r
    {\r
      "file_id": "F027",\r
      "path": "output/data/parquet/products.parquet",\r
      "format": "parquet",\r
      "entity": "products",\r
      "records": 20,\r
      "bytes": 2358,\r
      "sha256": "6cdc2ec307984f67b9e70cd69fdbedf69de7f56f1f6cd070b86144f1707e6b4f"\r
    },\r
    {\r
      "file_id": "F028",\r
      "path": "output/data/parquet/customers.parquet",\r
      "format": "parquet",\r
      "entity": "customers",\r
      "records": 40,\r
      "bytes": 5241,\r
      "sha256": "fa114cb932c4fb2a1c506d5cfdacd1f2b38756822b0983b702d06b88831aaf47"\r
    },\r
    {\r
      "file_id": "F029",\r
      "path": "output/data/parquet/loyalty_accounts.parquet",\r
      "format": "parquet",\r
      "entity": "loyalty_accounts",\r
      "records": 23,\r
      "bytes": 3034,\r
      "sha256": "690c552f5ae5d812a82695da089b66912962961f3b798e6e3ce51edabf299a42"\r
    },\r
    {\r
      "file_id": "F030",\r
      "path": "output/data/parquet/orders.parquet",\r
      "format": "parquet",\r
      "entity": "orders",\r
      "records": 80,\r
      "bytes": 8021,\r
      "sha256": "3acff3aaf280eba4a79bab1c11613600723b717c0b3cfae8562b81b7d585f898"\r
    },\r
    {\r
      "file_id": "F031",\r
      "path": "output/data/parquet/order_items.parquet",\r
      "format": "parquet",\r
      "entity": "order_items",\r
      "records": 193,\r
      "bytes": 6372,\r
      "sha256": "20f954f5c0957ca98f2ecc96ec35e50d5d987122e4c9c2dd3e2d3a238d1c0c7b"\r
    },\r
    {\r
      "file_id": "F032",\r
      "path": "output/data/xlsx/retail_orders.xlsx",\r
      "format": "xlsx",\r
      "entity": "all (one sheet per entity)",\r
      "records": 362,\r
      "bytes": 26340,\r
      "sha256": "6efbebdc70ff6a359a9a23fd47c546847bc326923ae32796ebb3b00617c42916"\r
    },\r
    {\r
      "file_id": "F033",\r
      "path": "output/anomaly_ledger.csv",\r
      "format": "csv",\r
      "entity": "ledger",\r
      "records": 0,\r
      "bytes": 145,\r
      "sha256": "4525d0fdabae8f118624ff25df136383cd7ab0437182f48f631ed9a9092e833e"\r
    },\r
    {\r
      "file_id": "F034",\r
      "path": "output/quality_report.json",\r
      "format": "json",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 9670,\r
      "sha256": "49c22a2bd20ee5cb44c326809f8e09a8c243a077bcb084372e73c2731a7a12fb"\r
    },\r
    {\r
      "file_id": "F035",\r
      "path": "output/quality_report.md",\r
      "format": "markdown",\r
      "entity": "report",\r
      "records": null,\r
      "bytes": 4237,\r
      "sha256": "26ced90dc52ca3793ca7603fadac9ca52936402906181ef82e2f9b96e38f5545"\r
    }\r
  ]\r
}\r
`;export{e as default};