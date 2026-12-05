var e=`{\r
  "canonical_version": "1.0",\r
  "schema_id": "shipment_events",\r
  "schema_version": "2.0.0",\r
  "title": "Shipment tracking events (event pipeline)",\r
  "description": "Version 2.0.0: weight_kg (decimal kg) renamed to weight_grams (integer grams); new optional temperature_c.",\r
  "entities": [\r
    {\r
      "name": "shipment_events",\r
      "description": "One record per tracking event. Nested object (location) and array (tags).",\r
      "primary_key": [\r
        "event_id"\r
      ],\r
      "stream": {\r
        "event_key": "event_id",\r
        "event_time_field": "event_time",\r
        "ingest_time_field": "ingest_time",\r
        "checkpoint_field": "checkpoint_id",\r
        "schema_version_field": "schema_version",\r
        "delivery_fields": [\r
          "ingest_time",\r
          "checkpoint_id"\r
        ]\r
      },\r
      "fields": [\r
        {\r
          "name": "event_id",\r
          "type": "uuid",\r
          "required": true,\r
          "description": "Unique event key. A re-delivered event keeps its event_id."\r
        },\r
        {\r
          "name": "shipment_id",\r
          "type": "string",\r
          "required": true,\r
          "pattern": "^SHP-[0-9]{8}$",\r
          "description": "Shipment the event belongs to."\r
        },\r
        {\r
          "name": "event_type",\r
          "type": "category",\r
          "required": true,\r
          "enum": [\r
            "PICKED_UP",\r
            "IN_TRANSIT",\r
            "OUT_FOR_DELIVERY",\r
            "DELIVERED",\r
            "EXCEPTION"\r
          ],\r
          "description": "What happened."\r
        },\r
        {\r
          "name": "event_time",\r
          "type": "timestamp",\r
          "required": true,\r
          "description": "When the event happened at the source (UTC).",\r
          "min": "2026-01-01T00:00:00Z",\r
          "max": "2026-12-31T23:59:59Z"\r
        },\r
        {\r
          "name": "ingest_time",\r
          "type": "timestamp",\r
          "required": true,\r
          "description": "When the pipeline received the event (UTC). Delivery field.",\r
          "min": "2026-01-01T00:00:00Z",\r
          "max": "2026-12-31T23:59:59Z"\r
        },\r
        {\r
          "name": "sequence_no",\r
          "type": "integer",\r
          "required": true,\r
          "min": 1,\r
          "max": 50,\r
          "description": "Order of the event within its shipment."\r
        },\r
        {\r
          "name": "carrier_code",\r
          "type": "category",\r
          "required": true,\r
          "enum": [\r
            "CX1",\r
            "CX2",\r
            "CX3",\r
            "CX4"\r
          ],\r
          "description": "Fictional carrier."\r
        },\r
        {\r
          "name": "weight_grams",\r
          "type": "integer",\r
          "required": true,\r
          "min": 100,\r
          "max": 70000,\r
          "description": "Parcel weight in grams. Replaces weight_kg in 2.0.0."\r
        },\r
        {\r
          "name": "location",\r
          "type": "object",\r
          "required": true,\r
          "description": "Where the event happened.",\r
          "fields": [\r
            {\r
              "name": "city",\r
              "type": "string",\r
              "required": true,\r
              "min_length": 1,\r
              "max_length": 40,\r
              "pattern": "^[A-Za-z][A-Za-z .'-]*$",\r
              "description": "Fictional or generic city name."\r
            },\r
            {\r
              "name": "country_code",\r
              "type": "category",\r
              "required": true,\r
              "enum": [\r
                "US",\r
                "GB",\r
                "IN",\r
                "DE",\r
                "FR",\r
                "SG",\r
                "AU"\r
              ],\r
              "description": "ISO 3166-1 alpha-2."\r
            },\r
            {\r
              "name": "lat",\r
              "type": "decimal",\r
              "required": true,\r
              "min": -90,\r
              "max": 90,\r
              "scale": 4,\r
              "description": "Latitude."\r
            },\r
            {\r
              "name": "lon",\r
              "type": "decimal",\r
              "required": true,\r
              "min": -180,\r
              "max": 180,\r
              "scale": 4,\r
              "description": "Longitude."\r
            }\r
          ]\r
        },\r
        {\r
          "name": "tags",\r
          "type": "array",\r
          "required": false,\r
          "items": {\r
            "type": "category",\r
            "enum": [\r
              "FRAGILE",\r
              "PRIORITY",\r
              "RETURN",\r
              "OVERSIZE"\r
            ]\r
          },\r
          "min_items": 0,\r
          "max_items": 4,\r
          "description": "Handling tags."\r
        },\r
        {\r
          "name": "temperature_c",\r
          "type": "decimal",\r
          "required": false,\r
          "min": -30,\r
          "max": 60,\r
          "scale": 1,\r
          "description": "Parcel temperature. New optional field in 2.0.0."\r
        },\r
        {\r
          "name": "checkpoint_id",\r
          "type": "string",\r
          "required": true,\r
          "pattern": "^CP-[0-9]{6}$",\r
          "description": "Pipeline checkpoint (batch) that delivered the event. Delivery field."\r
        },\r
        {\r
          "name": "schema_version",\r
          "type": "category",\r
          "required": true,\r
          "enum": [\r
            "2.0.0"\r
          ],\r
          "description": "Record schema version."\r
        }\r
      ]\r
    }\r
  ],\r
  "relationships": [],\r
  "rules": [\r
    {\r
      "rule_id": "R01",\r
      "entity": "shipment_events",\r
      "type": "compare",\r
      "left": "ingest_time",\r
      "operator": ">=",\r
      "right": "event_time",\r
      "description": "An event cannot be received before it happened."\r
    }\r
  ]\r
}\r
`;export{e as default};