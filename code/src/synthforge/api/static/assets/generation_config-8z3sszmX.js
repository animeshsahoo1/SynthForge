var e=`{\r
  "config_id": "P04-appointments-api-negative",\r
  "config_version": "1.0.0",\r
  "mode": "api",\r
  "description": "API mode: valid and invalid request payloads for POST /v1/appointments, one mixed batch request, response payloads, response-contract cases and the expected validation outcome of each.",\r
  "schema": {\r
    "path": "01_schemas/api_contract/appointments.canonical.json",\r
    "format": "canonical_json",\r
    "also_available_as": "01_schemas/api_contract/appointments.openapi.yaml"\r
  },\r
  "seed": 20261201,\r
  "profile": "negative",\r
  "profile_file": "02_generation_config/profiles/negative.json",\r
  "api": {\r
    "endpoint": "POST /v1/appointments",\r
    "valid_cases": 8,\r
    "batch": {\r
      "endpoint": "POST /v1/appointments:batch",\r
      "valid_items": 5,\r
      "invalid_items_from": [\r
        "B01",\r
        "B02",\r
        "B03"\r
      ]\r
    },\r
    "response_contract_cases": {\r
      "valid": 2,\r
      "invalid_from": [\r
        "R01",\r
        "R02"\r
      ]\r
    }\r
  },\r
  "distributions": {\r
    "service_code": {\r
      "type": "weighted",\r
      "weights": {\r
        "OIL_CHANGE": 30,\r
        "TYRE_ROTATION": 20,\r
        "BRAKE_CHECK": 20,\r
        "FULL_SERVICE": 15,\r
        "EV_BATTERY_CHECK": 15\r
      }\r
    },\r
    "start_time": {\r
      "type": "uniform",\r
      "start": "2026-12-01T08:00:00Z",\r
      "end": "2026-12-20T16:00:00Z",\r
      "step_minutes": 30\r
    }\r
  },\r
  "quality_mix": {\r
    "dataset": {\r
      "bad_pct": 60\r
    },\r
    "note": "12 of 20 single requests are invalid, each with exactly one defect."\r
  },\r
  "defects": [\r
    {\r
      "id": "D01",\r
      "defect_id": "MISSING_FIELD",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "customer_ref"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "D02",\r
      "defect_id": "NULL_VALUE",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "vehicle.make"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "D03",\r
      "defect_id": "INVALID_TYPE",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "vehicle.model_year"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "D04",\r
      "defect_id": "OUT_OF_RANGE",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "vehicle.model_year"\r
      },\r
      "count": 1,\r
      "params": {\r
        "mode": "far",\r
        "side": "below"\r
      }\r
    },\r
    {\r
      "id": "D05",\r
      "defect_id": "INVALID_ENUM",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "service_code"\r
      },\r
      "count": 1,\r
      "params": {\r
        "value": "TIRE_ROTATION"\r
      }\r
    },\r
    {\r
      "id": "D06",\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "vehicle.plate"\r
      },\r
      "count": 1,\r
      "params": {\r
        "chars": "-#"\r
      }\r
    },\r
    {\r
      "id": "D07",\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "notes"\r
      },\r
      "count": 1,\r
      "params": {\r
        "extra": 1\r
      }\r
    },\r
    {\r
      "id": "D08",\r
      "defect_id": "MALFORMED_DATE",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "start_time"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "D09",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "appointment_request",\r
        "rule": "R01"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "D10",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "appointment_request",\r
        "rule": "R02"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "D11",\r
      "defect_id": "OUT_OF_RANGE",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "add_ons"\r
      },\r
      "count": 1,\r
      "params": {\r
        "mode": "just_outside"\r
      }\r
    },\r
    {\r
      "id": "D12",\r
      "defect_id": "INVALID_TYPE",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "contact_email"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "B01",\r
      "defect_id": "INVALID_ENUM",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "service_code"\r
      },\r
      "count": 1,\r
      "params": {\r
        "value": "WASH_ONLY"\r
      }\r
    },\r
    {\r
      "id": "B02",\r
      "defect_id": "OUT_OF_RANGE",\r
      "target": {\r
        "entity": "appointment_request",\r
        "field": "vehicle.model_year"\r
      },\r
      "count": 1,\r
      "params": {\r
        "mode": "just_outside",\r
        "side": "above"\r
      }\r
    },\r
    {\r
      "id": "B03",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "appointment_request",\r
        "rule": "R01"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "R01",\r
      "defect_id": "MISSING_FIELD",\r
      "target": {\r
        "entity": "appointment_created",\r
        "field": "appointment_id"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "R02",\r
      "defect_id": "INVALID_ENUM",\r
      "target": {\r
        "entity": "appointment_created",\r
        "field": "status"\r
      },\r
      "count": 1,\r
      "params": {\r
        "value": "PENDING"\r
      }\r
    }\r
  ],\r
  "outputs": {\r
    "formats": [\r
      "jsonl",\r
      "json",\r
      "csv"\r
    ]\r
  }\r
}\r
`;export{e as default};