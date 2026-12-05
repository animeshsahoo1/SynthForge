var e=`{\r
  "config_id": "P03-shipment-events-pipeline",\r
  "config_version": "1.0.0",\r
  "mode": "pipeline",\r
  "description": "Event pipeline mode: 12 hourly partitions with checkpoints, a missing batch, re-delivered duplicates, late events, a volume spike, a timestamp gap, a distribution shift and schema drift to version 2.0.0.",\r
  "schema": {\r
    "path": "01_schemas/event_pipeline/shipment_event.v1.canonical.json",\r
    "format": "canonical_json",\r
    "also_available_as": "01_schemas/event_pipeline/shipment_event.v1.schema.json"\r
  },\r
  "seed": 20261124,\r
  "profile": "anomaly_rich",\r
  "profile_file": "02_generation_config/profiles/anomaly_rich.json",\r
  "pipeline": {\r
    "stream": "shipment_events",\r
    "start": "2026-11-24T00:00:00Z",\r
    "batches": 12,\r
    "batch_minutes": 60,\r
    "events_per_batch": 40,\r
    "events_minute_window": [\r
      0,\r
      50\r
    ],\r
    "shipments": 60,\r
    "allowed_lateness_minutes": 60,\r
    "checkpoint_start": 101,\r
    "partitioning": "ingest_date=YYYY-MM-DD/hour=HH/part-00000.jsonl",\r
    "checkpoint_log": "_checkpoints.jsonl"\r
  },\r
  "distributions": {\r
    "event_type": {\r
      "type": "weighted",\r
      "weights": {\r
        "PICKED_UP": 15,\r
        "IN_TRANSIT": 45,\r
        "OUT_FOR_DELIVERY": 20,\r
        "DELIVERED": 17,\r
        "EXCEPTION": 3\r
      }\r
    },\r
    "carrier_code": {\r
      "type": "weighted",\r
      "weights": {\r
        "CX1": 40,\r
        "CX2": 30,\r
        "CX3": 20,\r
        "CX4": 10\r
      }\r
    },\r
    "weight_kg": {\r
      "type": "normal",\r
      "mean": 6,\r
      "stddev": 1.5,\r
      "min": 0.1,\r
      "max": 70\r
    },\r
    "tags.count": {\r
      "type": "weighted",\r
      "weights": {\r
        "0": 50,\r
        "1": 35,\r
        "2": 15\r
      }\r
    },\r
    "ingest_delay_seconds": {\r
      "type": "uniform",\r
      "min": 5,\r
      "max": 540\r
    }\r
  },\r
  "quality_mix": {\r
    "note": "Pipeline defects are set by explicit counts and batch targets below."\r
  },\r
  "defects": [\r
    {\r
      "id": "S01",\r
      "defect_id": "MISSING_BATCH",\r
      "target": {\r
        "batch": 5\r
      }\r
    },\r
    {\r
      "id": "S02",\r
      "defect_id": "SCHEMA_DRIFT",\r
      "target": {\r
        "from_batch": 10\r
      },\r
      "params": {\r
        "to_schema": "01_schemas/event_pipeline/shipment_event.v2.canonical.json",\r
        "changes": [\r
          "weight_kg renamed to weight_grams (integer grams)",\r
          "new optional field temperature_c"\r
        ]\r
      }\r
    },\r
    {\r
      "id": "S03",\r
      "defect_id": "VOLUME_SPIKE",\r
      "target": {\r
        "batch": 7\r
      },\r
      "params": {\r
        "multiplier": 4\r
      }\r
    },\r
    {\r
      "id": "S04",\r
      "defect_id": "TIMESTAMP_GAP",\r
      "target": {\r
        "batch": 8\r
      },\r
      "params": {\r
        "gap_minutes": 40\r
      }\r
    },\r
    {\r
      "id": "S05",\r
      "defect_id": "DISTRIBUTION_SHIFT",\r
      "target": {\r
        "batch": 3,\r
        "field": "weight_kg"\r
      },\r
      "params": {\r
        "mean": 24,\r
        "stddev": 2\r
      }\r
    },\r
    {\r
      "id": "S06",\r
      "defect_id": "DUPLICATE_RECORD",\r
      "target": {\r
        "from_batches": [\r
          0,\r
          1,\r
          2\r
        ],\r
        "to_batch": 4\r
      },\r
      "count": 4\r
    },\r
    {\r
      "id": "S07",\r
      "defect_id": "LATE_OR_OUT_OF_ORDER_EVENT",\r
      "target": {\r
        "from_batches": [\r
          1,\r
          2\r
        ],\r
        "to_batch": 6\r
      },\r
      "count": 5\r
    },\r
    {\r
      "id": "S08",\r
      "defect_id": "INVALID_ENUM",\r
      "target": {\r
        "field": "event_type",\r
        "batches": [\r
          0,\r
          1,\r
          2,\r
          4,\r
          6,\r
          9\r
        ]\r
      },\r
      "count": 3,\r
      "params": {\r
        "value": "LOST"\r
      }\r
    },\r
    {\r
      "id": "S09",\r
      "defect_id": "OUT_OF_RANGE",\r
      "target": {\r
        "field": "weight_kg",\r
        "batches": [\r
          0,\r
          1,\r
          2,\r
          4,\r
          6,\r
          9\r
        ]\r
      },\r
      "count": 2,\r
      "params": {\r
        "mode": "far"\r
      }\r
    },\r
    {\r
      "id": "S10",\r
      "defect_id": "MALFORMED_DATE",\r
      "target": {\r
        "field": "event_time",\r
        "batches": [\r
          0,\r
          1,\r
          2,\r
          4,\r
          6,\r
          9\r
        ]\r
      },\r
      "count": 2\r
    },\r
    {\r
      "id": "S11",\r
      "defect_id": "MISSING_FIELD",\r
      "target": {\r
        "field": "shipment_id",\r
        "batches": [\r
          0,\r
          1,\r
          2,\r
          4,\r
          6,\r
          9\r
        ]\r
      },\r
      "count": 2\r
    },\r
    {\r
      "id": "S12",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "rule": "R01",\r
        "batches": [\r
          0,\r
          1,\r
          2,\r
          4,\r
          6,\r
          9\r
        ]\r
      },\r
      "count": 2\r
    },\r
    {\r
      "id": "S13",\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "target": {\r
        "field": "location.city",\r
        "batches": [\r
          0,\r
          1,\r
          2,\r
          4,\r
          6,\r
          9\r
        ]\r
      },\r
      "count": 1,\r
      "params": {\r
        "chars": "<>"\r
      }\r
    }\r
  ],\r
  "anomaly_checks": [\r
    {\r
      "check": "volume_profile",\r
      "method": "batch count > factor x median batch count",\r
      "factor": 3\r
    },\r
    {\r
      "check": "distribution_drift",\r
      "field": "weight_kg",\r
      "method": "batch mean > factor x median of batch means",\r
      "factor": 2,\r
      "min_values": 10\r
    },\r
    {\r
      "check": "timestamp_continuity",\r
      "max_gap_minutes": 30,\r
      "ignore": "gaps explained by a missing checkpoint"\r
    }\r
  ],\r
  "outputs": {\r
    "formats": [\r
      "jsonl"\r
    ]\r
  }\r
}\r
`;export{e as default};