var e=`{\r
  "profile_id": "anomaly_rich",\r
  "title": "Anomaly rich",\r
  "purpose": "Valid-looking data with many statistical anomalies and delivery problems.",\r
  "quality_mix": {\r
    "bad_pct": 3,\r
    "anomaly_pct": 15,\r
    "boundary_valid_pct": 0\r
  },\r
  "suggested_defects": [\r
    {\r
      "defect_id": "VOLUME_SPIKE",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "DISTRIBUTION_SHIFT",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "TIMESTAMP_GAP",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "VALUE_OUTLIER",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "LATE_OR_OUT_OF_ORDER_EVENT",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "DUPLICATE_RECORD",\r
      "weight": 1\r
    },\r
    {\r
      "defect_id": "MISSING_BATCH",\r
      "weight": 1\r
    }\r
  ],\r
  "notes": "Sample pack P03 uses this profile together with schema drift."\r
}\r
`;export{e as default};