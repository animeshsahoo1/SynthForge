var e=`{\r
  "profile_id": "negative",\r
  "title": "Negative",\r
  "purpose": "Every generated record or payload breaks exactly one rule, plus a small set of valid controls.",\r
  "quality_mix": {\r
    "bad_pct": 60,\r
    "anomaly_pct": 0,\r
    "boundary_valid_pct": 0\r
  },\r
  "suggested_defects": [\r
    {\r
      "defect_id": "MISSING_FIELD",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "NULL_VALUE",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "INVALID_TYPE",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "MALFORMED_DATE",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "OUT_OF_RANGE",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "INVALID_ENUM",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "weight": 1\r
    }\r
  ],\r
  "notes": "Useful for API contract and validation tests. Sample pack P04 uses this profile."\r
}\r
`;export{e as default};