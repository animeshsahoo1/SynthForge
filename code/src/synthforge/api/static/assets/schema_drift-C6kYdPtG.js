var e=`{\r
  "profile_id": "schema_drift",\r
  "title": "Schema drift",\r
  "purpose": "Records change shape part-way through a dataset or stream.",\r
  "quality_mix": {\r
    "bad_pct": 0,\r
    "anomaly_pct": 0,\r
    "boundary_valid_pct": 0\r
  },\r
  "drift": {\r
    "from_batch": "configurable",\r
    "change_types": [\r
      "rename_field",\r
      "add_optional_field",\r
      "remove_field",\r
      "change_type"\r
    ]\r
  },\r
  "suggested_defects": [\r
    {\r
      "defect_id": "SCHEMA_DRIFT",\r
      "weight": 1\r
    }\r
  ],\r
  "notes": "Pack P03 shows weight_kg renamed to weight_grams and a new optional temperature_c from 10:00."\r
}\r
`;export{e as default};