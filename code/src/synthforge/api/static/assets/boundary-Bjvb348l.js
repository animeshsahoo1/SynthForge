var e=`{\r
  "profile_id": "boundary",\r
  "title": "Boundary",\r
  "purpose": "Values exactly at limits (valid) and just outside them (bad).",\r
  "quality_mix": {\r
    "bad_pct": 30,\r
    "anomaly_pct": 0,\r
    "boundary_valid_pct": 30\r
  },\r
  "defect_mode": "just_outside",\r
  "suggested_defects": [\r
    {\r
      "defect_id": "BOUNDARY_VALUE",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "weight": 1,\r
      "params": {\r
        "extra": 1\r
      }\r
    },\r
    {\r
      "defect_id": "OUT_OF_RANGE",\r
      "weight": 1,\r
      "params": {\r
        "mode": "just_outside"\r
      }\r
    },\r
    {\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "weight": 1\r
    }\r
  ],\r
  "notes": "Sample pack P05 uses this profile."\r
}\r
`;export{e as default};