var e=`{\r
  "profile_id": "high_volume",\r
  "title": "High volume",\r
  "purpose": "Large datasets for performance and pipeline load tests.",\r
  "quality_mix": {\r
    "bad_pct": 1,\r
    "anomaly_pct": 0.5,\r
    "boundary_valid_pct": 0\r
  },\r
  "volume_hint": {\r
    "rows_per_entity": 1000000,\r
    "writer": "streaming writer, files split every 100000 rows",\r
    "formats": [\r
      "csv",\r
      "parquet",\r
      "jsonl"\r
    ]\r
  },\r
  "suggested_defects": [\r
    {\r
      "defect_id": "NULL_VALUE",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "DUPLICATE_RECORD",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "VOLUME_SPIKE",\r
      "weight": 1\r
    }\r
  ],\r
  "notes": "Not shipped as data because of the 25 MB package limit. Your generator should stream rather than hold everything in memory."\r
}\r
`;export{e as default};