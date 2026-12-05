var e=`{\r
  "profile_id": "mixed_quality",\r
  "title": "Mixed quality",\r
  "purpose": "Mostly valid data with a realistic share of bad rows and a few anomalies.",\r
  "quality_mix": {\r
    "bad_pct": 8,\r
    "anomaly_pct": 2,\r
    "boundary_valid_pct": 0\r
  },\r
  "suggested_defects": [\r
    {\r
      "defect_id": "NULL_VALUE",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "BLANK_VALUE",\r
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
      "defect_id": "DUPLICATE_RECORD",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "DUPLICATE_KEY",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "BROKEN_FOREIGN_KEY",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "ORPHAN_RECORD",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "VALUE_OUTLIER",\r
      "weight": 1\r
    }\r
  ],\r
  "notes": "Sample pack P02 uses this profile with entity-level overrides."\r
}\r
`;export{e as default};