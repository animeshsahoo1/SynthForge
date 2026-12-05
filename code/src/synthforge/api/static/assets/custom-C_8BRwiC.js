var e=`{\r
  "profile_id": "custom",\r
  "title": "Custom (template)",\r
  "purpose": "Start here to define your own mix.",\r
  "quality_mix": {\r
    "bad_pct": "<0-100>",\r
    "anomaly_pct": "<0-100>",\r
    "boundary_valid_pct": "<0-100>"\r
  },\r
  "suggested_defects": [\r
    {\r
      "defect_id": "<any id from defect_catalog.json>",\r
      "weight": "<number>",\r
      "params": {}\r
    }\r
  ],\r
  "notes": "Copy this file, fill in the values, and reference it from a generation config."\r
}\r
`;export{e as default};