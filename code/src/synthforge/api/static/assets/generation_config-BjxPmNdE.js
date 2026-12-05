var e=`{\r
  "config_id": "P05-event-registration-boundary",\r
  "config_version": "1.0.0",\r
  "mode": "dataset",\r
  "description": "Web form data with the boundary profile: values exactly at limits (must pass) and values just outside them (must fail).",\r
  "schema": {\r
    "path": "01_schemas/web_form/event_registration.canonical.json",\r
    "format": "canonical_json",\r
    "also_available_as": [\r
      "01_schemas/web_form/event_registration.data_dictionary.csv",\r
      "01_schemas/web_form/event_registration.template.csv"\r
    ]\r
  },\r
  "seed": 20261210,\r
  "profile": "boundary",\r
  "profile_file": "02_generation_config/profiles/boundary.json",\r
  "volume": {\r
    "registrations": 30\r
  },\r
  "event_date": "2026-12-10",\r
  "distributions": {\r
    "attendee_type": {\r
      "type": "weighted",\r
      "weights": {\r
        "STUDENT": 35,\r
        "PROFESSIONAL": 50,\r
        "SPEAKER": 15\r
      }\r
    },\r
    "dietary_requirement": {\r
      "type": "weighted",\r
      "weights": {\r
        "": 20,\r
        "NONE": 40,\r
        "VEGETARIAN": 15,\r
        "VEGAN": 8,\r
        "HALAL": 7,\r
        "KOSHER": 3,\r
        "GLUTEN_FREE": 7\r
      }\r
    }\r
  },\r
  "quality_mix": {\r
    "dataset": {\r
      "bad_pct": 30,\r
      "boundary_valid_pct": 30\r
    }\r
  },\r
  "boundary_cases": [\r
    {\r
      "id": "BV01",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "first_name"\r
      },\r
      "params": {\r
        "side": "min_length"\r
      }\r
    },\r
    {\r
      "id": "BV02",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "last_name"\r
      },\r
      "params": {\r
        "side": "max_length"\r
      }\r
    },\r
    {\r
      "id": "BV03",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "comments"\r
      },\r
      "params": {\r
        "side": "max_length"\r
      }\r
    },\r
    {\r
      "id": "BV04",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "sessions"\r
      },\r
      "params": {\r
        "side": "max_items"\r
      }\r
    },\r
    {\r
      "id": "BV05",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "date_of_birth"\r
      },\r
      "params": {\r
        "side": "rule_edge",\r
        "rule": "R03"\r
      }\r
    },\r
    {\r
      "id": "BV06",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "date_of_birth"\r
      },\r
      "params": {\r
        "side": "min"\r
      }\r
    },\r
    {\r
      "id": "BV07",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "submitted_at"\r
      },\r
      "params": {\r
        "side": "rule_edge",\r
        "rule": "R04"\r
      }\r
    },\r
    {\r
      "id": "BV08",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "company"\r
      },\r
      "params": {\r
        "side": "max_length"\r
      }\r
    },\r
    {\r
      "id": "BV09",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "phone"\r
      },\r
      "params": {\r
        "side": "value",\r
        "value": "+1-555-0100"\r
      }\r
    }\r
  ],\r
  "defects": [\r
    {\r
      "id": "D01",\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "comments"\r
      },\r
      "count": 1,\r
      "params": {\r
        "extra": 1\r
      }\r
    },\r
    {\r
      "id": "D02",\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "first_name"\r
      },\r
      "count": 1,\r
      "params": {\r
        "extra": 1\r
      }\r
    },\r
    {\r
      "id": "D03",\r
      "defect_id": "OUT_OF_RANGE",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "date_of_birth"\r
      },\r
      "count": 1,\r
      "params": {\r
        "mode": "just_outside",\r
        "side": "below"\r
      }\r
    },\r
    {\r
      "id": "D04",\r
      "defect_id": "OUT_OF_RANGE",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "sessions"\r
      },\r
      "count": 1,\r
      "params": {\r
        "mode": "just_outside",\r
        "side": "above"\r
      }\r
    },\r
    {\r
      "id": "D05",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "registrations",\r
        "rule": "R03"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "D06",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "registrations",\r
        "rule": "R01"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "D07",\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "target": {\r
        "entity": "registrations",\r
        "rule": "R02"\r
      },\r
      "count": 1\r
    },\r
    {\r
      "id": "D08",\r
      "defect_id": "INVALID_ENUM",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "attendee_type"\r
      },\r
      "count": 1,\r
      "params": {\r
        "value": "Student"\r
      }\r
    },\r
    {\r
      "id": "D09",\r
      "defect_id": "BLANK_VALUE",\r
      "target": {\r
        "entity": "registrations",\r
        "field": "last_name"\r
      },\r
      "count": 1\r
    }\r
  ],\r
  "outputs": {\r
    "formats": [\r
      "csv",\r
      "json",\r
      "xlsx"\r
    ],\r
    "file_naming": "data/<format>/registrations.<ext>"\r
  }\r
}\r
`;export{e as default};